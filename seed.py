import os
from datetime import timedelta
from extensions import db
from models import User, Product, Order, OrderItem, MarketBenchmark, Review, utcnow


def seed_database():
    """Seeds realistic Indian AgriTech demonstration data if database is empty."""
    if User.query.first() is not None:
        return

    now = utcnow()

    # 1. Admin Account
    admin = User(
        full_name="Dr. Aarav Sharma",
        email="admin@fasaljunction.in",
        role="admin",
        phone="+91 98100 00001",
        location="New Delhi, Delhi",
        state="Delhi",
        latitude=28.6139,
        longitude=77.2090,
        is_verified=True,
        is_active=True,
    )
    admin.set_password(os.environ.get("ADMIN_PASSWORD", "Admin@123"))

    # 2. Verified & Pending Farmers across India
    farmer1 = User(
        full_name="Rajeshwar Patil",
        email="rajeshwar@farm.in",
        role="farmer",
        phone="+91 98230 11223",
        farm_name="Sahyadri Organic Orchards",
        farm_size_acres=14.5,
        location="Nashik, Maharashtra",
        state="Maharashtra",
        latitude=19.9975,
        longitude=73.7898,
        is_verified=True,
        is_active=True,
    )
    farmer1.set_password(os.environ.get("DEMO_FARMER_PASSWORD", "Farmer@123"))

    farmer2 = User(
        full_name="Harpreet Singh Gill",
        email="harpreet@farm.in",
        role="farmer",
        phone="+91 98140 55667",
        farm_name="Satluj Heritage Grain Farms",
        farm_size_acres=28.0,
        location="Ludhiana, Punjab",
        state="Punjab",
        latitude=30.9010,
        longitude=75.8573,
        is_verified=True,
        is_active=True,
    )
    farmer2.set_password(os.environ.get("DEMO_FARMER_PASSWORD", "Farmer@123"))

    farmer3 = User(
        full_name="Meenakshi Devi",
        email="meenakshi@farm.in",
        role="farmer",
        phone="+91 94430 77889",
        farm_name="Nilgiri Spice & Honey Collective",
        farm_size_acres=8.2,
        location="Erode, Tamil Nadu",
        state="Tamil Nadu",
        latitude=11.3410,
        longitude=77.7172,
        is_verified=True,
        is_active=True,
    )
    farmer3.set_password(os.environ.get("DEMO_FARMER_PASSWORD", "Farmer@123"))

    farmer4 = User(
        full_name="Mahendra Kushwaha",
        email="mahendra@farm.in",
        role="farmer",
        phone="+91 99350 44112",
        farm_name="Ganga Valley Fresh Produce",
        farm_size_acres=11.0,
        location="Varanasi, Uttar Pradesh",
        state="Uttar Pradesh",
        latitude=25.3176,
        longitude=82.9739,
        is_verified=False,  # Pending admin verification for demo
        is_active=True,
    )
    farmer4.set_password(os.environ.get("DEMO_FARMER_PASSWORD", "Farmer@123"))

    # 3. Consumer & Bulk Buyer Accounts
    buyer_consumer = User(
        full_name="Ananya Deshmukh",
        email="ananya@buyer.in",
        role="buyer",
        buyer_type="consumer",
        phone="+91 98201 33445",
        address="Flat 402, Green Park Residency, Koregaon Park, Pune",
        location="Pune, Maharashtra",
        state="Maharashtra",
        latitude=18.5204,
        longitude=73.8567,
        is_verified=True,
        is_active=True,
    )
    buyer_consumer.set_password(os.environ.get("DEMO_BUYER_PASSWORD", "Buyer@123"))

    buyer_bulk = User(
        full_name="Vikram Mehta (FreshKart HoReCa)",
        email="vikram@bulkbuyer.in",
        role="buyer",
        buyer_type="bulk",
        phone="+91 98111 99887",
        address="Plot 18, Okhla Cold Chain Hub, Phase II, New Delhi",
        location="New Delhi, Delhi",
        state="Delhi",
        latitude=28.5355,
        longitude=77.2732,
        is_verified=True,
        is_active=True,
    )
    buyer_bulk.set_password(os.environ.get("DEMO_BUYER_PASSWORD", "Buyer@123"))

    db.session.add_all([admin, farmer1, farmer2, farmer3, farmer4, buyer_consumer, buyer_bulk])
    db.session.flush()

    # 4. Seed Agricultural Products
    products = [
        Product(
            farmer_id=farmer1.id,
            name="Heirloom Vine-Ripened Organic Tomatoes",
            category="Vegetables",
            quantity=850,
            unit="kg",
            price=28.0,
            market_price=46.0,
            min_bulk_qty=50,
            bulk_price=24.0,
            location="Nashik, Maharashtra",
            latitude=19.9975,
            longitude=73.7898,
            harvest_date="2026-12-10",
            quality_grade="Organic Certified",
            is_organic=True,
            description="Hand-picked morning harvest from Sahyadri foothills. Zero synthetic pesticides, naturally sweet, ideal for households and restaurant kitchens.",
            image_path="images/prod-tomatoes.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer1.id,
            name="GI-Tagged Nashik Red Onions & Baby Potatoes",
            category="Vegetables",
            quantity=2400,
            unit="kg",
            price=22.0,
            market_price=36.0,
            min_bulk_qty=100,
            bulk_price=19.0,
            location="Nashik, Maharashtra",
            latitude=20.0110,
            longitude=73.7903,
            harvest_date="2026-12-08",
            quality_grade="Grade A+",
            is_organic=False,
            description="Cured, crisp, long-shelf-life Nashik red onions and golden table potatoes direct from farm storage without APMC auction markups.",
            image_path="images/prod-potatoes.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer1.id,
            name="Ratnagiri Alphonso & Bhagwa Pomegranate Crate",
            category="Fruits",
            quantity=320,
            unit="crate",
            price=680.0,
            market_price=1050.0,
            min_bulk_qty=10,
            bulk_price=610.0,
            location="Nashik, Maharashtra",
            latitude=19.9700,
            longitude=73.8100,
            harvest_date="2026-12-11",
            quality_grade="Export Quality",
            is_organic=True,
            description="Carbide-free naturally ripened orchard fruits packed in ventilated 10 kg farm crates for maximum freshness in transit.",
            image_path="images/cat-fruits.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer2.id,
            name="1121 Steam Aged Basmati Rice (Single Origin)",
            category="Grains & Pulses",
            quantity=5000,
            unit="kg",
            price=78.0,
            market_price=118.0,
            min_bulk_qty=100,
            bulk_price=71.0,
            location="Ludhiana, Punjab",
            latitude=30.9010,
            longitude=75.8573,
            harvest_date="2026-11-22",
            quality_grade="Export Quality",
            is_organic=False,
            description="Extra-long grain aromatic 1121 Basmati milled cleanly at our farmer producer cooperative. Zero polishing wax or blending.",
            image_path="images/cat-grains.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer2.id,
            name="Sharbati Whole Wheat & Organic Toor Dal",
            category="Grains & Pulses",
            quantity=3200,
            unit="kg",
            price=54.0,
            market_price=82.0,
            min_bulk_qty=100,
            bulk_price=48.0,
            location="Ludhiana, Punjab",
            latitude=30.9200,
            longitude=75.8400,
            harvest_date="2026-11-28",
            quality_grade="Grade A+",
            is_organic=True,
            description="Unpolished protein-rich grains and pulses cleaned via gravity separator, direct from Punjab FPO storage.",
            image_path="images/cat-grains.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer3.id,
            name="Erode High-Curcumin Turmeric & Guntur Chilli Pack",
            category="Spices & Herbs",
            quantity=640,
            unit="kg",
            price=185.0,
            market_price=275.0,
            min_bulk_qty=25,
            bulk_price=165.0,
            location="Erode, Tamil Nadu",
            latitude=11.3410,
            longitude=77.7172,
            harvest_date="2026-12-04",
            quality_grade="Organic Certified",
            is_organic=True,
            description="Sun-dried Erode turmeric with >5.2% natural curcumin, stone-ground in small batches with zero artificial color.",
            image_path="images/prod-spices.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer3.id,
            name="Raw Multiflora Nilgiri Forest Honey",
            category="Dairy & Honey",
            quantity=210,
            unit="litre",
            price=420.0,
            market_price=650.0,
            min_bulk_qty=15,
            bulk_price=380.0,
            location="Erode, Tamil Nadu",
            latitude=11.3900,
            longitude=77.6900,
            harvest_date="2026-12-06",
            quality_grade="Organic Certified",
            is_organic=True,
            description="Unheated, unfiltered raw wild forest honey ethically harvested by Nilgiri tribal apiary collectives. NMR purity tested.",
            image_path="images/prod-honey.png",
            is_available=True,
        ),
        Product(
            farmer_id=farmer4.id,
            name="Fresh Farm-Picked Green Vegetables Basket",
            category="Vegetables",
            quantity=450,
            unit="kg",
            price=34.0,
            market_price=55.0,
            min_bulk_qty=40,
            bulk_price=29.0,
            location="Varanasi, Uttar Pradesh",
            latitude=25.3176,
            longitude=82.9739,
            harvest_date="2026-12-11",
            quality_grade="Grade A",
            is_organic=False,
            description="Morning harvest of tender okra, palak, bottle gourd, and brinjal from alluvial Ganga plains.",
            image_path="images/cat-vegetables.png",
            is_available=True,
        ),
    ]
    db.session.add_all(products)
    db.session.flush()

    # 5. Seed Realistic Historical & Active Orders (for rich Chart.js dashboards)
    sample_orders_spec = [
        {
            "order_number": "KD-2026-1001-A1F2",
            "buyer": buyer_consumer,
            "farmer": farmer1,
            "product": products[0],
            "qty": 10,
            "status": "Delivered",
            "payment": "UPI",
            "days_ago": 14,
            "is_bulk": False,
        },
        {
            "order_number": "KD-2026-1002-B3C4",
            "buyer": buyer_bulk,
            "farmer": farmer1,
            "product": products[1],
            "qty": 200,
            "status": "Delivered",
            "payment": "Bank Transfer / Bulk Credit",
            "days_ago": 10,
            "is_bulk": True,
        },
        {
            "order_number": "KD-2026-1003-D5E6",
            "buyer": buyer_bulk,
            "farmer": farmer2,
            "product": products[3],
            "qty": 150,
            "status": "Dispatched",
            "payment": "Bank Transfer / Bulk Credit",
            "days_ago": 5,
            "is_bulk": True,
        },
        {
            "order_number": "KD-2026-1004-F7A8",
            "buyer": buyer_consumer,
            "farmer": farmer3,
            "product": products[6],
            "qty": 3,
            "status": "Accepted",
            "payment": "UPI",
            "days_ago": 2,
            "is_bulk": False,
        },
        {
            "order_number": "KD-2026-1005-C9D0",
            "buyer": buyer_consumer,
            "farmer": farmer1,
            "product": products[2],
            "qty": 2,
            "status": "Pending",
            "payment": "Cash on Delivery",
            "days_ago": 0,
            "is_bulk": False,
        },
        {
            "order_number": "KD-2026-1006-E2B4",
            "buyer": buyer_bulk,
            "farmer": farmer3,
            "product": products[5],
            "qty": 40,
            "status": "Delivered",
            "payment": "UPI",
            "days_ago": 7,
            "is_bulk": True,
        },
    ]

    for spec in sample_orders_spec:
        prod = spec["product"]
        qty = spec["qty"]
        unit_price = prod.effective_unit_price(qty)
        total = round(unit_price * qty, 2)
        fee = round(total * 0.02, 2)
        earnings = round(total - fee, 2)
        savings = round((prod.benchmark_price - unit_price) * qty, 2)
        created_dt = now - timedelta(days=spec["days_ago"])

        order = Order(
            order_number=spec["order_number"],
            buyer_id=spec["buyer"].id,
            farmer_id=spec["farmer"].id,
            status=spec["status"],
            total_amount=total,
            farmer_earnings=earnings,
            platform_fee=fee,
            estimated_savings=max(0.0, savings),
            payment_method=spec["payment"],
            payment_status="Paid" if spec["payment"] != "Cash on Delivery" or spec["status"] == "Delivered" else "Pending",
            delivery_address=spec["buyer"].address,
            delivery_phone=spec["buyer"].phone,
            buyer_notes="Morning delivery preferred" if not spec["is_bulk"] else "Cold-chain dock bay #2",
            is_bulk_order=spec["is_bulk"],
            created_at=created_dt,
            updated_at=created_dt,
        )
        db.session.add(order)
        db.session.flush()

        item = OrderItem(
            order_id=order.id,
            product_id=prod.id,
            product_name=prod.name,
            unit=prod.unit,
            quantity=qty,
            unit_price=unit_price,
            market_unit_price=prod.benchmark_price,
            subtotal=total,
        )
        db.session.add(item)

    # 6. Seed Mandi vs Farm-Gate Transparency Benchmarks
    benchmarks = [
        MarketBenchmark(commodity_name="Organic Tomatoes", category="Vegetables", mandi_avg_price=46.0, farm_gate_avg_price=28.0, unit="kg", region="Maharashtra"),
        MarketBenchmark(commodity_name="Nashik Red Onions", category="Vegetables", mandi_avg_price=36.0, farm_gate_avg_price=22.0, unit="kg", region="Maharashtra"),
        MarketBenchmark(commodity_name="1121 Basmati Rice", category="Grains & Pulses", mandi_avg_price=118.0, farm_gate_avg_price=78.0, unit="kg", region="Punjab"),
        MarketBenchmark(commodity_name="Erode Turmeric", category="Spices & Herbs", mandi_avg_price=275.0, farm_gate_avg_price=185.0, unit="kg", region="Tamil Nadu"),
        MarketBenchmark(commodity_name="Raw Forest Honey", category="Dairy & Honey", mandi_avg_price=650.0, farm_gate_avg_price=420.0, unit="litre", region="Tamil Nadu"),
        MarketBenchmark(commodity_name="Alphonso Mango Crate", category="Fruits", mandi_avg_price=1050.0, farm_gate_avg_price=680.0, unit="crate", region="Konkan / Nashik"),
    ]
    db.session.add_all(benchmarks)
    db.session.commit()
    seed_reviews_if_missing()


def seed_reviews_if_missing():
    """Seeds initial verified buyer reviews if reviews table is empty (safe for existing DBs)."""
    if Review.query.first() is not None:
        return

    buyer_c = User.query.filter_by(email="ananya@buyer.in").first()
    buyer_b = User.query.filter_by(email="vikram@bulkbuyer.in").first()
    prods = Product.query.order_by(Product.id.asc()).all()
    if not buyer_c or not prods:
        return

    sample_reviews = [
        (prods[0].id, buyer_c.id, 5, "Extremely fresh vine tomatoes, arrived in 24 hours without bruising. Much sweeter than supermarket stock.", True),
        (prods[1].id, (buyer_b or buyer_c).id, 5, "Uniform size and dry cured Nashik onions — great bulk rate for our restaurant kitchen.", True),
        (prods[3].id if len(prods) > 3 else prods[0].id, (buyer_b or buyer_c).id, 5, "Authentic long-grain 1121 Basmati, zero adulteration and huge savings vs wholesale distributors.", True),
        (prods[5].id if len(prods) > 5 else prods[0].id, (buyer_b or buyer_c).id, 5, "Deep golden Erode turmeric with strong aroma. Verified farm batch!", True),
        (prods[6].id if len(prods) > 6 else prods[0].id, buyer_c.id, 4, "Pure raw multiflora honey, clean glass jar packaging.", True),
    ]
    for pid, bid, rating, comment, verified in sample_reviews:
        db.session.add(
            Review(product_id=pid, buyer_id=bid, rating=rating, comment=comment, is_verified_purchase=verified)
        )
    db.session.commit()
