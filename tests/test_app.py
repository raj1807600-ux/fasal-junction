import io
import os
import re
import tempfile
import unittest
from PIL import Image

from app import create_app
from config import Config
from extensions import db
from models import User, Product, Order


class TestConfig(Config):
    TESTING = True


class FasalJunctionE2ETest(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.upload_dir = tempfile.mkdtemp()

        class LocalTestConfig(TestConfig):
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{self.db_path}"
            UPLOAD_FOLDER = self.upload_dir

        self.app = create_app(LocalTestConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    @staticmethod
    def extract_csrf(html: str) -> str:
        match = re.search(r'(?:name="csrf_token"\s+value|data-csrf)="([^"]+)"', html)
        assert match, "CSRF token not found in response HTML"
        return match.group(1)

    def login(self, email: str, password: str):
        if "admin@" in email:
            path = "/auth/login/admin"
        elif "farm.in" in email:
            path = "/auth/login/farmer"
        else:
            path = "/auth/login/buyer"
        r = self.client.get(path)
        csrf = self.extract_csrf(r.get_data(as_text=True))
        return self.client.post(
            path,
            data={"csrf_token": csrf, "email": email, "password": password},
            follow_redirects=True,
        )

    def test_public_routes(self):
        for path in [
            "/",
            "/marketplace",
            "/marketplace?q=Tomato&category=Vegetables&organic=1",
            "/product/1",
            "/farms-map",
            "/price-transparency",
            "/api/farms",
            "/api/internet-prices",
            "/track-order",
            "/track-order?order_number=KD-2026-1003-D5E6",
            "/auth/login",
            "/auth/login/farmer",
            "/auth/login/buyer",
            "/auth/login/admin",
            "/auth/register",
            "/auth/register/farmer",
            "/auth/register/buyer",
        ]:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"Failed GET {path}")

    def test_separate_portal_role_guard(self):
        r = self.client.get("/auth/login/farmer")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        res = self.client.post(
            "/auth/login/farmer",
            data={"csrf_token": csrf, "email": "ananya@buyer.in", "password": "Buyer@123"},
            follow_redirects=True,
        )
        self.assertIn("Buyer Portal", res.get_data(as_text=True))

    def test_ai_buyer_chatbot(self):
        page = self.client.get("/")
        csrf = self.extract_csrf(page.get_data(as_text=True))

        # Crop price lookup
        r1 = self.client.post(
            "/api/ai-chat",
            json={"message": "Tomato ka price kya hai?"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r1.status_code, 200)
        self.assertIn("Tomatoes", r1.get_json()["reply"])

        # Order tracking lookup via AI
        r2 = self.client.post(
            "/api/ai-chat",
            json={"message": "Track order KD-2026-1003-D5E6"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r2.status_code, 200)
        self.assertIn("Dispatched", r2.get_json()["reply"])

        # Internet rate comparison via AI
        r3 = self.client.post(
            "/api/ai-chat",
            json={"message": "Compare internet prices"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r3.status_code, 200)
        self.assertIn("Internet", r3.get_json()["reply"])

    def test_full_farmer_buyer_admin_workflow(self):
        # 1. Farmer login, analytics, add product with image upload, accept order
        res = self.login("rajeshwar@farm.in", "Farmer@123")
        self.assertIn("Sahyadri Organic Orchards", res.get_data(as_text=True))
        self.assertEqual(self.client.get("/farmer/analytics-data").status_code, 200)

        img_buf = io.BytesIO()
        Image.new("RGB", (120, 120), color="green").save(img_buf, format="JPEG")
        img_buf.seek(0)

        r = self.client.get("/farmer/products/new")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        r = self.client.post(
            "/farmer/products/new",
            data={
                "csrf_token": csrf,
                "name": "Fresh Green Okra",
                "category": "Vegetables",
                "quantity": "120",
                "unit": "kg",
                "price": "32",
                "market_price": "50",
                "min_bulk_qty": "20",
                "bulk_price": "27",
                "location": "Nashik, Maharashtra",
                "quality_grade": "Grade A+",
                "is_organic": "on",
                "is_available": "on",
                "description": "Crisp morning okra",
                "image": (img_buf, "okra.jpg"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("Fresh Green Okra", r.get_data(as_text=True))

        with self.app.app_context():
            pending = Order.query.filter_by(status="Pending").first()
            pending_id = pending.id
            okra_id = Product.query.filter_by(name="Fresh Green Okra").first().id

        r = self.client.get("/farmer/orders")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        r = self.client.post(
            f"/farmer/orders/{pending_id}/status",
            data={"csrf_token": csrf, "status": "Accepted"},
            follow_redirects=True,
        )
        self.assertIn("Accepted", r.get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)
        self.client.post("/auth/logout", data={"csrf_token": csrf})

        # 2. Buyer login, cart bulk rate, checkout, invoice, cancel
        res = self.login("ananya@buyer.in", "Buyer@123")
        self.assertEqual(res.status_code, 200)

        r = self.client.get(f"/product/{okra_id}")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        r = self.client.post(
            f"/buyer/cart/add/{okra_id}",
            data={"csrf_token": csrf, "quantity": "25"},
            follow_redirects=True,
        )
        self.assertIn("Bulk Rate Applied!", r.get_data(as_text=True))

        r = self.client.get("/buyer/cart")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        r = self.client.post(
            "/buyer/checkout",
            data={
                "csrf_token": csrf,
                "delivery_address": "Pune Koregaon Park",
                "delivery_phone": "+91 98201 33445",
                "payment_method": "UPI",
                "buyer_notes": "Morning slot",
            },
            follow_redirects=True,
        )
        self.assertIn("Order(s) placed directly", r.get_data(as_text=True))

        with self.app.app_context():
            new_order = Order.query.order_by(Order.id.desc()).first()
            self.assertEqual(new_order.total_amount, 25 * 27.0)
            new_oid = new_order.id

        self.assertEqual(self.client.get(f"/buyer/orders/{new_oid}/invoice").status_code, 200)
        r = self.client.post(
            f"/buyer/orders/{new_oid}/cancel",
            data={"csrf_token": csrf},
            follow_redirects=True,
        )
        self.assertIn("Cancelled", r.get_data(as_text=True))
        self.client.post("/auth/logout", data={"csrf_token": csrf})

        # 3. Admin login, dashboard, analytics, farmer verification, benchmark creation
        res = self.login("admin@fasaljunction.in", "Admin@123")
        self.assertIn("Admin Control Center", res.get_data(as_text=True))
        self.assertEqual(self.client.get("/admin/analytics-data").status_code, 200)

        with self.app.app_context():
            unverified = User.query.filter_by(role="farmer", is_verified=False).first()
            uid = unverified.id

        r = self.client.get("/admin/users")
        csrf = self.extract_csrf(r.get_data(as_text=True))
        r = self.client.post(f"/admin/users/{uid}/verify", data={"csrf_token": csrf}, follow_redirects=True)
        self.assertEqual(r.status_code, 200)

        r = self.client.post(
            "/admin/benchmarks",
            data={
                "csrf_token": csrf,
                "commodity_name": "Green Okra",
                "category": "Vegetables",
                "unit": "kg",
                "farm_gate_avg_price": "30",
                "mandi_avg_price": "52",
                "region": "Maharashtra",
            },
            follow_redirects=True,
        )
        self.assertIn("Green Okra", r.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
