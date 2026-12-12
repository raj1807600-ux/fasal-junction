from datetime import datetime, timezone
from flask import Blueprint, render_template, request, jsonify
from models import Product, Order, MarketBenchmark, User
from utils import validate_csrf
from ml_engine import (
    COMMODITY_CATALOG,
    REGION_FACTORS,
    analyze_onion_image,
    predict_mandi_price,
    build_demand_and_pricing_insights,
)

ai_bp = Blueprint("ai", __name__, url_prefix="/fasal-ai")


@ai_bp.route("/")
def hub():
    products = Product.query.join(User).filter(Product.is_available.is_(True), User.is_active.is_(True)).all()
    orders = Order.query.all()
    demand_insights = build_demand_and_pricing_insights(products, orders)[:6]

    default_prediction = predict_mandi_price(
        commodity="Nashik Red Onions",
        region="Maharashtra",
        month=datetime.now(timezone.utc).month,
    )

    return render_template(
        "ai/hub.html",
        commodities=list(COMMODITY_CATALOG.keys()),
        regions=list(REGION_FACTORS.keys()),
        current_month=datetime.now(timezone.utc).month,
        default_prediction=default_prediction,
        demand_insights=demand_insights,
    )


@ai_bp.route("/onion-quality", methods=["POST"])
def onion_quality():
    if not validate_csrf():
        return jsonify({"error": "Security token expired. Refresh and retry."}), 403

    image_file = request.files.get("onion_image")
    if not image_file or not image_file.filename:
        return jsonify({"error": "Please upload an onion image (PNG, JPG, WEBP)."}), 400

    ext = image_file.filename.rsplit(".", 1)[-1].lower() if "." in image_file.filename else ""
    if ext not in {"png", "jpg", "jpeg", "webp"}:
        return jsonify({"error": "Unsupported file type. Please upload PNG, JPG, JPEG, or WEBP."}), 400

    try:
        result = analyze_onion_image(image_file.stream)
        return jsonify({"ok": True, **result})
    except Exception:
        return jsonify({"error": "Could not decode image. Please upload a valid photo."}), 400


@ai_bp.route("/predict-price", methods=["POST"])
def price_predict():
    if not validate_csrf():
        return jsonify({"error": "Security token expired. Refresh and retry."}), 403

    data = request.get_json(silent=True) or request.form
    commodity = data.get("commodity", "Nashik Red Onions")
    region = data.get("region", "Maharashtra")
    try:
        month = int(data.get("month", datetime.now(timezone.utc).month))
    except (TypeError, ValueError):
        month = datetime.now(timezone.utc).month

    arrival_level = data.get("arrival_level", "normal")
    demand_level = data.get("demand_level", "normal")

    # Look up live benchmark from DB if matching commodity exists
    keyword = commodity.split()[0]
    bench = MarketBenchmark.query.filter(MarketBenchmark.commodity_name.ilike(f"%{keyword}%")).first()
    live_bench_price = bench.mandi_avg_price if bench else None

    result = predict_mandi_price(
        commodity=commodity,
        region=region,
        month=month,
        arrival_level=arrival_level,
        demand_level=demand_level,
        live_benchmark_price=live_bench_price,
    )
    return jsonify({"ok": True, **result})


@ai_bp.route("/demand-forecast")
def demand_forecast():
    products = Product.query.join(User).filter(Product.is_available.is_(True), User.is_active.is_(True)).all()
    orders = Order.query.all()
    return jsonify({"ok": True, "insights": build_demand_and_pricing_insights(products, orders)})
