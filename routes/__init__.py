from routes.main import main_bp
from routes.auth import auth_bp
from routes.farmer import farmer_bp
from routes.buyer import buyer_bp
from routes.admin import admin_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(farmer_bp)
    app.register_blueprint(buyer_bp)
    app.register_blueprint(admin_bp)
