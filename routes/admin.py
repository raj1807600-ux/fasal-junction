import csv
import io
from collections import defaultdict
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, Response
from sqlalchemy import func
from extensions import db
from models import User, Product, Order, MarketBenchmark, utcnow
from utils import role_required, csrf_protect, PRODUCT_CATEGORIES, PRODUCT_UNITS

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    total_farmers = User.query.filter_by(role="farmer").count()
    verified_farmers = User.query.filter_by(role="farmer", is_verified=True).count()
    pending_farmers = User.query.filter_by(role="farmer", is_verified=False).count()
    total_buyers = User.query.filter_by(role="buyer").count()
    total_products = Product.query.count()
    total_orders = Order.query.count()

    valid_orders = Order.query.filter(Order.status.notin_(["Rejected", "Cancelled"])).all()
    gmv = round(sum(o.total_amount for o in valid_orders), 2)
    farmer_payouts = round(sum(o.farmer_earnings for o in valid_orders), 2)
    platform_fees = round(sum(o.platform_fee for o in valid_orders), 2)
    consumer_savings = round(sum(o.estimated_savings for o in valid_orders), 2)
    avg_order_value = round(gmv / len(valid_orders), 2) if valid_orders else 0.0
    verification_rate = round((verified_farmers / total_farmers) * 100) if total_farmers else 0

    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(6).all()
    unverified_list = User.query.filter_by(role="farmer", is_verified=False).all()
    farms_map = [
        f.to_map_dict()
        for f in User.query.filter_by(role="farmer").all()
        if f.latitude is not None and f.longitude is not None
    ]

    return render_template(
        "admin/dashboard.html",
        metrics={
            "farmers": total_farmers,
            "verified_farmers": verified_farmers,
            "pending_farmers": pending_farmers,
            "buyers": total_buyers,
            "products": total_products,
            "orders": total_orders,
            "gmv": gmv,
            "farmer_payouts": farmer_payouts,
            "platform_fees": platform_fees,
            "consumer_savings": consumer_savings,
            "avg_order_value": avg_order_value,
            "verification_rate": verification_rate,
        },
        recent_orders=recent_orders,
        unverified_list=unverified_list,
        farms_map=farms_map,
    )


@admin_bp.route("/analytics-data")
@role_required("admin")
def analytics_data():
    orders = Order.query.order_by(Order.created_at.asc()).all()
    today = utcnow().date()
    daily_gmv = {(today - timedelta(days=i)).strftime("%b %d"): 0.0 for i in range(13, -1, -1)}
    status_counts = defaultdict(int)

    for order in orders:
        status_counts[order.status] += 1
        if order.status not in ("Rejected", "Cancelled"):
            day_label = order.created_at.strftime("%b %d")
            if day_label in daily_gmv:
                daily_gmv[day_label] = round(daily_gmv[day_label] + order.total_amount, 2)

    cat_rows = (
        db.session.query(Product.category, func.count(Product.id))
        .group_by(Product.category)
        .all()
    )

    return jsonify(
        {
            "daily_labels": list(daily_gmv.keys()),
            "daily_gmv": list(daily_gmv.values()),
            "status_labels": list(status_counts.keys()) or ["No Orders"],
            "status_values": list(status_counts.values()) or [0],
            "category_labels": [r[0] for r in cat_rows] or ["None"],
            "category_counts": [r[1] for r in cat_rows] or [0],
        }
    )


@admin_bp.route("/users")
@role_required("admin")
def users():
    role_filter = request.args.get("role", "").strip()
    query = User.query
    if role_filter in ("farmer", "buyer", "admin"):
        query = query.filter_by(role=role_filter)
    user_list = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=user_list, role_filter=role_filter)


@admin_bp.route("/users/<int:user_id>/verify", methods=["POST"])
@role_required("admin")
@csrf_protect
def toggle_verify(user_id):
    user = User.query.get_or_404(user_id)
    user.is_verified = not user.is_verified
    db.session.commit()
    flash(
        f"Farmer '{user.display_farm}' is now {'Verified' if user.is_verified else 'Unverified'}.",
        "success",
    )
    return redirect(request.referrer or url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@role_required("admin")
@csrf_protect
def toggle_active(user_id):
    user = User.query.get_or_404(user_id)
    if user.role == "admin":
        flash("Cannot suspend an administrator account.", "warning")
        return redirect(url_for("admin.users"))
    user.is_active = not user.is_active
    db.session.commit()
    flash(f"User '{user.full_name}' has been {'activated' if user.is_active else 'suspended'}.", "info")
    return redirect(request.referrer or url_for("admin.users"))


@admin_bp.route("/products")
@role_required("admin")
def products():
    all_products = Product.query.order_by(Product.created_at.desc()).all()
    return render_template("admin/products.html", products=all_products)


@admin_bp.route("/products/<int:product_id>/toggle", methods=["POST"])
@role_required("admin")
@csrf_protect
def toggle_product(product_id):
    product = Product.query.get_or_404(product_id)
    product.is_available = not product.is_available
    db.session.commit()
    flash(f"Product '{product.name}' availability updated.", "info")
    return redirect(url_for("admin.products"))


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@role_required("admin")
@csrf_protect
def delete_product(product_id):
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    flash(f"Removed product '{product.name}' from platform.", "info")
    return redirect(url_for("admin.products"))


@admin_bp.route("/orders")
@role_required("admin")
def orders():
    status_filter = request.args.get("status", "").strip()
    query = Order.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    all_orders = query.order_by(Order.created_at.desc()).all()
    return render_template(
        "admin/orders.html",
        orders=all_orders,
        status_filter=status_filter,
        statuses=Order.ALL_STATUSES,
    )


@admin_bp.route("/benchmarks", methods=["GET", "POST"])
@role_required("admin")
@csrf_protect
def benchmarks():
    if request.method == "POST":
        commodity = request.form.get("commodity_name", "").strip()
        category = request.form.get("category", "Vegetables")
        unit = request.form.get("unit", "kg")
        region = request.form.get("region", "All India").strip()
        try:
            mandi_price = float(request.form.get("mandi_avg_price", 0))
            farm_price = float(request.form.get("farm_gate_avg_price", 0))
        except ValueError:
            flash("Prices must be numeric.", "danger")
            return redirect(url_for("admin.benchmarks"))

        if not commodity or mandi_price <= 0 or farm_price <= 0:
            flash("All fields and positive prices are required.", "danger")
            return redirect(url_for("admin.benchmarks"))

        db.session.add(
            MarketBenchmark(
                commodity_name=commodity,
                category=category,
                mandi_avg_price=round(mandi_price, 2),
                farm_gate_avg_price=round(farm_price, 2),
                unit=unit,
                region=region,
            )
        )
        db.session.commit()
        flash(f"Added benchmark for {commodity}.", "success")
        return redirect(url_for("admin.benchmarks"))

    items = MarketBenchmark.query.order_by(MarketBenchmark.category.asc()).all()
    return render_template(
        "admin/benchmarks.html",
        benchmarks=items,
        categories=PRODUCT_CATEGORIES,
        units=PRODUCT_UNITS,
    )


@admin_bp.route("/benchmarks/<int:bid>/delete", methods=["POST"])
@role_required("admin")
@csrf_protect
def delete_benchmark(bid):
    b = MarketBenchmark.query.get_or_404(bid)
    db.session.delete(b)
    db.session.commit()
    flash("Benchmark entry deleted.", "info")
    return redirect(url_for("admin.benchmarks"))


@admin_bp.route("/export-orders")
@role_required("admin")
def export_orders():
    """Exports platform order ledger as CSV for admin auditing."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Order Number", "Date", "Buyer", "Farmer", "Status", "Total (INR)", "Farmer Payout (INR)", "Platform Fee (INR)", "Buyer Savings (INR)"])
    for o in Order.query.order_by(Order.created_at.desc()).all():
        writer.writerow([
            o.order_number,
            o.created_at.strftime("%Y-%m-%d %H:%M"),
            o.buyer.full_name,
            o.farmer.display_farm,
            o.status,
            f"{o.total_amount:.2f}",
            f"{o.farmer_earnings:.2f}",
            f"{o.platform_fee:.2f}",
            f"{o.estimated_savings:.2f}",
        ])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=fasal_junction_orders_report.csv"},
    )
