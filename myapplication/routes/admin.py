from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from myapplication.extensions import db
from myapplication.models import Booking, Enquiry, Property, User
from myapplication.routes.guards import roles_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/")
@admin_bp.get("/dashboard")
@roles_required("admin")
def dashboard():
    properties = Property.query.order_by(Property.created_at.desc()).all()
    bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(25).all()
    return render_template(
        "admin/admin_dashboard.html",
        properties=properties,
        bookings=bookings,
        stats={
            "users": User.query.count(),
            "properties": Property.query.count(),
            "bookings": Booking.query.count(),
            "enquiries": Enquiry.query.count(),
        },
    )


@admin_bp.get("/users")
@roles_required("admin")
def user_management():
    search_query = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "all")
    role_filter = request.args.get("role", "all")
    query = User.query
    if search_query:
        pattern = f"%{search_query}%"
        query = query.filter(
            or_(User.full_name.ilike(pattern), User.email.ilike(pattern))
        )
    if status_filter == "active":
        query = query.filter_by(is_active=True)
    elif status_filter == "inactive":
        query = query.filter_by(is_active=False)
    elif status_filter != "all":
        abort(400, description="Status must be active or inactive.")
    if role_filter != "all":
        if role_filter not in ("admin", "customer", "broker"):
            abort(400, description="Unknown user role.")
        query = query.filter_by(role=role_filter)
    return render_template(
        "admin/users.html",
        users=query.order_by(User.created_at.desc()).all(),
        search_query=search_query,
        status_filter=status_filter,
        role_filter=role_filter,
        roles={"admin": "Administrator", "customer": "Customer", "broker": "Broker"},
    )


@admin_bp.route("/users/new", methods=["GET", "POST"])
@roles_required("admin")
def add_user():
    form_user = request.form if request.method == "POST" else {}
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "customer").strip().lower()
        if not full_name or not email or len(password) < 8:
            flash("Name and email are required; password must be at least 8 characters.", "danger")
        elif role not in ("customer", "broker"):
            abort(400, description="Only customer or broker accounts can be created here.")
        else:
            user = User(
                full_name=full_name,
                email=email,
                phone=phone or None,
                password=generate_password_hash(password),
                role=role,
                broker_status="pending" if role == "broker" else None,
            )
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("That email address is already registered.", "danger")
            else:
                flash("User account created.", "success")
                return redirect(url_for("admin.user_management"))
    return render_template("admin/add_user.html", user=form_user)


@admin_bp.get("/users/<int:user_id>")
@roles_required("admin")
def user_details(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    return render_template("admin/user_details.html", user=user)


@admin_bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@roles_required("admin")
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        if not full_name or not email:
            flash("Name and email are required.", "danger")
        else:
            user.full_name = full_name
            user.email = email
            user.phone = phone or None
            desired_active = request.form.get("is_active") == "true"
            if user.role == "admin" and not desired_active:
                abort(400, description="Administrator accounts cannot be disabled here.")
            user.is_active = desired_active
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("That email address is already in use.", "danger")
            else:
                flash("User account updated.", "success")
                return redirect(url_for("admin.user_details", user_id=user.id))
    return render_template("admin/edit_user.html", user=user)


@admin_bp.post("/users/<int:user_id>/toggle")
@roles_required("admin")
def toggle_user_status(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.role == "admin":
        abort(400, description="Administrator accounts cannot be disabled here.")
    user.is_active = not user.is_active
    db.session.commit()
    flash("User account status updated.", "success")
    return redirect(request.referrer or url_for("admin.user_management"))


@admin_bp.post("/users/<int:user_id>/broker-status")
@roles_required("admin")
def update_broker_status(user_id):
    user = db.session.get(User, user_id)
    if user is None or user.role != "broker":
        abort(404)
    status = request.form.get("broker_status", "")
    if status not in ("approved", "rejected", "pending"):
        abort(400, description="Unknown broker status.")
    user.broker_status = status
    db.session.commit()
    flash("Broker approval status updated.", "success")
    return redirect(url_for("admin.user_management"))


@admin_bp.post("/properties/<int:property_id>/delete")
@roles_required("admin")
def delete_property(property_id):
    property_item = db.session.get(Property, property_id)
    if property_item is None:
        abort(404)
    has_bookings = Booking.query.filter_by(property_id=property_id).first() is not None
    if has_bookings:
        property_item.status = "inactive"
    else:
        db.session.delete(property_item)
    db.session.commit()
    flash(
        "Property listing removed from public listings."
        if has_bookings
        else "Property listing deleted.",
        "success",
    )
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/bookings/<int:booking_id>/status")
@roles_required("admin")
def update_booking(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)
    status = request.form.get("status", "").strip().lower()
    if status not in ("pending", "confirmed", "completed", "cancelled"):
        abort(400, description="Unknown booking status.")
    booking.status = status
    db.session.commit()
    flash("Visit request status updated.", "success")
    return redirect(url_for("admin.dashboard"))
