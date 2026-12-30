
from sqlalchemy import (
    Column, Integer, String, ForeignKey,
    DateTime, UniqueConstraint
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from app.database.db import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    region = Column(String(50), nullable=False)

    orders = relationship("Order", back_populates="customer")
    account = relationship("Account", back_populates="customer",
                           uselist=False)


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True)
    account_id = Column(String(50), unique=True, nullable=False)
    customer_id = Column(
        String(50), ForeignKey("customers.customer_id"),
        unique=True, nullable=False
    )
    tier = Column(String(30), nullable=False)
    status = Column(String(30), default="active")

    customer = relationship("Customer", back_populates="account")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    order_id = Column(String(50), unique=True, nullable=False)
    customer_id = Column(
        String(50), ForeignKey("customers.customer_id"),
        nullable=False
    )
    total_amount_paise = Column(Integer, nullable=False)
    status = Column(String(30), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    customer = relationship("Customer", back_populates="orders")
    shipment = relationship("Shipment", back_populates="order",
                            uselist=False)
    refunds = relationship("Refund", back_populates="order")


class Shipment(Base):
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True)
    shipment_id = Column(String(50), unique=True, nullable=False)
    order_id = Column(
        String(50), ForeignKey("orders.order_id"),
        unique=True, nullable=False
    )
    tracking_number = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False)

    order = relationship("Order", back_populates="shipment")


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True)
    refund_id = Column(String(50), unique=True, nullable=False)
    order_id = Column(
        String(50), ForeignKey("orders.order_id"),
        nullable=False
    )
    amount_paise = Column(Integer, nullable=False)
    status = Column(String(30), nullable=False)
    idempotency_key = Column(String(100), unique=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    order = relationship("Order", back_populates="refunds")
