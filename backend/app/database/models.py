from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import relationship

from app.database.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    region = Column(String(30), nullable=False)  # IN | EU | US | APAC
    phone_masked = Column(String(40), nullable=True)
    fraud_flag = Column(Boolean, default=False, nullable=False)
    customer_notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    orders = relationship("Order", back_populates="customer")
    account = relationship("Account", back_populates="customer", uselist=False)


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True)
    account_id = Column(String(50), unique=True, nullable=False, index=True)
    customer_id = Column(
        String(50), ForeignKey("customers.customer_id"), unique=True, nullable=False
    )
    tier = Column(String(30), nullable=False)  # Standard | Plus | Enterprise
    status = Column(String(30), default="active", nullable=False)  # active | flagged | suspended
    created_at = Column(DateTime, default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="account")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    order_id = Column(String(50), unique=True, nullable=False, index=True)
    customer_id = Column(
        String(50), ForeignKey("customers.customer_id"), nullable=False, index=True
    )
    item_name = Column(String(200), nullable=False, default="Standard Merchandise")
    item_category = Column(String(50), nullable=False, default="Home")  # Electronics | Apparel | Home | Digital | Perishable | Accessories
    item_count = Column(Integer, nullable=False, default=1)
    total_amount_paise = Column(Integer, nullable=False)
    shipping_fee_paise = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, index=True)  # pending | processing | shipped | delivered | cancelled
    is_defective = Column(Boolean, default=False, nullable=False)
    is_opened = Column(Boolean, default=False, nullable=False)
    payment_method = Column(String(30), nullable=False, default="card")  # card | upi | cod | netbanking
    payment_status = Column(String(30), nullable=False, default="paid")  # paid | cod_pending | refunded
    payment_ref_masked = Column(String(60), nullable=True)
    delivered_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="orders")
    shipment = relationship("Shipment", back_populates="order", uselist=False)
    refunds = relationship("Refund", back_populates="order")


class Shipment(Base):
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True)
    shipment_id = Column(String(50), unique=True, nullable=False, index=True)
    order_id = Column(
        String(50), ForeignKey("orders.order_id"), unique=True, nullable=False
    )
    tracking_number = Column(String(100), nullable=False)
    carrier = Column(String(80), nullable=False, default="BlueDart Express")
    status = Column(String(30), nullable=False, index=True)  # pending | in_transit | delayed | delivered | cancelled
    expected_delivery = Column(DateTime, nullable=True)
    actual_delivery = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    order = relationship("Order", back_populates="shipment")


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(Integer, primary_key=True)
    refund_id = Column(String(100), unique=True, nullable=False, index=True)
    order_id = Column(
        String(50), ForeignKey("orders.order_id"), nullable=False, index=True
    )
    amount_paise = Column(Integer, nullable=False)
    restocking_fee_paise = Column(Integer, nullable=False, default=0)
    shipping_refund_paise = Column(Integer, nullable=False, default=0)
    reason = Column(Text, default="", nullable=False)
    status = Column(String(30), nullable=False, index=True)  # pending | approved | processing | completed | failed | escalated
    transaction_ref = Column(String(80), nullable=True)
    idempotency_key = Column(String(120), unique=True, nullable=False)
    approval_id = Column(String(80), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    order = relationship("Order", back_populates="refunds")

    __table_args__ = (
        # Database-level invariant: an order may NEVER have two active/completed refunds.
        # Works natively on both SQLite (>= 3.8.0) and PostgreSQL.
        Index(
            "uq_active_refund_per_order",
            "order_id",
            unique=True,
            sqlite_where=text("status IN ('pending', 'approved', 'processing', 'completed')"),
            postgresql_where=text("status IN ('pending', 'approved', 'processing', 'completed')"),
        ),
    )


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id = Column(Integer, primary_key=True)
    doc_id = Column(String(60), unique=True, nullable=False, index=True)
    filename = Column(String(120), unique=True, nullable=False)
    title = Column(String(200), nullable=False)
    category = Column(String(60), nullable=False)
    effective_date = Column(String(30), nullable=False)
    version = Column(String(20), nullable=False, default="1.0")
    is_addendum = Column(Boolean, default=False, nullable=False)
    supersedes_doc = Column(String(200), nullable=True)
    content = Column(Text, nullable=False)
    sections_json = Column(Text, nullable=False, default="[]")
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(100), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False, default="New Support Conversation")
    active_order_id = Column(String(50), nullable=True)
    is_saved = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    messages = relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.id"
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True)
    conversation_id = Column(
        Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role = Column(String(20), nullable=False)  # user | agent | system
    content = Column(Text, nullable=False)
    citations_json = Column(Text, nullable=False, default="[]")
    escalated = Column(Boolean, default=False, nullable=False)
    conflict_detected = Column(Boolean, default=False, nullable=False)
    metadata_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, default=utcnow, nullable=False)

    conversation = relationship("Conversation", back_populates="messages")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True)
    approval_id = Column(String(80), unique=True, nullable=False, index=True)
    session_id = Column(String(100), nullable=True, index=True)
    order_id = Column(String(50), ForeignKey("orders.order_id"), nullable=False, index=True)
    action_type = Column(String(40), nullable=False, default="refund")  # refund | cancel_and_refund
    amount_paise = Column(Integer, nullable=False)
    restocking_fee_paise = Column(Integer, nullable=False, default=0)
    shipping_refund_paise = Column(Integer, nullable=False, default=0)
    reason = Column(Text, nullable=False, default="")
    applicable_policy = Column(Text, nullable=False, default="")
    required_approval_level = Column(String(40), nullable=False, default="support_agent")
    idempotency_key = Column(String(120), unique=True, nullable=False)
    status = Column(String(30), nullable=False, default="PENDING", index=True)  # PENDING | APPROVED | REJECTED | EXECUTED | FAILED
    decided_by = Column(String(100), nullable=True)
    decision_note = Column(Text, nullable=True)
    refund_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    decided_at = Column(DateTime, nullable=True)
    executed_at = Column(DateTime, nullable=True)


class AgentExecutionTrace(Base):
    __tablename__ = "agent_execution_traces"

    id = Column(Integer, primary_key=True)
    trace_id = Column(String(80), unique=True, nullable=False, index=True)
    session_id = Column(String(100), nullable=False, index=True)
    order_id = Column(String(50), nullable=True, index=True)
    user_request = Column(Text, nullable=False)
    retrieved_chunks_json = Column(Text, nullable=False, default="[]")
    tool_calls_json = Column(Text, nullable=False, default="[]")
    retry_attempts = Column(Integer, nullable=False, default=0)
    duration_ms = Column(Float, nullable=False, default=0.0)
    input_tokens = Column(Integer, nullable=False, default=0)
    output_tokens = Column(Integer, nullable=False, default=0)
    cost_usd = Column(Float, nullable=False, default=0.0)
    status = Column(String(30), nullable=False, default="success", index=True)  # success | escalated | blocked | failed
    escalation_reason = Column(Text, nullable=True)
    conflict_detected = Column(Boolean, default=False, nullable=False)
    grounding_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    event_id = Column(String(80), unique=True, nullable=False, index=True)
    event_type = Column(String(60), nullable=False, index=True)
    severity = Column(String(20), nullable=False, default="info", index=True)  # info | warning | error | critical
    actor = Column(String(80), nullable=False, default="system")
    entity_type = Column(String(50), nullable=False, default="order")
    entity_id = Column(String(80), nullable=True, index=True)
    details_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id = Column(Integer, primary_key=True)
    run_id = Column(String(80), unique=True, nullable=False, index=True)
    suite = Column(String(40), nullable=False, default="mandatory_15")
    total_cases = Column(Integer, nullable=False)
    passed_cases = Column(Integer, nullable=False)
    failed_cases = Column(Integer, nullable=False)
    pass_rate = Column(Float, nullable=False)
    group_scores_json = Column(Text, nullable=False, default="{}")
    results_json = Column(Text, nullable=False, default="[]")
    duration_ms = Column(Float, nullable=False, default=0.0)
    p50_ms = Column(Float, nullable=False, default=0.0)
    p95_ms = Column(Float, nullable=False, default=0.0)
    avg_tokens = Column(Float, nullable=False, default=0.0)
    avg_cost_usd = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class AppSetting(Base):
    __tablename__ = "app_settings"

    id = Column(Integer, primary_key=True)
    key = Column(String(80), unique=True, nullable=False, index=True)
    value = Column(Text, nullable=False, default="")
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
