from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from flask import (
    Blueprint,
    current_app,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)
from sqlalchemy.exc import SQLAlchemyError

from myapplication.extensions import db
from myapplication.models import User

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

# Authentication Blueprint
auth_bp = Blueprint("auth", __name__)


# --------------------------------
# CUSTOMER AND BROKER REGISTRATION
# --------------------------------

@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "customer").strip().lower()

        # Validate required fields
        if not all([
            full_name,
            email,
            password,
            confirm_password,
            role
        ]):
            flash("Please fill in all fields.", "danger")
            return redirect(url_for("auth.register"))

        # Allow only customers and brokers
        if role not in ["customer", "broker"]:
            flash("Invalid registration role.", "danger")
            return redirect(url_for("auth.register"))

        # Check password confirmation
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("auth.register"))

        # Check password length
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return redirect(url_for("auth.register"))

        # Check existing email
        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already registered.", "danger")
            return redirect(url_for("auth.register"))

        # Hash password
        hashed_password = generate_password_hash(password)

        new_user = User(
            full_name=full_name,
            email=email,
            phone=phone or None,
            address=request.form.get("address", "").strip() or None,
            pan_aadhar=request.form.get("pan_aadhar", "").strip() or None,
            rera_license=request.form.get("rera_license", "").strip() or None,
            password=hashed_password,
            role=role,
            broker_status="pending" if role == "broker" else None
        )

        try:
            db.session.add(new_user)
            db.session.commit()

            if role == "broker":
                flash(
                    "Broker registration successful. "
                    "Please wait for admin approval.",
                    "success"
                )
            else:
                flash(
                    "Registration successful. Please log in.",
                    "success"
                )

            return redirect(url_for("auth.login"))

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Could not register user")
            flash("Registration failed. Please try again.", "danger")

    return render_template("auth/register.html")


# --------------------------------
# LOGIN
# --------------------------------

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter email and password.", "danger")
            return redirect(url_for("auth.login"))

        user = User.query.filter_by(email=email).first()

        if user and user.is_active and check_password_hash(
            user.password, password
        ):

            # Check broker approval
            if user.role == "broker" and user.broker_status != "approved":
                if user.broker_status == "rejected":
                    flash("Your broker application was not approved. Contact support.", "danger")
                else:
                    flash("Your broker account is awaiting admin approval.", "warning")
                return redirect(url_for("auth.login"))

            # Create session
            session.clear()
            session["user_id"] = user.id
            session["user_name"] = user.full_name
            session["role"] = user.role
            session.permanent = request.form.get("remember") == "on"

            flash("Login successful.", "success")

            # Redirect based on user role
            if user.role == "admin":
                return redirect(url_for("admin.dashboard"))

            elif user.role == "broker":
                return redirect(url_for("customer.broker_dashboard"))

            elif user.role == "customer":
                return redirect(url_for("customer.dashboard"))

            session.clear()
            flash("Invalid user role.", "danger")
            return redirect(url_for("auth.login"))

        else:
            flash("Invalid email or password.", "danger")

    return render_template("auth/login.html")


# --------------------------------
# LOGOUT
# --------------------------------

@auth_bp.route("/logout", methods=["GET"])
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("auth.login"))


# -------------------------------
# GOOGLE SIGN-IN
# -------------------------------
GOOGLE_CLIENT_ID = "YOUR_GOOGLE_CLIENT_ID"

@auth_bp.route("/google-login", methods=["POST"])
def google_login():
    token = request.form.get("credential")
    if not token:
        flash("Google login failed: missing token.", "danger")
        return redirect(url_for("auth.login"))

    try:
        idinfo = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            GOOGLE_CLIENT_ID
        )

        google_id = idinfo["sub"]
        email = idinfo["email"].strip().lower()
        full_name = idinfo.get("name", email.split("@")[0])

        # Look up existing user by email (SQLAlchemy)
        user = User.query.filter_by(email=email).first()

        if not user:
            user = User(
                full_name=full_name,
                email=email,
                google_id=google_id
            )
            db.session.add(user)
            db.session.commit()

        # Create session
        session["user_id"] = user.id
        session["email"] = user.email

        return redirect(url_for("customer.dashboard"))

    except ValueError:
        flash("Invalid Google token. Please try again.", "danger")
        return redirect(url_for("auth.login"))

