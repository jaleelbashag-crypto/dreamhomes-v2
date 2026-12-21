
from flask import Flask, render_template
from config import Config


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    from myapplication.extensions import db
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY in your .env file before starting DreamHomes.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError(
            "Set DB_USER, DB_PASSWORD, DB_HOST, and DB_NAME in your .env file "
            "to configure MySQL."
        )
    db.init_app(app)

    @app.route("/")
    def index():
        from myapplication.models import Property

        properties = (
            Property.query.filter_by(status="available")
            .order_by(Property.created_at.desc())
            .limit(6)
            .all()
        )
        return render_template("index.html", properties=properties)

    from myapplication.routes.auth import auth_bp
    app.register_blueprint(auth_bp, url_prefix="/auth")
    from myapplication.routes.properties import properties_bp
    app.register_blueprint(properties_bp)
    from myapplication.routes.customer import customer_bp
    app.register_blueprint(customer_bp, url_prefix="/customer")
    from myapplication.routes.admin import admin_bp
    app.register_blueprint(admin_bp, url_prefix="/admin")

    with app.app_context():
        db.create_all()

    return app
