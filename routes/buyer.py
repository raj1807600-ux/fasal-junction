from collections import defaultdict
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, jsonify
from extensions import db
from models import Product, CartItem, Order, OrderItem, Review
from utils import current_user, role_required, csrf_protect, generate_order_number

buyer_bp = Blueprint("buyer", __name__, url_prefix="/buyer")


def _cart_summary(buyer_id: int):
    items = (
        CartItem.query.filter_by(buyer_id=buyer_id)
        .join(Product)
        .order_by(CartItem.created_at.desc())
        .all()
    )
    enriched = []
    subtotal = 0.0
    market_total = 0.0

    for ci in items:
        prod = ci.product
        unit_price = prod.effective_unit_price(ci.quantity)
        line_total = round(unit_price * ci.quantity, 2)
        market_line = round(prod.benchmark_price * ci.quantity, 2)
        subtotal += line_total
        market_total += market_line
        enriched.append(
            {
                "cart_item": ci,
                "product": prod,
                "unit_price": unit_price,
                "is_bulk_applied": bool(prod.bulk_price and prod.min_bulk_qty and ci.quantity >= prod.min_bulk_qty),
                "line_total": line_total,
                "line_savings": round(max(0.0, market_line - line_total), 2),
            }
        )

    total_savings = round(max(0.0, market_total - subtotal), 2)
    return {
        "entries": enriched,
        "subtotal": round(subtotal, 2),
        "market_total": round(market_total, 2),
        "total_savings": total_savings,
        "count": len(enriched),
    }


@buyer_bp.route("/dashboard")
@role_required("buyer")
def dashboard():
    buyer = current_user()
    buyer_orders = Order.query.filter_by(buyer_id=buyer.id).order_by(Order.created_at.desc()).all()
    valid_orders = [o for o in buyer_orders if o.status not in ("Rejected", "Cancelled")]
    active_orders = [o for o in buyer_orders if o.status in ("Pending", "Accepted", "Packed", "Dispatched")]
    total_spent = round(sum(o.total_amount for o in valid_orders), 2)
    total_saved = round(sum(o.estimated_savings for o in valid_orders), 2)
    review_count = Review.query.filter_by(buyer_id=buyer.id).count()
    recommended = (
        Product.query.filter(Product.is_available.is_(True), Product.quantity > 0)
        .order_by(Product.is_organic.desc(), Product.created_at.desc())
        .limit(4)
        .all()
    )

    return render_template(
        "buyer/dashboard.html",
        buyer=buyer,
        recent_orders=buyer_orders[:5],
        recommended=recommended,
        metrics={
            "total_orders": len(buyer_orders),
            "active_orders": len(active_orders),
            "total_spent": total_spent,
            "total_saved": total_saved,
            "reviews_written": review_count,
        },
    )


@buyer_bp.route("/review/<int:product_id>", methods=["POST"])
@role_required("buyer")
@csrf_protect
def add_review(product_id):
    buyer = current_user()
    product = Product.query.get_or_404(product_id)

    try:
        rating = int(request.form.get("rating", 5))
    except ValueError:
        rating = 5
    rating = max(1, min(5, rating))
    comment = request.form.get("comment", "").strip()[:400]

    if not comment:
        flash("Please write a brief review comment.", "warning")
        return redirect(url_for("main.product_detail", product_id=product_id))

    has_purchased = (
        db.session.query(OrderItem.id)
        .join(Order)
        .filter(
            Order.buyer_id == buyer.id,
            Order.status.notin_(["Rejected", "Cancelled"]),
            OrderItem.product_id == product.id,
        )
        .first()
        is not None
    )

    existing = Review.query.filter_by(product_id=product.id, buyer_id=buyer.id).first()
    if existing:
        existing.rating = rating
        existing.comment = comment
        existing.is_verified_purchase = existing.is_verified_purchase or has_purchased
        msg = "Your product review has been updated!"
    else:
        db.session.add(
            Review(
                product_id=product.id,
                buyer_id=buyer.id,
                rating=rating,
                comment=comment,
                is_verified_purchase=has_purchased,
            )
        )
        msg = "Thank you! Your review has been published."

    db.session.commit()
    flash(msg, "success")
    return redirect(url_for("main.product_detail", product_id=product_id))


@buyer_bp.route("/cart")
@role_required("buyer")
def cart():
    buyer = current_user()
    summary = _cart_summary(buyer.id)
    return render_template("buyer/cart.html", buyer=buyer, summary=summary)


@buyer_bp.route("/cart/add/<int:product_id>", methods=["POST"])
@role_required("buyer")
@csrf_protect
def add_to_cart(product_id):
    buyer = current_user()
    product = Product.query.get_or_404(product_id)

    if not product.is_available or product.quantity <= 0:
        flash("This produce is currently out of stock.", "warning")
        return redirect(request.referrer or url_for("main.marketplace"))

    try:
        qty = float(request.form.get("quantity", 1))
    except ValueError:
        qty = 1.0

    if qty <= 0:
        qty = 1.0

    existing = CartItem.query.filter_by(buyer_id=buyer.id, product_id=product.id).first()
    new_qty = (existing.quantity + qty) if existing else qty

    if new_qty > product.quantity:
        flash(
            f"Only {product.quantity:g} {product.unit} available from {product.farmer.display_farm}.",
            "warning",
        )
        new_qty = product.quantity

    if existing:
        existing.quantity = round(new_qty, 2)
    else:
        db.session.add(CartItem(buyer_id=buyer.id, product_id=product.id, quantity=round(new_qty, 2)))

    db.session.commit()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        count = CartItem.query.filter_by(buyer_id=buyer.id).count()
        return jsonify({"ok": True, "cart_count": count, "message": f"Added {product.name} to cart."})

    flash(f"Added {product.name} to your cart.", "success")
    return redirect(request.referrer or url_for("buyer.cart"))


@buyer_bp.route("/cart/update/<int:item_id>", methods=["POST"])
@role_required("buyer")
@csrf_protect
def update_cart(item_id):
    buyer = current_user()
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.buyer_id != buyer.id:
        abort(403)

    try:
        qty = float(request.form.get("quantity", 1))
    except ValueError:
        flash("Invalid quantity specified.", "danger")
        return redirect(url_for("buyer.cart"))

    if qty <= 0:
        db.session.delete(cart_item)
        db.session.commit()
        flash("Item removed from cart.", "info")
        return redirect(url_for("buyer.cart"))

    if qty > cart_item.product.quantity:
        qty = cart_item.product.quantity
        flash(f"Adjusted to maximum available stock ({qty:g} {cart_item.product.unit}).", "warning")

    cart_item.quantity = round(qty, 2)
    db.session.commit()
    flash("Cart quantity updated.", "success")
    return redirect(url_for("buyer.cart"))


@buyer_bp.route("/cart/remove/<int:item_id>", methods=["POST"])
@role_required("buyer")
@csrf_protect
def remove_from_cart(item_id):
    buyer = current_user()
    cart_item = CartItem.query.get_or_404(item_id)
    if cart_item.buyer_id != buyer.id:
        abort(403)
    db.session.delete(cart_item)
    db.session.commit()
    flash("Item removed from cart.", "info")
    return redirect(url_for("buyer.cart"))


@buyer_bp.route("/checkout", methods=["POST"])
@role_required("buyer")
@csrf_protect
def checkout():
    buyer = current_user()
    summary = _cart_summary(buyer.id)
    if not summary["entries"]:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("main.marketplace"))

    delivery_address = request.form.get("delivery_address", "").strip() or buyer.address
    delivery_phone = request.form.get("delivery_phone", "").strip() or buyer.phone
    payment_method = request.form.get("payment_method", "UPI")
    buyer_notes = request.form.get("buyer_notes", "").strip()

    if not delivery_address or not delivery_phone:
        flash("Please provide a valid delivery address and contact phone number.", "danger")
        return redirect(url_for("buyer.cart"))

    # Validate stock before placing orders
    by_farmer = defaultdict(list)
    for entry in summary["entries"]:
        prod = entry["product"]
        ci = entry["cart_item"]
        if not prod.is_available or ci.quantity > prod.quantity:
            flash(
                f"Insufficient stock for '{prod.name}' (available: {prod.quantity:g} {prod.unit}).",
                "danger",
            )
            return redirect(url_for("buyer.cart"))
        by_farmer[prod.farmer_id].append(entry)

    created_orders = []
    base_seq = Order.query.count()

    for idx, (farmer_id, entries) in enumerate(by_farmer.items()):
        total_amount = round(sum(e["line_total"] for e in entries), 2)
        platform_fee = round(total_amount * 0.02, 2)
        farmer_earnings = round(total_amount - platform_fee, 2)
        total_savings = round(sum(e["line_savings"] for e in entries), 2)
        is_bulk = buyer.buyer_type == "bulk" or any(e["is_bulk_applied"] for e in entries)

        order = Order(
            order_number=generate_order_number(base_seq + idx + 1),
            buyer_id=buyer.id,
            farmer_id=farmer_id,
            status="Pending",
            total_amount=total_amount,
            farmer_earnings=farmer_earnings,
            platform_fee=platform_fee,
            estimated_savings=total_savings,
            payment_method=payment_method,
            payment_status="Pending" if payment_method == "Cash on Delivery" else "Paid",
            delivery_address=delivery_address,
            delivery_phone=delivery_phone,
            buyer_notes=buyer_notes,
            is_bulk_order=is_bulk,
        )
        db.session.add(order)
        db.session.flush()

        for e in entries:
            prod = e["product"]
            ci = e["cart_item"]
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=prod.id,
                    product_name=prod.name,
                    unit=prod.unit,
                    quantity=ci.quantity,
                    unit_price=e["unit_price"],
                    market_unit_price=prod.benchmark_price,
                    subtotal=e["line_total"],
                )
            )
            prod.quantity = round(prod.quantity - ci.quantity, 2)
            db.session.delete(ci)

        created_orders.append(order)

    db.session.commit()
    order_nums = ", ".join(o.order_number for o in created_orders)
    flash(
        f"Order(s) placed directly with farmer(s): {order_nums}. You saved ₹{summary['total_savings']:,.2f} vs mandi/retail!",
        "success",
    )
    return redirect(url_for("buyer.orders"))


@buyer_bp.route("/orders")
@role_required("buyer")
def orders():
    buyer = current_user()
    buyer_orders = Order.query.filter_by(buyer_id=buyer.id).order_by(Order.created_at.desc()).all()
    total_spent = round(
        sum(o.total_amount for o in buyer_orders if o.status not in ("Rejected", "Cancelled")), 2
    )
    total_saved = round(
        sum(o.estimated_savings for o in buyer_orders if o.status not in ("Rejected", "Cancelled")), 2
    )
    return render_template(
        "buyer/orders.html",
        orders=buyer_orders,
        total_spent=total_spent,
        total_saved=total_saved,
    )


@buyer_bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@role_required("buyer")
@csrf_protect
def cancel_order(order_id):
    buyer = current_user()
    order = Order.query.get_or_404(order_id)
    if order.buyer_id != buyer.id:
        abort(403)

    if order.status != "Pending":
        flash("Only pending orders can be cancelled.", "warning")
        return redirect(url_for("buyer.orders"))

    for item in order.items:
        if item.product:
            item.product.quantity = round(item.product.quantity + item.quantity, 2)

    order.status = "Cancelled"
    if order.payment_status == "Paid":
        order.payment_status = "Refunded"

    db.session.commit()
    flash(f"Order {order.order_number} has been cancelled.", "info")
    return redirect(url_for("buyer.orders"))


@buyer_bp.route("/orders/<int:order_id>/invoice")
@role_required("buyer", "farmer", "admin")
def invoice(order_id):
    user = current_user()
    order = Order.query.get_or_404(order_id)
    if user.role != "admin" and order.buyer_id != user.id and order.farmer_id != user.id:
        abort(403)
    return render_template("buyer/invoice.html", order=order)
