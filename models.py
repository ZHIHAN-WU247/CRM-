from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc)


class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    customer_type = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    orders = db.relationship("Order", back_populates="customer", lazy=True)


class Order(db.Model):
    __tablename__ = "orders"

    id = db.Column(db.Integer, primary_key=True)
    tracking_number = db.Column(db.String(100), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False)
    courier_company = db.Column(db.String(100), nullable=False)
    sender_name = db.Column(db.String(100), nullable=False)
    sender_phone = db.Column(db.String(30), nullable=False)
    sender_address = db.Column(db.String(255), nullable=False)
    receiver_name = db.Column(db.String(100), nullable=False)
    receiver_phone = db.Column(db.String(30), nullable=False)
    receiver_address = db.Column(db.String(255), nullable=False)
    goods_description = db.Column(db.Text)
    weight = db.Column(db.Float)
    volume = db.Column(db.Float)
    service_fee = db.Column(db.Numeric(12, 2), default=0, nullable=False)
    cost_amount = db.Column(db.Numeric(12, 2), default=0, nullable=False)
    profit = db.Column(db.Numeric(12, 2), default=0, nullable=False)
    payment_status = db.Column(db.String(20), default="unpaid", nullable=False)
    order_status = db.Column(db.String(20), default="pending", nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    customer = db.relationship("Customer", back_populates="orders")
    transactions = db.relationship("Transaction", back_populates="order", lazy=True)


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    transaction_type = db.Column(db.String(20), nullable=False)
    payment_method = db.Column(db.String(50))
    status = db.Column(db.String(20), nullable=False)
    date = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    remark = db.Column(db.Text)

    order = db.relationship("Order", back_populates="transactions")
