from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from sqlalchemy import or_

from myapplication.extensions import db
from myapplication.models import Booking, Enquiry, Property
from myapplication.routes.guards import roles_required

properties_bp = Blueprint("properties", __name__)


@properties_bp.get("/properties")
def properties():
    query = Property.query.filter_by(status="available")
    city = request.args.get("city", "").strip()
    property_type = request.args.get("type", "").strip()
    purpose = request.args.get("purpose", "").strip().lower()

    if city:
        query = query.filter(
            or_(Property.city.ilike(f"%{city}%"), Property.locality.ilike(f"%{city}%"))
        )
    if property_type:
        query = query.filter(Property.property_type == property_type)
    if purpose in ("buy", "sale"):
        query = query.filter(Property.listing_type == "sale")
    elif purpose == "rent":
        query = query.filter(Property.listing_type == "rent")
    elif purpose:
        abort(400, description="Purpose must be Buy or Rent.")

    for field in ("min_price", "max_price"):
        raw_value = request.args.get(field, "").strip()
        if raw_value:
            try:
                amount = Decimal(raw_value)
                if not amount.is_finite() or amount < 0:
                    raise InvalidOperation
            except InvalidOperation:
                abort(400, description=f"{field.replace('_', ' ').title()} must be a non-negative number.")
            query = query.filter(
                Property.price >= amount if field == "min_price" else Property.price <= amount
            )

    properties = query.order_by(Property.created_at.desc()).all()
    return render_template(
        "properties/properties.html",
        properties=properties,
        filters={
            "city": city,
            "type": property_type,
            "purpose": purpose.title() if purpose else "",
            "min_price": request.args.get("min_price", ""),
            "max_price": request.args.get("max_price", ""),
        },
    )


@properties_bp.get("/properties/<int:property_id>")
def property_detail(property_id):
    property_item = Property.query.filter_by(id=property_id, status="available").first_or_404()
    return render_template(
        "properties/property_details.html",
        property=property_item,
        today=datetime.now().date().isoformat(),
    )


@properties_bp.route("/properties/new", methods=["GET", "POST"])
@roles_required("admin", "broker")
def add_property():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        property_type = request.form.get("property_type", "").strip()
        purpose = request.form.get("purpose", "").strip().lower()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        address = request.form.get("address", "").strip()
        if not all((title, property_type, purpose, city, state, address)):
            flash("Complete all required property fields.", "danger")
            return render_template("properties/property_form.html"), 400
        if purpose not in ("buy", "rent"):
            abort(400, description="Purpose must be Buy or Rent.")
        try:
            price = Decimal(request.form.get("price", ""))
            bedrooms = int(request.form.get("bedrooms", "0"))
            bathrooms = int(request.form.get("bathrooms", "0"))
            area_raw = request.form.get("area_sqft", "").strip()
            area_sqft = Decimal(area_raw) if area_raw else None
            if (
                not price.is_finite()
                or price <= 0
                or bedrooms < 0
                or bathrooms < 0
                or (area_sqft is not None and (not area_sqft.is_finite() or area_sqft < 0))
            ):
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            abort(400, description="Price must be positive and property measurements cannot be negative.")

        property_item = Property(
            broker_id=session["user_id"] if session.get("role") == "broker" else None,
            title=title,
            description=request.form.get("description", "").strip(),
            property_type=property_type,
            listing_type="sale" if purpose == "buy" else "rent",
            price=price,
            bedrooms=bedrooms,
            bathrooms=bathrooms,
            area_sqft=area_sqft,
            address=address,
            locality=request.form.get("locality", "").strip() or None,
            city=city,
            state=state,
            pincode=request.form.get("pincode", "").strip() or None,
            image_url=request.form.get("image_url", "").strip() or None,
        )
        db.session.add(property_item)
        db.session.commit()
        flash("Property listing created.", "success")
        return redirect(url_for("properties.property_detail", property_id=property_item.id))
    return render_template("properties/property_form.html")


@properties_bp.post("/properties/<int:property_id>/visit")
@roles_required("customer")
def book_visit(property_id):
    property_item = Property.query.filter_by(id=property_id, status="available").first_or_404()
    visit_date = request.form.get("visit_date", "").strip()
    visit_time = request.form.get("visit_time", "").strip()
    try:
        preferred_visit = datetime.strptime(f"{visit_date} {visit_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        abort(400, description="Enter a valid visit date and time.")
    if preferred_visit <= datetime.now():
        abort(400, description="Visit date and time must be in the future.")

    db.session.add(
        Booking(
            customer_id=session["user_id"],
            property_id=property_item.id,
            visit_date=preferred_visit,
            message=request.form.get("message", "").strip(),
        )
    )
    db.session.commit()
    flash("Your visit request has been sent.", "success")
    return redirect(url_for("properties.property_detail", property_id=property_item.id))


@properties_bp.post("/enquiries")
def enquiry():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    message = request.form.get("message", "").strip()
    if not name or not email or not message:
        flash("Name, email, and message are required for an enquiry.", "danger")
        return redirect(url_for("index"))
    db.session.add(
        Enquiry(
            name=name,
            email=email,
            phone=request.form.get("phone", "").strip() or None,
            message=message,
        )
    )
    db.session.commit()
    flash("Thank you. Your enquiry has been sent.", "success")
    return redirect(url_for("index"))
