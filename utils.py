import os
import secrets
import uuid
from functools import wraps
from flask import session, redirect, url_for, flash, abort, request, current_app
from PIL import Image
from extensions import db
from models import User

PRODUCT_CATEGORIES = [
    "Vegetables",
    "Fruits",
    "Grains & Pulses",
    "Spices & Herbs",
    "Dairy & Honey",
    "Oilseeds & Others",
]

PRODUCT_UNITS = ["kg", "quintal", "ton", "litre", "dozen", "crate"]

QUALITY_GRADES = ["Grade A+", "Grade A", "Organic Certified", "Export Quality"]


def get_csrf_token() -> str:
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]


def validate_csrf() -> bool:
    token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    expected = session.get("_csrf_token")
    return bool(token and expected and secrets.compare_digest(token, expected))


def csrf_protect(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not validate_csrf():
                flash("Security verification failed. Please refresh and try again.", "danger")
                return redirect(request.referrer or url_for("main.index"))
        return view_func(*args, **kwargs)
    return wrapper


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    user = db.session.get(User, uid)
    if user and not user.is_active:
        session.clear()
        return None
    return user


def login_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view_func(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if user.role not in roles:
                abort(403)
            return view_func(*args, **kwargs)
        return wrapper
    return decorator


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def save_product_image(file_storage) -> str | None:
    """Validates, resizes/optimizes via Pillow, and saves uploaded product image."""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError("Unsupported image format. Please upload PNG, JPG, JPEG, or WEBP.")

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)

    filename = f"prod_{uuid.uuid4().hex[:12]}.jpg"
    save_path = os.path.join(upload_dir, filename)

    img = Image.open(file_storage.stream)
    img = img.convert("RGB")
    img.thumbnail((1000, 750), Image.Resampling.LANCZOS)
    img.save(save_path, format="JPEG", quality=86, optimize=True)

    return f"uploads/{filename}"


def generate_order_number(seq_hint: int = 0) -> str:
    rand_part = secrets.token_hex(2).upper()
    return f"KD-2026-{1000 + seq_hint}-{rand_part}"
