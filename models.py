from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="buyer", index=True)  # farmer | buyer | admin
    phone = db.Column(db.String(30), nullable=False, default="")

    # Buyer fields
    buyer_type = db.Column(db.String(20), nullable=False, default="consumer")  # consumer | bulk
    address = db.Column(db.String(255), nullable=False, default="")

    # Farmer & geographic fields
    farm_name = db.Column(db.String(150), nullable=False, default="")
    farm_size_acres = db.Column(db.Float, nullable=True)
    location = db.Column(db.String(150), nullable=False, default="")
    state = db.Column(db.String(80), nullable=False, default="")
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)

    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    # Relationships
    products = db.relationship("Product", back_populates="farmer", cascade="all, delete-orphan", lazy=True)
    cart_items = db.relationship("CartItem", back_populates="buyer", cascade="all, delete-orphan", lazy=True)
    buyer_orders = db.relationship(
        "Order", foreign_keys="Order.buyer_id", back_populates="buyer", lazy=True
    )
    farmer_orders = db.relationship(
        "Order", foreign_keys="Order.farmer_id", back_populates="farmer", lazy=True
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def display_farm(self) -> str:
        return self.farm_name or f"{self.full_name}'s Farm"

    def to_map_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.full_name,
            "farm_name": self.display_farm,
            "location": self.location,
            "state": self.state,
            "lat": self.latitude,
            "lng": self.longitude,
            "is_verified": self.is_verified,
            "product_count": len([p for p in self.products if p.is_available and p.quantity > 0]),
        }


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False, index=True)
    quantity = db.Column(db.Float, nullable=False, default=0.0)
    unit = db.Column(db.String(30), nullable=False, default="kg")
    price = db.Column(db.Float, nullable=False)
    market_price = db.Column(db.Float, nullable=True)  # Traditional Mandi / Retail benchmark
    min_bulk_qty = db.Column(db.Float, nullable=True)
    bulk_price = db.Column(db.Float, nullable=True)
    location = db.Column(db.String(150), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    harvest_date = db.Column(db.String(40), nullable=False, default="")
    quality_grade = db.Column(db.String(50), nullable=False, default="Grade A")
    is_organic = db.Column(db.Boolean, nullable=False, default=False)
    description = db.Column(db.Text, nullable=False, default="")
    image_path = db.Column(db.String(255), nullable=False, default="images/cat-vegetables.png")
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    farmer = db.relationship("User", back_populates="products")
    cart_items = db.relationship("CartItem", back_populates="product", cascade="all, delete-orphan")
    reviews = db.relationship("Review", back_populates="product", cascade="all, delete-orphan", order_by="Review.created_at.desc()")

    @property
    def benchmark_price(self) -> float:
        """Returns traditional mandi/retail price for comparison (falls back to +28% middleman markup)."""
        if self.market_price and self.market_price > self.price:
            return round(self.market_price, 2)
        return round(self.price * 1.32, 2)

    @property
    def savings_pct(self) -> int:
        bench = self.benchmark_price
        if bench <= 0:
            return 0
        return max(0, round(((bench - self.price) / bench) * 100))

    def effective_unit_price(self, qty: float) -> float:
        if self.bulk_price and self.min_bulk_qty and qty >= self.min_bulk_qty:
            return round(self.bulk_price, 2)
        return round(self.price, 2)

    @property
    def avg_rating(self) -> float:
        if not self.reviews:
            return 0.0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self) -> int:
        return len(self.reviews)

    @property
    def estimated_delivery(self) -> str:
        cat = (self.category or "").lower()
        if "vegetable" in cat or "fruit" in cat:
            return "24–48 hrs (Cold-Chain Fresh)"
        return "2–4 days (Farm Direct Dispatch)"


class CartItem(db.Model):
    __tablename__ = "cart_items"

    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity = db.Column(db.Float, nullable=False, default=1.0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    buyer = db.relationship("User", back_populates="cart_items")
    product = db.relationship("Product", back_populates="cart_items")


class Order(db.Model):
    __tablename__ = "orders"

    STATUS_FLOW = ["Pending", "Accepted", "Packed", "Dispatched", "Delivered"]
    ALL_STATUSES = ["Pending", "Accepted", "Packed", "Dispatched", "Delivered", "Rejected", "Cancelled"]

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    farmer_earnings = db.Column(db.Float, nullable=False, default=0.0)
    platform_fee = db.Column(db.Float, nullable=False, default=0.0)
    estimated_savings = db.Column(db.Float, nullable=False, default=0.0)
    payment_method = db.Column(db.String(50), nullable=False, default="UPI")
    payment_status = db.Column(db.String(30), nullable=False, default="Paid")
    delivery_address = db.Column(db.String(300), nullable=False)
    delivery_phone = db.Column(db.String(30), nullable=False)
    buyer_notes = db.Column(db.String(300), nullable=False, default="")
    is_bulk_order = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    buyer = db.relationship("User", foreign_keys=[buyer_id], back_populates="buyer_orders")
    farmer = db.relationship("User", foreign_keys=[farmer_id], back_populates="farmer_orders")
    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", lazy=True)


class OrderItem(db.Model):
    __tablename__ = "order_items"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(150), nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    market_unit_price = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product")


class MarketBenchmark(db.Model):
    __tablename__ = "market_benchmarks"

    id = db.Column(db.Integer, primary_key=True)
    commodity_name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    mandi_avg_price = db.Column(db.Float, nullable=False)
    farm_gate_avg_price = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(30), nullable=False, default="kg")
    region = db.Column(db.String(100), nullable=False, default="All India")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    @property
    def middleman_margin_pct(self) -> int:
        if self.mandi_avg_price <= 0:
            return 0
        return max(0, round(((self.mandi_avg_price - self.farm_gate_avg_price) / self.mandi_avg_price) * 100))


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)  # 1 to 5
    comment = db.Column(db.String(400), nullable=False, default="")
    is_verified_purchase = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product", back_populates="reviews")
    buyer = db.relationship("User")
