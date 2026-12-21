
from datetime import datetime
from myapplication.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    password = db.Column(db.String(255), nullable=True)
    google_id = db.Column(db.String(255), unique=True, nullable=True)
    address = db.Column(db.String(255))
    pan_aadhar = db.Column(db.String(50))
    rera_license = db.Column(db.String(100))

    role = db.Column(
        db.Enum("admin", "customer", "broker"),
        nullable=False,
        default="customer"
    )

    broker_status = db.Column(
        db.Enum("pending", "approved", "rejected"),
        nullable=True
    )

    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    properties = db.relationship(
        "Property",
        back_populates="broker",
        foreign_keys="Property.broker_id"
    )

    bookings = db.relationship(
        "Booking",
        back_populates="customer",
        foreign_keys="Booking.customer_id"
    )

    service_requests = db.relationship(
        "ServiceRequest",
        back_populates="customer"
    )


class Property(db.Model):
    __tablename__ = "properties"

    id = db.Column(db.Integer, primary_key=True)

    broker_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(2048))

    property_type = db.Column(db.String(50), nullable=False)

    listing_type = db.Column(
        db.Enum("sale", "rent"),
        nullable=False
    )

    price = db.Column(db.Numeric(15, 2), nullable=False)
    bedrooms = db.Column(db.Integer, default=0)
    bathrooms = db.Column(db.Integer, default=0)
    area_sqft = db.Column(db.Numeric(10, 2))

    address = db.Column(db.String(255), nullable=False)
    locality = db.Column(db.String(150))
    city = db.Column(db.String(100), nullable=False)
    state = db.Column(db.String(100), nullable=False)
    pincode = db.Column(db.String(15))

    status = db.Column(
        db.Enum("available", "sold", "rented", "inactive"),
        default="available",
        nullable=False
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    broker = db.relationship(
        "User",
        back_populates="properties",
        foreign_keys=[broker_id]
    )

    bookings = db.relationship(
        "Booking",
        back_populates="property"
    )
    wishlists = db.relationship(
        "Wishlist",
        back_populates="property",
        cascade="all, delete-orphan"
    )

    @property
    def property_id(self):
        return self.id

    @property
    def purpose(self):
        return "Buy" if self.listing_type == "sale" else "Rent"


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    property_id = db.Column(
        db.Integer,
        db.ForeignKey("properties.id"),
        nullable=False
    )

    booking_date = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    visit_date = db.Column(db.DateTime)

    status = db.Column(
        db.Enum("pending", "confirmed", "completed", "cancelled"),
        default="pending",
        nullable=False
    )

    message = db.Column(db.Text)

    customer = db.relationship(
        "User",
        back_populates="bookings",
        foreign_keys=[customer_id]
    )

    property = db.relationship(
        "Property",
        back_populates="bookings"
    )

    payment = db.relationship(
        "Payment",
        back_populates="booking",
        uselist=False,
        cascade="all, delete-orphan"
    )


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)

    booking_id = db.Column(
        db.Integer,
        db.ForeignKey("bookings.id"),
        nullable=False,
        unique=True
    )

    amount = db.Column(db.Numeric(15, 2), nullable=False)
    payment_method = db.Column(db.String(50))
    transaction_reference = db.Column(
        db.String(150),
        unique=True
    )

    status = db.Column(
        db.Enum("pending", "successful", "failed", "refunded"),
        default="pending",
        nullable=False
    )

    payment_date = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    booking = db.relationship(
        "Booking",
        back_populates="payment"
    )


class ServiceRequest(db.Model):
    __tablename__ = "service_requests"

    id = db.Column(db.Integer, primary_key=True)

    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100), nullable=False, default="Other")

    status = db.Column(
        db.Enum("open", "in_progress", "resolved", "closed"),
        default="open",
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    customer = db.relationship(
        "User",
        back_populates="service_requests"
    )

    @property
    def request_id(self):
        return self.id


class Wishlist(db.Model):
    __tablename__ = "wishlists"
    __table_args__ = (
        db.UniqueConstraint("customer_id", "property_id", name="uq_wishlist_customer_property"),
    )

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    property_id = db.Column(db.Integer, db.ForeignKey("properties.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    customer = db.relationship("User")
    property = db.relationship("Property", back_populates="wishlists")


class Enquiry(db.Model):
    __tablename__ = "enquiries"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20))
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
