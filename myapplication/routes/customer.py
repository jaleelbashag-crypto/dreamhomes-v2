from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from myapplication.extensions import db
from myapplication.models import Booking, Property, ServiceRequest, User, Wishlist
from myapplication.routes.guards import roles_required

customer_bp = Blueprint("customer", __name__)


@customer_bp.route("/dashboard", methods=["GET", "POST"])
@roles_required("customer")
def dashboard():
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Other").strip()
        if not subject or not description:
            flash("A subject and description are required.", "danger")
            return redirect(url_for("customer.dashboard"))
        db.session.add(
            ServiceRequest(
                customer_id=session["user_id"],
                category=category or "Other",
                subject=subject,
                description=description,
            )
        )
        db.session.commit()
        flash("Your service request has been submitted.", "success")
        return redirect(url_for("customer.dashboard"))

    bookings = (
        Booking.query.filter_by(customer_id=session["user_id"])
        .order_by(Booking.booking_date.desc())
        .all()
    )
    service_requests = (
        ServiceRequest.query.filter_by(customer_id=session["user_id"])
        .order_by(ServiceRequest.created_at.desc())
        .all()
    )
    return render_template(
        "customer/customer_dashboard.html",
        bookings=bookings,
        service_requests=service_requests,
        total_paid=0,
        total_pending=0,
    )


@customer_bp.get("/broker/dashboard")
@roles_required("broker")
def broker_dashboard():
    properties = (
        Property.query.filter_by(broker_id=session["user_id"])
        .order_by(Property.created_at.desc())
        .all()
    )
    bookings = (
        Booking.query.join(Property)
        .filter(Property.broker_id == session["user_id"])
        .order_by(Booking.booking_date.desc())
        .all()
    )
    return render_template(
        "customer/broker_dashboard.html",
        properties=properties,
        bookings=bookings,
    )


@customer_bp.route("/profile", methods=["GET", "POST"])
@roles_required("customer", "broker")
def profile():
    user = db.session.get(User, session["user_id"])
    if user is None:
        abort(404)
    if request.method == "POST":
        action = request.form.get("action", "")
        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()
            if not full_name:
                flash("Full name is required.", "danger")
                return redirect(url_for("customer.profile"))
            user.full_name = full_name
            user.phone = phone or None
            user.address = request.form.get("address", "").strip() or None
            user.pan_aadhar = request.form.get("pan_aadhar", "").strip() or None
            session["user_name"] = full_name
            db.session.commit()
            flash("Your profile has been updated.", "success")
        elif action == "change_password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            if not check_password_hash(user.password, current_password):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("customer.profile"))
            if len(new_password) < 8:
                flash("The new password must be at least 8 characters.", "danger")
                return redirect(url_for("customer.profile"))
            user.password = generate_password_hash(new_password)
            db.session.commit()
            flash("Your password has been changed.", "success")
        else:
            abort(400, description="Unknown profile action.")
        return redirect(url_for("customer.profile"))
    return render_template("customer/profile.html", user=user)


@customer_bp.get("/wishlist")
@roles_required("customer")
def wishlist():
    entries = Wishlist.query.filter_by(customer_id=session["user_id"]).all()
    properties = [
        entry.property for entry in entries
        if entry.property is not None and entry.property.status == "available"
    ]
    return render_template("customer/whishlist.html", properties=properties)


@customer_bp.post("/wishlist/<int:property_id>")
@roles_required("customer")
def add_wishlist(property_id):
    property_item = Property.query.filter_by(id=property_id, status="available").first_or_404()
    existing = Wishlist.query.filter_by(
        customer_id=session["user_id"], property_id=property_item.id
    ).first()
    if existing is None:
        db.session.add(Wishlist(customer_id=session["user_id"], property_id=property_item.id))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if Wishlist.query.filter_by(
                customer_id=session["user_id"], property_id=property_item.id
            ).first() is None:
                raise
    flash("Property saved to your wishlist.", "success")
    return redirect(url_for("properties.property_detail", property_id=property_item.id))


@customer_bp.post("/wishlist/<int:property_id>/remove")
@roles_required("customer")
def remove_wishlist(property_id):
    entry = Wishlist.query.filter_by(
        customer_id=session["user_id"], property_id=property_id
    ).first_or_404()
    db.session.delete(entry)
    db.session.commit()
    flash("Property removed from your wishlist.", "success")
    return redirect(url_for("customer.wishlist"))


@customer_bp.get("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
