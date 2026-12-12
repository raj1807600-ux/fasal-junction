import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from flask import Blueprint, render_template, request, jsonify
from sqlalchemy import func, or_
from extensions import db
from models import Product, User, Order, MarketBenchmark
from utils import PRODUCT_CATEGORIES, validate_csrf

main_bp = Blueprint("main", __name__)

# Current Indian Internet / Quick-Commerce & Retail Benchmarks (2026 All-India Reference)
INTERNET_PRICE_FEED = [
    {
        "commodity": "Organic Tomatoes",
        "keyword": "Tomato",
        "category": "Vegetables",
        "unit": "kg",
        "internet_min": 35.0,
        "internet_max": 55.0,
        "internet_avg": 48.0,
        "mandi_avg": 46.0,
        "default_farm": 28.0,
        "sources": "BigBasket / Blinkit / Consumer Affairs",
    },
    {
        "commodity": "Nashik Red Onions",
        "keyword": "Onion",
        "category": "Vegetables",
        "unit": "kg",
        "internet_min": 45.0,
        "internet_max": 66.0,
        "internet_avg": 58.0,
        "mandi_avg": 36.0,
        "default_farm": 22.0,
        "sources": "Swiggy Instamart / JioMart / Retail Index",
    },
    {
        "commodity": "Table Potatoes",
        "keyword": "Potato",
        "category": "Vegetables",
        "unit": "kg",
        "internet_min": 23.0,
        "internet_max": 36.0,
        "internet_avg": 33.0,
        "mandi_avg": 28.0,
        "default_farm": 22.0,
        "sources": "DMart Ready / BigBasket / Consumer Affairs",
    },
    {
        "commodity": "1121 Basmati Rice",
        "keyword": "Basmati",
        "category": "Grains & Pulses",
        "unit": "kg",
        "internet_min": 95.0,
        "internet_max": 190.0,
        "internet_avg": 145.0,
        "mandi_avg": 118.0,
        "default_farm": 78.0,
        "sources": "Amazon Fresh / BigBasket / Online Grocers",
    },
    {
        "commodity": "Erode Pure Turmeric",
        "keyword": "Turmeric",
        "category": "Spices & Herbs",
        "unit": "kg",
        "internet_min": 190.0,
        "internet_max": 350.0,
        "internet_avg": 285.0,
        "mandi_avg": 275.0,
        "default_farm": 185.0,
        "sources": "Online Spice Brands / IndiaMart / Retail",
    },
    {
        "commodity": "Raw Forest Honey",
        "keyword": "Honey",
        "category": "Dairy & Honey",
        "unit": "litre",
        "internet_min": 580.0,
        "internet_max": 750.0,
        "internet_avg": 660.0,
        "mandi_avg": 650.0,
        "default_farm": 420.0,
        "sources": "D2C Honey Stores / Amazon / BigBasket",
    },
]


def get_internet_market_prices():
    """Combines live Fasal Junction product prices with current internet retail price ranges."""
    items = []
    for row in INTERNET_PRICE_FEED:
        prod = (
            Product.query.filter(
                Product.is_available.is_(True),
                Product.name.ilike(f"%{row['keyword']}%"),
            )
            .order_by(Product.price.asc())
            .first()
        )
        fasal_price = round(prod.price, 2) if prod else row["default_farm"]
        savings_vs_internet = max(
            0, round(((row["internet_avg"] - fasal_price) / row["internet_avg"]) * 100)
        )
        items.append(
            {
                "commodity": row["commodity"],
                "category": row["category"],
                "unit": row["unit"],
                "fasal_price": fasal_price,
                "product_id": prod.id if prod else None,
                "internet_min": row["internet_min"],
                "internet_max": row["internet_max"],
                "internet_avg": row["internet_avg"],
                "mandi_avg": row["mandi_avg"],
                "savings_pct": savings_vs_internet,
                "rupees_saved": round(max(0.0, row["internet_avg"] - fasal_price), 2),
                "sources": row["sources"],
            }
        )
    return items


@main_bp.route("/")
def index():
    featured_products = (
        Product.query.join(User)
        .filter(Product.is_available.is_(True), Product.quantity > 0, User.is_active.is_(True))
        .order_by(User.is_verified.desc(), Product.created_at.desc())
        .limit(8)
        .all()
    )

    total_farmers = User.query.filter_by(role="farmer", is_active=True).count()
    total_products = Product.query.filter_by(is_available=True).count()
    total_orders = Order.query.count()
    total_savings = db.session.query(func.coalesce(func.sum(Order.estimated_savings), 0.0)).scalar() or 0.0
    benchmarks = MarketBenchmark.query.order_by(MarketBenchmark.id.asc()).limit(5).all()

    return render_template(
        "index.html",
        featured_products=featured_products,
        categories=PRODUCT_CATEGORIES,
        stats={
            "farmers": total_farmers,
            "products": total_products,
            "orders": total_orders,
            "savings": round(total_savings, 2),
        },
        benchmarks=benchmarks,
        internet_prices=get_internet_market_prices(),
    )


@main_bp.route("/marketplace")
def marketplace():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    location = request.args.get("location", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    organic_only = request.args.get("organic", "") == "1"
    bulk_only = request.args.get("bulk", "") == "1"
    sort_by = request.args.get("sort", "newest")

    query = Product.query.join(User).filter(
        Product.is_available.is_(True),
        Product.quantity > 0,
        User.is_active.is_(True),
    )

    if q:
        like_pat = f"%{q}%"
        query = query.filter(
            or_(
                Product.name.ilike(like_pat),
                Product.description.ilike(like_pat),
                Product.category.ilike(like_pat),
                User.farm_name.ilike(like_pat),
            )
        )

    if category:
        query = query.filter(Product.category == category)

    if location:
        query = query.filter(Product.location.ilike(f"%{location}%"))

    if min_price:
        try:
            query = query.filter(Product.price >= float(min_price))
        except ValueError:
            pass

    if max_price:
        try:
            query = query.filter(Product.price <= float(max_price))
        except ValueError:
            pass

    if organic_only:
        query = query.filter(Product.is_organic.is_(True))

    if bulk_only:
        query = query.filter(Product.bulk_price.isnot(None))

    if sort_by == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort_by == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort_by == "savings":
        query = query.order_by((Product.market_price - Product.price).desc())
    else:
        query = query.order_by(User.is_verified.desc(), Product.created_at.desc())

    products = query.all()

    # Distinct locations for filter dropdown
    locations = [
        loc[0]
        for loc in db.session.query(Product.location)
        .filter(Product.is_available.is_(True))
        .distinct()
        .order_by(Product.location.asc())
        .all()
    ]

    return render_template(
        "marketplace.html",
        products=products,
        categories=PRODUCT_CATEGORIES,
        locations=locations,
        filters={
            "q": q,
            "category": category,
            "location": location,
            "min_price": min_price,
            "max_price": max_price,
            "organic": organic_only,
            "bulk": bulk_only,
            "sort": sort_by,
        },
    )


@main_bp.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    related_products = (
        Product.query.filter(
            Product.category == product.category,
            Product.id != product.id,
            Product.is_available.is_(True),
            Product.quantity > 0,
        )
        .limit(4)
        .all()
    )
    internet_match = next(
        (ip for ip in get_internet_market_prices() if ip["category"] == product.category),
        None,
    )
    return render_template(
        "product_detail.html",
        product=product,
        related_products=related_products,
        internet_match=internet_match,
    )


@main_bp.route("/compare")
def compare_products():
    raw_ids = request.args.get("ids", "").strip()
    ids = []
    for part in raw_ids.split(","):
        part = part.strip()
        if part.isdigit():
            val = int(part)
            if val not in ids:
                ids.append(val)
    ids = ids[:4]

    if ids:
        products = Product.query.filter(Product.id.in_(ids), Product.is_available.is_(True)).all()
    else:
        products = (
            Product.query.filter(Product.is_available.is_(True), Product.quantity > 0)
            .order_by(Product.created_at.desc())
            .limit(3)
            .all()
        )
    all_choices = Product.query.filter(Product.is_available.is_(True)).order_by(Product.name.asc()).all()
    return render_template("compare.html", products=products, all_choices=all_choices, selected_ids=[p.id for p in products])


@main_bp.route("/farms-map")
def farms_map():
    farmers = User.query.filter_by(role="farmer", is_active=True).all()
    farms_data = [f.to_map_dict() for f in farmers if f.latitude is not None and f.longitude is not None]
    return render_template("farm_map.html", farms_data=farms_data)


@main_bp.route("/price-transparency")
def price_transparency():
    benchmarks = MarketBenchmark.query.order_by(MarketBenchmark.category.asc()).all()
    return render_template(
        "price_transparency.html",
        benchmarks=benchmarks,
        internet_prices=get_internet_market_prices(),
    )


@main_bp.route("/api/internet-prices")
def api_internet_prices():
    return jsonify(
        {
            "updated_at": datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
            "items": get_internet_market_prices(),
        }
    )


@main_bp.route("/track-order")
def track_order():
    order_number = request.args.get("order_number", "").strip().upper()
    tracked_order = None
    not_found = False

    if order_number:
        tracked_order = Order.query.filter(func.upper(Order.order_number) == order_number).first()
        if not tracked_order:
            not_found = True

    sample_orders = Order.query.order_by(Order.created_at.desc()).limit(4).all()
    return render_template(
        "track_order.html",
        order_number=order_number,
        tracked_order=tracked_order,
        not_found=not_found,
        sample_orders=sample_orders,
    )


@main_bp.route("/api/farms")
def api_farms():
    farmers = User.query.filter_by(role="farmer", is_active=True).all()
    return jsonify([f.to_map_dict() for f in farmers if f.latitude is not None and f.longitude is not None])


def _call_gemini_if_configured(user_msg: str, catalog_ctx: str) -> str | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    system_text = (
        "You are Fasal AI, the friendly agricultural shopping assistant for Fasal Junction (India's direct farmer-to-consumer marketplace). "
        "Answer concisely in the user's language (English or Hinglish). Use the live catalog and internet price data below. "
        "Include relative markdown links like [View Product](/product/1) or [Track Order](/track-order) when helpful.\n\n"
        f"{catalog_ctx}"
    )
    payload = {
        "contents": [{"parts": [{"text": f"{system_text}\n\nBuyer question: {user_msg}"}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 320},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception:
        return None


def _smart_buyer_ai_reply(user_msg: str) -> dict:
    msg = user_msg.strip()
    low = msg.lower()

    active_products = (
        Product.query.join(User)
        .filter(Product.is_available.is_(True), Product.quantity > 0, User.is_active.is_(True))
        .all()
    )
    internet_rates = get_internet_market_prices()

    # Optional live Gemini LLM response if GEMINI_API_KEY is configured
    catalog_summary = "\n".join(
        f"- [ID {p.id}] {p.name} ({p.category}): ₹{p.price:g}/{p.unit}, Mandi ₹{p.benchmark_price:g}, "
        f"Bulk {p.min_bulk_qty or 'N/A'}+ @ ₹{p.bulk_price or 'N/A'}, Farm: {p.farmer.display_farm} ({p.location}), "
        f"Organic: {'Yes' if p.is_organic else 'No'}, Stock: {p.quantity:g} {p.unit}"
        for p in active_products[:15]
    )
    internet_summary = "\n".join(
        f"- {ip['commodity']}: Fasal Junction ₹{ip['fasal_price']:g}/{ip['unit']} vs Internet ₹{ip['internet_min']:g}-₹{ip['internet_max']:g}/{ip['unit']} (Save {ip['savings_pct']}%)"
        for ip in internet_rates
    )
    llm_reply = _call_gemini_if_configured(msg, f"Live Products:\n{catalog_summary}\n\nInternet Prices:\n{internet_summary}")
    if llm_reply:
        return {"reply": llm_reply, "mode": "gemini"}

    # 1. Order ID lookup
    order_match = re.search(r"KD-2026-\d+-[A-Z0-9]+", msg.upper())
    if order_match:
        ord_num = order_match.group(0)
        order = Order.query.filter(func.upper(Order.order_number) == ord_num).first()
        if order:
            return {
                "reply": (
                    f"Order **{order.order_number}** is currently **{order.status}**.\n"
                    f"• Origin Farm: {order.farmer.display_farm} ({order.farmer.location})\n"
                    f"• Total: ₹{order.total_amount:,.2f} (Saved ₹{order.estimated_savings:,.2f} vs Mandi)\n"
                    f"Track live route here: [Track {order.order_number}](/track-order?order_number={order.order_number})"
                ),
                "mode": "local",
            }
        return {
            "reply": f"Order **{ord_num}** database me nahi mila. Aap [Track Order Page](/track-order) par check kar sakte hain.",
            "mode": "local",
        }

    # 2. Greetings / Help
    if any(w in low for w in ["hi", "hello", "hey", "namaste", "hii", "help", "kya kr", "kya kar"]):
        return {
            "reply": (
                "Namaste! Main **Fasal AI** hoon. Mujhse aap kuch bhi pooch sakte hain:\n"
                "• Kisi bhi crop ka price ya stock (e.g., *Tomato, Basmati rice, Honey, Turmeric*)\n"
                "• *Internet vs Fasal Junction* live rate comparison\n"
                "• *Organic* ya *Bulk HoReCa* discount deals\n"
                "• Order tracking (`KD-2026-...`), payment (UPI/COD), aur delivery info!"
            ),
            "mode": "local",
        }

    # 3. Direct product search by keywords in user question
    stop_words = {
        "ka", "ki", "ke", "kya", "hai", "hain", "price", "rate", "cost", "how", "much", "show",
        "me", "tell", "about", "buy", "order", "crop", "crops", "chahiye", "milega", "dikhao",
        "btao", "batao", "available", "stock", "fresh", "best", "in", "on", "the", "a", "for",
    }
    tokens = [t for t in re.findall(r"[a-z0-9]+", low) if len(t) >= 3 and t not in stop_words]
    matched_products = []
    for p in active_products:
        hay = f"{p.name} {p.category} {p.location} {p.description} {p.farmer.display_farm}".lower()
        if any(tok in hay for tok in tokens):
            matched_products.append(p)

    # 4. Organic filter intent
    if "organic" in low and not matched_products:
        matched_products = [p for p in active_products if p.is_organic]

    # 5. Bulk / HoReCa intent
    if any(w in low for w in ["bulk", "wholesale", "horeca", "restaurant", "hostel", "hotel"]):
        bulk_prods = [p for p in active_products if p.bulk_price and p.min_bulk_qty]
        if bulk_prods:
            lines = [
                f"• [{p.name}](/product/{p.id}) — Retail ₹{p.price:g}/{p.unit} → **Bulk ₹{p.bulk_price:g}/{p.unit}** (Min {p.min_bulk_qty:g} {p.unit})"
                for p in bulk_prods[:5]
            ]
            return {
                "reply": "Yeh rahe **Bulk & HoReCa Discount** options:\n" + "\n".join(lines) + "\n\n[Browse All Bulk Deals](/marketplace?bulk=1)",
                "mode": "local",
            }

    # 6. Internet / Mandi comparison intent
    if any(w in low for w in ["internet", "online", "bigbasket", "blinkit", "mandi", "compare", "sasta", "saving", "cheap"]):
        lines = [
            f"• **{ip['commodity']}**: Fasal Junction **₹{ip['fasal_price']:g}/{ip['unit']}** vs Internet ₹{ip['internet_min']:g}–₹{ip['internet_max']:g}/{ip['unit']} (**Save {ip['savings_pct']}%**)"
            for ip in internet_rates[:5]
        ]
        return {
            "reply": "**Live Internet vs Fasal Junction Price Comparison:**\n" + "\n".join(lines) + "\n\n[Full Price Transparency Report](/price-transparency)",
            "mode": "local",
        }

    # Return matched products if found
    if matched_products:
        lines = []
        for p in matched_products[:4]:
            bulk_note = f" | Bulk {p.min_bulk_qty:g}+ @ ₹{p.bulk_price:g}" if p.bulk_price and p.min_bulk_qty else ""
            lines.append(
                f"• [{p.name}](/product/{p.id}) — **₹{p.price:g}/{p.unit}** (Mandi ₹{p.benchmark_price:g}, Save {p.savings_pct}%{bulk_note}) • {p.location}"
            )
        return {
            "reply": "Mujhe aapki query ke hisaab se ye fresh harvests mile:\n" + "\n".join(lines),
            "mode": "local",
        }

    # 7. Payment / Checkout / Farmer payout / Track info
    if any(w in low for w in ["pay", "payment", "upi", "cod", "cash", "checkout", "cart"]):
        return {
            "reply": (
                "Fasal Junction par **UPI**, **Cash on Delivery (COD)**, aur **Bank Transfer / Bulk Credit** options available hain.\n"
                "Kisi bhi product par **Add to Cart** karke [Your Cart](/buyer/cart) se direct checkout kar sakte hain — 98% paisa seedha farmer ko milta hai!"
            ),
            "mode": "local",
        }

    if any(w in low for w in ["track", "status", "delivery", "dispatch", "cancel"]):
        return {
            "reply": (
                "Aap apna order 2 tariko se track kar sakte hain:\n"
                "• Bina login ke [Track Order Page](/track-order) par Order Number daal kar\n"
                "• Ya [Buyer Login](/auth/login/buyer) ke baad **Orders** section me live 5-step progress dekh kar."
            ),
            "mode": "local",
        }

    if any(w in low for w in ["farmer", "middleman", "commission", "fee", "payout"]):
        return {
            "reply": (
                "Fasal Junction beech ke middlemen ko hata deta hai — order value ka **98% seedha farmer** ko milta hai (sirf 2% platform upkeep), "
                "aur buyers ko mandi/internet retail se **20–40% bachat** hoti hai."
            ),
            "mode": "local",
        }

    # 8. Storage / Freshness / General advice fallback
    if any(w in low for w in ["store", "storage", "fresh", "shelf", "keep", "recipe", "cook", "benefit", "health"]):
        return {
            "reply": (
                "Farm-fresh produce zyada der fresh rakhne ke liye:\n"
                "• Tomatoes ko room temperature par stem-side down rakhein (fridge me nahi).\n"
                "• Onions & Potatoes ko cool, dry, ventilated jute/mesh basket me alag-alag rakhein.\n"
                "• Raw forest honey & Erode turmeric ko airtight glass jar me dhoop se door rakhein.\n\n"
                "Fresh stock dekhne ke liye [Marketplace](/marketplace) dekhein!"
            ),
            "mode": "local",
        }

    q_encoded = urllib.request.quote(msg[:60])
    return {
        "reply": (
            f"Aap **'{msg}'** ke baare me pooch rahe hain. Main live prices, crops, organic/bulk deals, aur order tracking me madad kar sakta hoon.\n"
            f"• [Marketplace me '{msg[:25]}' search karein](/marketplace?q={q_encoded})\n"
            f"• [Internet vs Farm Prices dekhein](/price-transparency)"
        ),
        "mode": "local",
    }


@main_bp.route("/api/ai-chat", methods=["POST"])
def api_ai_chat():
    if not validate_csrf():
        return jsonify({"error": "Security token expired. Please refresh the page."}), 403

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Please type a question for Fasal AI."}), 400

    result = _smart_buyer_ai_reply(message[:400])
    return jsonify(result)
