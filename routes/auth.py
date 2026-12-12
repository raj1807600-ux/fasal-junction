from urllib.parse import urlparse
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app, abort
from extensions import db
from models import User
from utils import current_user, login_required, csrf_protect

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

DEMO_PRESET_EMAILS = {
    "farmer_rajeshwar": ("farmer", "rajeshwar@farm.in"),
    "farmer_harpreet": ("farmer", "harpreet@farm.in"),
    "buyer_ananya": ("buyer", "ananya@buyer.in"),
    "buyer_vikram": ("buyer", "vikram@bulkbuyer.in"),
}

PORTAL_META = {
    "farmer": {
        "role": "farmer",
        "title": "Farmer Portal Login",
        "subtitle": "Manage your farm listings, track direct payouts, and fulfill orders.",
        "icon": "fa-tractor",
        "accent": "success",
        "register_endpoint": "auth.register_farmer",
        "register_label": "Register as New Farmer / FPO",
        "demos": [
            {
                "preset": "farmer_rajeshwar",
                "badge": "DEMO FARMER",
                "name": "Rajeshwar Patil — Sahyadri Orchards",
                "desc": "Nashik, MH • Manage produce & incoming orders",
            },
            {
                "preset": "farmer_harpreet",
                "badge": "DEMO GRAIN FPO",
                "name": "Harpreet Singh Gill — Satluj Farms",
                "desc": "Ludhiana, PB • Basmati & Wheat listings",
            },
        ],
    },
    "buyer": {
        "role": "buyer",
        "title": "Consumer & Bulk Buyer Login",
        "subtitle": "Shop fresh produce directly from farmers with zero middleman markup.",
        "icon": "fa-basket-shopping",
        "accent": "primary",
        "register_endpoint": "auth.register_buyer",
        "register_label": "Create Consumer / Bulk Buyer Account",
        "demos": [
            {
                "preset": "buyer_ananya",
                "badge": "DEMO CONSUMER",
                "name": "Ananya Deshmukh — Household Buyer",
                "desc": "Pune, MH • Browse, cart, checkout & track orders",
            },
            {
                "preset": "buyer_vikram",
                "badge": "DEMO BULK HORECA",
                "name": "Vikram Mehta — FreshKart HoReCa",
                "desc": "New Delhi • Automatic bulk tier discounts",
            },
        ],
    },
    "admin": {
        "role": "admin",
        "title": "Admin Control Login",
        "subtitle": "Verify farms, monitor platform GMV, and manage mandi price benchmarks.",
        "icon": "fa-shield-halved",
        "accent": "dark",
        "register_endpoint": None,
        "register_label": None,
        "demos": [],
    },
}


def _safe_next_url(next_url: str | None) -> str | None:
    if not next_url:
        return None
    parsed = urlparse(next_url)
    if not parsed.netloc and not parsed.scheme and next_url.startswith("/"):
        return next_url
    return None


def _redirect_by_role(role: str):
    if role == "farmer":
        return redirect(url_for("farmer.dashboard"))
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("main.marketplace"))


def _process_login(expected_role: str | None = None):
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        flash("Invalid email or password. Please check your credentials.", "danger")
        return None, email

    if expected_role and user.role != expected_role:
        flash(
            f"This account is registered under the {user.role.title()} section. Please sign in via the {user.role.title()} Portal.",
            "warning",
        )
        return None, email

    if not user.is_active:
        flash("This account has been suspended by administration.", "danger")
        return None, email

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["user_role"] = user.role
    session["user_name"] = user.full_name

    flash(f"Welcome back, {user.full_name}!", "success")
    next_target = _safe_next_url(request.args.get("next") or request.form.get("next"))
    return (redirect(next_target) if next_target else _redirect_by_role(user.role)), email


@auth_bp.route("/login", methods=["GET", "POST"])
@csrf_protect
def login():
    if current_user():
        return _redirect_by_role(current_user().role)

    if request.method == "POST":
        resp, email = _process_login(expected_role=None)
        if resp:
            return resp
        return render_template("auth/login.html", email=email)

    return render_template("auth/login.html")


@auth_bp.route("/login/farmer", methods=["GET", "POST"])
@csrf_protect
def login_farmer():
    if current_user():
        return _redirect_by_role(current_user().role)

    email = ""
    if request.method == "POST":
        resp, email = _process_login(expected_role="farmer")
        if resp:
            return resp

    return render_template("auth/login_role.html", portal=PORTAL_META["farmer"], email=email)


@auth_bp.route("/login/buyer", methods=["GET", "POST"])
@csrf_protect
def login_buyer():
    if current_user():
        return _redirect_by_role(current_user().role)

    email = ""
    if request.method == "POST":
        resp, email = _process_login(expected_role="buyer")
        if resp:
            return resp

    return render_template("auth/login_role.html", portal=PORTAL_META["buyer"], email=email)


@auth_bp.route("/login/admin", methods=["GET", "POST"])
@csrf_protect
def login_admin():
    if current_user():
        return _redirect_by_role(current_user().role)

    email = ""
    if request.method == "POST":
        resp, email = _process_login(expected_role="admin")
        if resp:
            return resp

    return render_template("auth/login_role.html", portal=PORTAL_META["admin"], email=email)


@auth_bp.route("/demo-login/<preset>", methods=["POST"])
@csrf_protect
def demo_login(preset):
    if not current_app.config.get("ENABLE_DEMO_MODE"):
        abort(403)
    entry = DEMO_PRESET_EMAILS.get(preset)
    if not entry:
        abort(404)
    role, email = entry
    user = User.query.filter_by(email=email, role=role).first()
    if not user or not user.is_active:
        flash("Demo account is currently unavailable.", "warning")
        return redirect(url_for("auth.login"))

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["user_role"] = user.role
    session["user_name"] = user.full_name
    session["is_demo_session"] = True
    flash(f"Signed into DEMO DATA account: {user.full_name} ({role.title()}).", "info")
    return _redirect_by_role(role)


def _create_account(role: str, template_name: str):
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")
    phone = request.form.get("phone", "").strip()
    location = request.form.get("location", "").strip()
    state = request.form.get("state", "").strip()

    if not full_name or not email or not password or not phone:
        flash("Please complete all required fields.", "danger")
        return render_template(template_name)

    if len(password) < 6:
        flash("Password must be at least 6 characters long.", "danger")
        return render_template(template_name)

    if password != confirm_password:
        flash("Passwords do not match.", "danger")
        return render_template(template_name)

    if User.query.filter_by(email=email).first():
        flash("An account with this email already exists. Please login.", "warning")
        login_ep = "auth.login_farmer" if role == "farmer" else "auth.login_buyer"
        return redirect(url_for(login_ep))

    user = User(
        full_name=full_name,
        email=email,
        role=role,
        phone=phone,
        location=location,
        state=state,
        is_active=True,
    )
    user.set_password(password)

    if role == "farmer":
        user.farm_name = request.form.get("farm_name", "").strip() or f"{full_name}'s Farm"
        farm_size = request.form.get("farm_size_acres", "").strip()
        try:
            user.farm_size_acres = float(farm_size) if farm_size else None
        except ValueError:
            user.farm_size_acres = None

        lat_raw = request.form.get("latitude", "").strip()
        lng_raw = request.form.get("longitude", "").strip()
        try:
            user.latitude = float(lat_raw) if lat_raw else 20.5937
            user.longitude = float(lng_raw) if lng_raw else 78.9629
        except ValueError:
            user.latitude, user.longitude = 20.5937, 78.9629
        user.is_verified = False
    else:
        buyer_type = request.form.get("buyer_type", "consumer")
        user.buyer_type = buyer_type if buyer_type in ("consumer", "bulk") else "consumer"
        user.address = request.form.get("address", "").strip() or location
        user.is_verified = True

    db.session.add(user)
    db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["user_role"] = user.role
    session["user_name"] = user.full_name

    if role == "farmer":
        flash(
            "Farmer account created! You can start listing produce immediately while Admin verifies your farm badge.",
            "success",
        )
    else:
        flash("Welcome to Fasal Junction! Start exploring fresh produce directly from farmers.", "success")
    return _redirect_by_role(role)


@auth_bp.route("/register", methods=["GET", "POST"])
@csrf_protect
def register():
    if current_user():
        return _redirect_by_role(current_user().role)

    if request.method == "POST":
        role = request.form.get("role", "buyer")
        if role not in ("buyer", "farmer"):
            role = "buyer"
        tpl = "auth/register_farmer.html" if role == "farmer" else "auth/register_buyer.html"
        return _create_account(role, tpl)

    role_arg = request.args.get("role", "").strip()
    if role_arg == "farmer":
        return redirect(url_for("auth.register_farmer"))
    if role_arg == "buyer":
        return redirect(url_for("auth.register_buyer"))

    return render_template("auth/register_select.html")


@auth_bp.route("/register/farmer", methods=["GET", "POST"])
@csrf_protect
def register_farmer():
    if current_user():
        return _redirect_by_role(current_user().role)

    if request.method == "POST":
        return _create_account("farmer", "auth/register_farmer.html")

    return render_template("auth/register_farmer.html")


@auth_bp.route("/register/buyer", methods=["GET", "POST"])
@csrf_protect
def register_buyer():
    if current_user():
        return _redirect_by_role(current_user().role)

    if request.method == "POST":
        return _create_account("buyer", "auth/register_buyer.html")

    return render_template("auth/register_buyer.html")


@auth_bp.route("/logout", methods=["POST"])
@csrf_protect
def logout():
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
@csrf_protect
def profile():
    user = current_user()
    if request.method == "POST":
        user.full_name = request.form.get("full_name", user.full_name).strip() or user.full_name
        user.phone = request.form.get("phone", user.phone).strip()
        user.location = request.form.get("location", user.location).strip()
        user.state = request.form.get("state", user.state).strip()

        if user.role == "farmer":
            user.farm_name = request.form.get("farm_name", user.farm_name).strip()
            try:
                acres = request.form.get("farm_size_acres", "").strip()
                user.farm_size_acres = float(acres) if acres else user.farm_size_acres
                lat = request.form.get("latitude", "").strip()
                lng = request.form.get("longitude", "").strip()
                if lat and lng:
                    user.latitude = float(lat)
                    user.longitude = float(lng)
            except ValueError:
                pass
        elif user.role == "buyer":
            b_type = request.form.get("buyer_type", user.buyer_type)
            if b_type in ("consumer", "bulk"):
                user.buyer_type = b_type
            user.address = request.form.get("address", user.address).strip()

        db.session.commit()
        session["user_name"] = user.full_name
        flash("Profile updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html", user=user)
