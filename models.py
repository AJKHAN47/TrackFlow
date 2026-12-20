
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"

    admin_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_id(self):
        return str(self.admin_id)


class Shipment(db.Model):
    __tablename__ = "shipments"

    shipment_id = db.Column(db.Integer, primary_key=True)
    tracking_id = db.Column(db.String(50), unique=True, nullable=False)

    sender_name = db.Column(db.String(150), nullable=False)
    sender_phone = db.Column(db.String(30))

    receiver_name = db.Column(db.String(150), nullable=False)
    receiver_phone = db.Column(db.String(30))

    origin_address = db.Column(db.String(255), nullable=False)
    destination_address = db.Column(db.String(255), nullable=False)

    current_status = db.Column(
        db.String(50), default="Pending", nullable=False
    )

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    history = db.relationship(
        "ShipmentHistory",
        backref="shipment",
        lazy=True,
        cascade="all, delete-orphan"
    )

    delivery_record = db.relationship(
        "DeliveryRecord",
        backref="shipment",
        uselist=False,
        cascade="all, delete-orphan"
    )


class ShipmentHistory(db.Model):
    __tablename__ = "shipment_history"

    history_id = db.Column(db.Integer, primary_key=True)

    shipment_id = db.Column(
        db.Integer,
        db.ForeignKey("shipments.shipment_id"),
        nullable=False
    )

    status = db.Column(db.String(50), nullable=False)
    current_location = db.Column(db.String(255))
    description = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class DeliveryRecord(db.Model):
    __tablename__ = "delivery_records"

    delivery_id = db.Column(db.Integer, primary_key=True)

    shipment_id = db.Column(
        db.Integer,
        db.ForeignKey("shipments.shipment_id"),
        unique=True,
        nullable=False
    )

    delivery_date = db.Column(db.DateTime)
    delivery_status = db.Column(db.String(50))
    proof_image_key = db.Column(db.String(255))
    remarks = db.Column(db.Text)
