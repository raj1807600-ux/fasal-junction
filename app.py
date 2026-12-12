import os
from dotenv import load_dotenv
from flask import Flask, render_template
from config import Config
from extensions import db
from models import CartItem
from routes import register_blueprints
from seed import seed_database, seed_reviews_if_missing
from utils import current_user, get_csrf_token

load_dotenv()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)
    register_blueprints(app)

    @app.context_processor
    def inject_globals():
        user = current_user()
        cart_count = 0
        if user and user.role == "buyer":
            cart_count = CartItem.query.filter_by(buyer_id=user.id).count()
        return {
            "active_user": user,
            "cart_count": cart_count,
            "csrf_token": get_csrf_token,
            "platform_name": app.config["PLATFORM_NAME"],
            "sih_code": app.config["SIH_CODE"],
            "demo_mode": app.config["ENABLE_DEMO_MODE"],
        }

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()
        try:
            seed_database()
            seed_reviews_if_missing()
        except Exception:
            db.session.rollback()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(debug=debug, host=host, port=port)
