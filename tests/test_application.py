import unittest
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

from myapplication import create_app
from myapplication.extensions import db
from myapplication.models import Booking, Enquiry, Property, ServiceRequest, User, Wishlist


class DreamHomesApplicationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            self.admin = User(
                full_name="Admin",
                email="admin@example.test",
                password=generate_password_hash("admin-password"),
                role="admin",
                is_active=True,
            )
            self.customer = User(
                full_name="Customer",
                email="customer@example.test",
                password=generate_password_hash("customer-password"),
                role="customer",
                is_active=True,
            )
            db.session.add_all((self.admin, self.customer))
            db.session.flush()
            self.admin_id = self.admin.id
            self.customer_id = self.customer.id
            self.property = Property(
                title="Sunny flat",
                property_type="Apartment",
                listing_type="sale",
                price=100000,
                address="1 Main Street",
                city="Hyderabad",
                state="Telangana",
                status="available",
            )
            db.session.add(self.property)
            db.session.commit()
            self.property_id = self.property.id

    def test_public_pages_render(self):
        for path in (
            "/",
            "/auth/login",
            "/auth/register",
            "/properties",
            "/properties?city=Hyderabad&purpose=Buy",
            f"/properties/{self.property_id}",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_customer_can_save_property_and_request_visit(self):
        self.client.post(
            "/auth/login",
            data={"email": "customer@example.test", "password": "customer-password"},
        )
        self.assertEqual(self.client.get("/customer/dashboard").status_code, 200)
        self.client.post(f"/customer/wishlist/{self.property_id}")
        self.client.post(f"/customer/wishlist/{self.property_id}")
        self.client.post(
            f"/properties/{self.property_id}/visit",
            data={
                "visit_date": (date.today() + timedelta(days=1)).isoformat(),
                "visit_time": "12:30",
                "message": "Please call before arrival.",
            },
        )
        self.client.post(
            "/customer/dashboard",
            data={"category": "Site Visit", "subject": "Question", "description": "Need help."},
        )
        self.client.post(
            "/enquiries",
            data={"name": "Visitor", "email": "visitor@example.test", "message": "Interested."},
        )
        with self.app.app_context():
            self.assertEqual(Wishlist.query.count(), 1)
            self.assertEqual(Booking.query.count(), 1)
            self.assertEqual(ServiceRequest.query.count(), 1)
            self.assertEqual(Enquiry.query.count(), 1)
        self.assertEqual(self.client.get("/customer/wishlist").status_code, 200)

    def test_admin_dashboard_is_role_protected_and_updates_booking(self):
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 302)
        with self.app.app_context():
            booking = Booking(
                customer_id=self.customer_id,
                property_id=self.property_id,
                status="pending",
            )
            db.session.add(booking)
            db.session.commit()
            booking_id = booking.id
        self.client.post(
            "/auth/login",
            data={"email": "admin@example.test", "password": "admin-password"},
        )
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 200)
        add_property = self.client.post(
            "/properties/new",
            data={
                "title": "New home",
                "property_type": "House",
                "purpose": "Buy",
                "price": "250000",
                "city": "Hyderabad",
                "state": "Telangana",
                "address": "2 Main Street",
            },
        )
        self.assertEqual(add_property.status_code, 302)
        response = self.client.post(
            f"/admin/bookings/{booking_id}/status",
            data={"status": "confirmed"},
        )
        self.assertEqual(response.status_code, 302)
        delete_response = self.client.post(
            f"/admin/properties/{self.property_id}/delete"
        )
        self.assertEqual(delete_response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(db.session.get(Booking, booking_id).status, "confirmed")
            self.assertEqual(
                db.session.get(Property, self.property_id).status, "inactive"
            )

    def test_admin_user_management_urls_and_actions(self):
        self.client.post(
            "/auth/login",
            data={"email": "admin@example.test", "password": "admin-password"},
        )
        for path in (
            "/admin",
            "/admin/",
            "/admin/dashboard",
            "/admin/users",
            "/admin/users?status=active&role=customer",
            "/admin/users?status=inactive",
            "/admin/users/new",
        ):
            with self.subTest(path=path):
                response = self.client.get(path, follow_redirects=True)
                self.assertEqual(response.status_code, 200)

        created = self.client.post(
            "/admin/users/new",
            data={
                "full_name": "Managed Broker",
                "email": "managed-broker@example.test",
                "phone": "5550101",
                "password": "broker-password",
                "role": "broker",
            },
        )
        self.assertEqual(created.status_code, 302)
        with self.app.app_context():
            broker = User.query.filter_by(email="managed-broker@example.test").one()
            broker_id = broker.id

        for path in (f"/admin/users/{broker_id}", f"/admin/users/{broker_id}/edit"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

        updated = self.client.post(
            f"/admin/users/{broker_id}/edit",
            data={
                "full_name": "Managed Broker Updated",
                "email": "managed-broker@example.test",
                "phone": "5550102",
                "is_active": "true",
            },
        )
        self.assertEqual(updated.status_code, 302)
        approved = self.client.post(
            f"/admin/users/{broker_id}/broker-status",
            data={"broker_status": "approved"},
        )
        self.assertEqual(approved.status_code, 302)
        with self.app.app_context():
            broker = db.session.get(User, broker_id)
            self.assertEqual(broker.full_name, "Managed Broker Updated")
            self.assertEqual(broker.broker_status, "approved")

    def test_broker_must_be_approved_before_dashboard_access(self):
        registration = self.client.post(
            "/auth/register",
            data={
                "full_name": "New Broker",
                "email": "broker@example.test",
                "phone": "5550100",
                "role": "broker",
                "password": "broker-password",
                "confirm_password": "broker-password",
            },
            follow_redirects=True,
        )
        self.assertEqual(registration.status_code, 200)
        pending_login = self.client.post(
            "/auth/login",
            data={"email": "broker@example.test", "password": "broker-password"},
        )
        self.assertEqual(pending_login.status_code, 302)
        self.assertIn("/auth/login", pending_login.location)

        with self.app.app_context():
            broker = User.query.filter_by(email="broker@example.test").one()
            broker_id = broker.id
        admin_client = self.app.test_client()
        admin_client.post(
            "/auth/login",
            data={"email": "admin@example.test", "password": "admin-password"},
        )
        admin_client.post(
            f"/admin/users/{broker_id}/broker-status",
            data={"broker_status": "approved"},
        )
        broker_login = self.client.post(
            "/auth/login",
            data={"email": "broker@example.test", "password": "broker-password"},
        )
        self.assertIn("/customer/broker/dashboard", broker_login.location)
        self.assertEqual(self.client.get("/customer/broker/dashboard").status_code, 200)


if __name__ == "__main__":
    unittest.main()
