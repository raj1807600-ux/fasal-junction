from collections import defaultdict
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from extensions import db
from models import Product, Order, OrderItem, utcnow
from ml_engine import build_demand_and_pricing_insights
from utils import (
    current_user,
    role_required,
    csrf_protect,
    save_product_image,
    PRODUCT_CATEGORIES,
    PRODUCT_UNITS,
    QUALITY_GRADES,
)

farmer_bp = Blueprint("farmer", __name__, url_prefix="/farmer")


@farmer_bp.route("/dashboard")
@role_required("farmer")
def dashboard():
    farmer = current_user()
    products = Product.query.filter_by(farmer_id=farmer.id).order_by(Product.created_at.desc()).all()
    orders = Order.query.filter_by(farmer_id=farmer.id).order_by(Order.created_at.desc()).all()

    valid_orders = [o for o in orders if o.status not in ("Rejected", "Cancelled")]
    delivered_orders = [o for o in orders if o.status == "Delivered"]

    total_sales = round(sum(o.total_amount for o in valid_orders), 2)
    total_earnings = round(sum(o.farmer_earnings for o in valid_orders), 2)
    delivered_earnings = round(sum(o.farmer_earnings for o in delivered_orders), 2)
    pending_count = sum(1 for o in orders if o.status == "Pending")
    active_products = sum(1 for p in products if p.is_available and p.quantity > 0)
    all_orders = Order.query.all()
    demand_insights = build_demand_and_pricing_insights(products, all_orders)

    return render_template(
        "farmer/dashboard.html",
        farmer=farmer,
        products=products[:6],
        recent_orders=orders[:6],
        demand_insights=demand_insights,
        metrics={
            "total_sales": total_sales,
            "total_earnings": total_earnings,
            "delivered_earnings": delivered_earnings,
            "pending_orders": pending_count,
            "total_orders": len(orders),
            "active_products": active_products,
            "total_products": len(products),
        },
    )


@farmer_bp.route("/analytics-data")
@role_required("farmer")
def analytics_data():
    farmer = current_user()
    orders = Order.query.filter_by(farmer_id=farmer.id).order_by(Order.created_at.asc()).all()

    # Revenue over last 14 days
    today = utcnow().date()
    daily_map = {(today - timedelta(days=i)).strftime("%b %d"): 0.0 for i in range(13, -1, -1)}
    status_counts = defaultdict(int)
    category_sales = defaultdict(float)

    for order in orders:
        status_counts[order.status] += 1
        if order.status not in ("Rejected", "Cancelled"):
            day_label = order.created_at.strftime("%b %d")
            if day_label in daily_map:
                daily_map[day_label] = round(daily_map[day_label] + order.farmer_earnings, 2)
            for item in order.items:
                cat = item.product.category if item.product else "Other"
                category_sales[cat] = round(category_sales[cat] + item.subtotal, 2)

    return jsonify(
        {
            "daily_labels": list(daily_map.keys()),
            "daily_earnings": list(daily_map.values()),
            "status_labels": list(status_counts.keys()) or ["No Orders"],
            "status_values": list(status_counts.values()) or [0],
            "category_labels": list(category_sales.keys()) or ["No Sales Yet"],
            "category_values": list(category_sales.values()) or [0],
        }
    )


@farmer_bp.route("/products")
@role_required("farmer")
def products():
    farmer = current_user()
    items = Product.query.filter_by(farmer_id=farmer.id).order_by(Product.created_at.desc()).all()
    return render_template("farmer/products.html", products=items)


@farmer_bp.route("/products/new", methods=["GET", "POST"])
@role_required("farmer")
@csrf_protect
def add_product():
    farmer = current_user()
    if request.method == "POST":
        return _save_product_form(farmer, product=None)

    return render_template(
        "farmer/product_form.html",
        product=None,
        farmer=farmer,
        categories=PRODUCT_CATEGORIES,
        units=PRODUCT_UNITS,
        grades=QUALITY_GRADES,
    )


@farmer_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@role_required("farmer")
@csrf_protect
def edit_product(product_id):
    farmer = current_user()
    product = Product.query.get_or_404(product_id)
    if product.farmer_id != farmer.id:
        abort(403)

    if request.method == "POST":
        return _save_product_form(farmer, product=product)

    return render_template(
        "farmer/product_form.html",
        product=product,
        farmer=farmer,
        categories=PRODUCT_CATEGORIES,
        units=PRODUCT_UNITS,
        grades=QUALITY_GRADES,
    )


def _save_product_form(farmer, product=None):
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "Vegetables")
    unit = request.form.get("unit", "kg")
    quality_grade = request.form.get("quality_grade", "Grade A")
    location = request.form.get("location", "").strip() or farmer.location
    harvest_date = request.form.get("harvest_date", "").strip()
    description = request.form.get("description", "").strip()
    is_organic = request.form.get("is_organic") == "on"
    is_available = request.form.get("is_available", "on") == "on"

    try:
        quantity = float(request.form.get("quantity", 0))
        price = float(request.form.get("price", 0))
    except ValueError:
        flash("Please enter valid numeric values for quantity and price.", "danger")
        return redirect(request.url)

    if not name or quantity < 0 or price <= 0:
        flash("Product name, positive price, and valid stock quantity are required.", "danger")
        return redirect(request.url)

    market_price_raw = request.form.get("market_price", "").strip()
    min_bulk_raw = request.form.get("min_bulk_qty", "").strip()
    bulk_price_raw = request.form.get("bulk_price", "").strip()

    try:
        market_price = float(market_price_raw) if market_price_raw else round(price * 1.32, 2)
        min_bulk_qty = float(min_bulk_raw) if min_bulk_raw else None
        bulk_price = float(bulk_price_raw) if bulk_price_raw else None
    except ValueError:
        flash("Bulk or Mandi benchmark price must be numeric.", "danger")
        return redirect(request.url)

    if market_price <= 0 or (bulk_price is not None and (bulk_price <= 0 or bulk_price > price)):
        flash("Mandi price must be positive, and bulk price must be positive and not exceed retail price.", "danger")
        return redirect(request.url)

    image_file = request.files.get("image")
    uploaded_rel_path = None
    if image_file and image_file.filename:
        try:
            uploaded_rel_path = save_product_image(image_file)
        except ValueError as err:
            flash(str(err), "danger")
            return redirect(request.url)

    if product is None:
        default_img_map = {
            "Vegetables": "images/cat-vegetables.png",
            "Fruits": "images/cat-fruits.png",
            "Grains & Pulses": "images/cat-grains.png",
            "Spices & Herbs": "images/prod-spices.png",
            "Dairy & Honey": "images/prod-honey.png",
            "Oilseeds & Others": "images/cat-grains.png",
        }
        product = Product(
            farmer_id=farmer.id,
            image_path=uploaded_rel_path or default_img_map.get(category, "images/cat-vegetables.png"),
        )
        db.session.add(product)
        action_msg = "Product listed on Fasal Junction marketplace!"
    else:
        if uploaded_rel_path:
            product.image_path = uploaded_rel_path
        action_msg = "Product listing updated successfully!"

    product.name = name
    product.category = category if category in PRODUCT_CATEGORIES else "Vegetables"
    product.quantity = round(quantity, 2)
    product.unit = unit if unit in PRODUCT_UNITS else "kg"
    product.price = round(price, 2)
    product.market_price = round(market_price, 2)
    product.min_bulk_qty = min_bulk_qty
    product.bulk_price = bulk_price
    product.location = location
    product.latitude = farmer.latitude
    product.longitude = farmer.longitude
    product.harvest_date = harvest_date
    product.quality_grade = quality_grade
    product.is_organic = is_organic
    product.description = description
    product.is_available = is_available

    db.session.commit()
    flash(action_msg, "success")
    return redirect(url_for("farmer.products"))


@farmer_bp.route("/products/<int:product_id>/restock", methods=["POST"])
@role_required("farmer")
@csrf_protect
def restock_product(product_id):
    farmer = current_user()
    product = Product.query.get_or_404(product_id)
    if product.farmer_id != farmer.id:
        abort(403)
    try:
        new_qty = float(request.form.get("quantity", product.quantity))
    except ValueError:
        flash("Invalid stock quantity.", "danger")
        return redirect(url_for("farmer.products"))
    if new_qty < 0:
        flash("Stock quantity cannot be negative.", "danger")
        return redirect(url_for("farmer.products"))
    product.quantity = round(new_qty, 2)
    if product.quantity > 0:
        product.is_available = True
    db.session.commit()
    flash(f"Updated stock for '{product.name}' to {product.quantity:g} {product.unit}.", "success")
    return redirect(url_for("farmer.products"))


@farmer_bp.route("/products/<int:product_id>/toggle", methods=["POST"])
@role_required("farmer")
@csrf_protect
def toggle_product(product_id):
    farmer = current_user()
    product = Product.query.get_or_404(product_id)
    if product.farmer_id != farmer.id:
        abort(403)
    product.is_available = not product.is_available
    db.session.commit()
    flash(
        f"'{product.name}' is now {'visible' if product.is_available else 'hidden'} on the marketplace.",
        "info",
    )
    return redirect(url_for("farmer.products"))


@farmer_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@role_required("farmer")
@csrf_protect
def delete_product(product_id):
    farmer = current_user()
    product = Product.query.get_or_404(product_id)
    if product.farmer_id != farmer.id:
        abort(403)
    db.session.delete(product)
    db.session.commit()
    flash(f"Deleted product '{product.name}'.", "info")
    return redirect(url_for("farmer.products"))


@farmer_bp.route("/orders")
@role_required("farmer")
def orders():
    farmer = current_user()
    status_filter = request.args.get("status", "").strip()
    query = Order.query.filter_by(farmer_id=farmer.id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    incoming_orders = query.order_by(Order.created_at.desc()).all()
    return render_template(
        "farmer/orders.html",
        orders=incoming_orders,
        status_filter=status_filter,
        statuses=Order.ALL_STATUSES,
    )


@farmer_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@role_required("farmer")
@csrf_protect
def update_order_status(order_id):
    farmer = current_user()
    order = Order.query.get_or_404(order_id)
    if order.farmer_id != farmer.id:
        abort(403)

    new_status = request.form.get("status", "").strip()
    allowed_transitions = {
        "Pending": {"Accepted", "Rejected"},
        "Accepted": {"Packed", "Dispatched", "Rejected"},
        "Packed": {"Dispatched", "Delivered"},
        "Dispatched": {"Delivered"},
    }

    if new_status not in allowed_transitions.get(order.status, set()):
        flash(f"Cannot transition order from {order.status} to {new_status}.", "warning")
        return redirect(url_for("farmer.orders"))

    # Restore inventory if farmer rejects an order
    if new_status == "Rejected":
        for item in order.items:
            if item.product:
                item.product.quantity = round(item.product.quantity + item.quantity, 2)
        if order.payment_status == "Paid":
            order.payment_status = "Refunded"

    if new_status == "Delivered":
        order.payment_status = "Paid"

    order.status = new_status
    db.session.commit()
    flash(f"Order {order.order_number} updated to '{new_status}'.", "success")
    return redirect(url_for("farmer.orders"))
