from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    BigInteger,
    Text,
    Float,
    String,
    JSON,
    CheckConstraint,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


def uid() -> str:
    return str(uuid4())


def utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


JSONValue = JSON().with_variant(JSONB(), "postgresql")
TextList = JSON().with_variant(ARRAY(Text()), "postgresql")
UUID = Uuid(as_uuid=False)


class User(Base):
    __tablename__ = "app_users"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    auth_subject: Mapped[str | None] = mapped_column(UUID, unique=True, nullable=True)
    user_type: Mapped[str] = mapped_column(String(16), default="normal")
    display_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    __table_args__ = (
        CheckConstraint(
            "(user_type = 'normal' AND auth_subject IS NOT NULL) OR (user_type = 'evaluator' AND auth_subject IS NULL)",
            name="user_identity_shape",
        ),
    )


class Profile(Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("app_users.id", ondelete="CASCADE"), primary_key=True
    )
    city: Mapped[str | None] = mapped_column(Text)
    delivery_address: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    location_source: Mapped[str] = mapped_column(Text, default="unset")
    diet: Mapped[str | None] = mapped_column(Text)
    allergens: Mapped[list[str]] = mapped_column(TextList, default=list)
    default_budget_paise: Mapped[int] = mapped_column(BigInteger, default=50000)
    preference_memory_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    profile_revision: Mapped[int] = mapped_column(BigInteger, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    __table_args__ = (
        CheckConstraint("default_budget_paise > 0", name="positive_budget"),
    )


class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("app_users.id", ondelete="CASCADE"), unique=True
    )
    restaurant_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("restaurants.id", name="fk_cart_restaurant")
    )
    invite_digest: Mapped[str | None] = mapped_column(
        String(64), unique=True, index=True
    )
    invite_expires: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(BigInteger, default=0)
    request_constraints: Mapped[dict] = mapped_column(JSONValue, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    city: Mapped[str] = mapped_column(Text, index=True)
    cuisine: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    rating: Mapped[float] = mapped_column(Float)
    open_hours: Mapped[str] = mapped_column(Text)
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(
        Text, ForeignKey("restaurants.id"), index=True
    )
    name: Mapped[str] = mapped_column(Text)
    veg_type: Mapped[str] = mapped_column(Text)
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list[str]] = mapped_column(TextList)
    price_paise: Mapped[int] = mapped_column(BigInteger)
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    __table_args__ = (
        CheckConstraint("veg_type IN ('veg','egg','nonveg')", name="dish_diet"),
        CheckConstraint("spice_level BETWEEN 0 AND 5", name="dish_spice"),
        CheckConstraint(
            "price_paise > 0 AND prep_minutes >= 0", name="dish_price_prep"
        ),
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    cart_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("carts.id", ondelete="CASCADE"), primary_key=True
    )
    dish_id: Mapped[str] = mapped_column(
        Text, ForeignKey("dishes.id"), primary_key=True
    )
    quantity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 100", name="cart_quantity"),
    )


class Confirmation(Base):
    __tablename__ = "order_confirmations"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    token_digest: Mapped[str] = mapped_column(Text, unique=True)
    user_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("app_users.id", ondelete="CASCADE"), index=True
    )
    cart_id: Mapped[str] = mapped_column(UUID, ForeignKey("carts.id"), index=True)
    cart_revision: Mapped[int] = mapped_column(BigInteger)
    profile_revision: Mapped[int] = mapped_column(BigInteger)
    snapshot: Mapped[dict] = mapped_column(JSONValue)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    requires_high_value_confirmation: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(UUID, ForeignKey("app_users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(Text, ForeignKey("restaurants.id"))
    restaurant_name: Mapped[str] = mapped_column(Text)
    confirmation_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("order_confirmations.id"), unique=True
    )
    total_paise: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    delivery_city: Mapped[str] = mapped_column(Text)
    delivery_address: Mapped[str] = mapped_column(Text)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    eta_minutes: Mapped[int] = mapped_column(Integer)
    eta_is_approximate: Mapped[bool] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(String(20), default="PLACED", index=True)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "status IN ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED')",
            name="valid_order_status",
        ),
        CheckConstraint(
            "total_paise > 0 AND eta_minutes >= 0", name="valid_order_amount"
        ),
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    order_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    dish_id: Mapped[str] = mapped_column(Text, ForeignKey("dishes.id"))
    dish_name: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_paise: Mapped[int] = mapped_column(BigInteger)
    veg_type: Mapped[str] = mapped_column(Text)
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    allergens: Mapped[list[str]] = mapped_column(TextList)
    __table_args__ = (
        UniqueConstraint("order_id", "dish_id", name="unique_order_dish"),
    )


class OrderEvent(Base):
    __tablename__ = "order_status_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(20))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("order_id", "status", name="unique_order_status"),
    )


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("app_users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(Text, default="New conversation")
    agent_state: Mapped[dict] = mapped_column(JSONValue, default=dict)
    state_revision: Mapped[int] = mapped_column(BigInteger, default=0)
    active_turn: Mapped[str | None] = mapped_column(UUID, nullable=True)
    turn_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[str] = mapped_column(UUID, primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(
        UUID, ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    sequence: Mapped[int] = mapped_column(BigInteger)
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str | None] = mapped_column(Text)
    structured_payload: Mapped[dict | None] = mapped_column(JSONValue)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (
        UniqueConstraint("conversation_id", "sequence", name="unique_chat_sequence"),
    )
