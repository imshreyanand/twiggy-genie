import hashlib
import secrets
from datetime import timedelta
from uuid import UUID
from sqlalchemy import select, update, delete
from ..auth.service import get_profile
from ..config import settings
from ..errors import DomainError
from ..models import (
    CartItem,
    Confirmation,
    Dish,
    Order,
    OrderItem,
    OrderEvent,
    Restaurant,
    now,
    utc,
)
from ..schemas import PreviewInput, PlaceInput, paise, rupees
from .cart import owned_cart, lines, cart_view
from .policy import eligibility, require_profile


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def quote_snapshot(db, profile, cart):
    if not cart.restaurant_id:
        raise DomainError("EMPTY_CART", "Add a dish before reviewing the order.", 409)
    # Serialize quotes against concurrent catalog updates where PostgreSQL is used.
    restaurant = db.scalar(
        select(Restaurant).where(Restaurant.id == cart.restaurant_id).with_for_update()
    )
    if not restaurant or not restaurant.is_open:
        raise DomainError("RESTAURANT_CLOSED", "This restaurant is closed.", 409)
    for line in lines(db, cart):
        dish = db.scalar(select(Dish).where(Dish.id == line.dish_id).with_for_update())
        reason = eligibility(dish, restaurant, profile, cart.request_constraints)
        if reason:
            raise DomainError(*reason, 409)
    data = cart_view(db, profile.user_id, cart, profile)
    if not data["items"]:
        raise DomainError("EMPTY_CART", "Your cart is empty.", 409)
    if not data["eligible"]:
        raise DomainError(
            "BUDGET_EXCEEDED",
            "Resolve the cart's budget or eligibility conflicts.",
            409,
        )
    return {
        **data,
        "address": profile.delivery_address,
        "city": profile.city,
        "latitude": profile.latitude,
        "longitude": profile.longitude,
    }


def preview(db, user_id, body: PreviewInput):
    profile = get_profile(db, user_id, lock=True)
    require_profile(profile)
    cart = owned_cart(db, user_id, lock=True)
    if body.max_total is not None:
        old = cart.request_constraints.get("max_total_paise")
        cap = (
            min(old, paise(body.max_total))
            if old is not None
            else paise(body.max_total)
        )
        if cap != old:
            cart.request_constraints = {
                **cart.request_constraints,
                "max_total_paise": cap,
            }
            cart.revision += 1
    snap = quote_snapshot(db, profile, cart)
    moment = now()
    db.execute(
        update(Confirmation)
        .where(
            Confirmation.cart_id == cart.id,
            Confirmation.consumed_at.is_(None),
            Confirmation.revoked_at.is_(None),
        )
        .values(revoked_at=moment)
    )
    token = secrets.token_urlsafe(32)
    confirmation = Confirmation(
        token_digest=digest(token),
        user_id=user_id,
        cart_id=cart.id,
        cart_revision=cart.revision,
        profile_revision=profile.profile_revision,
        snapshot=snap,
        total_paise=snap["total_paise"],
        requires_high_value_confirmation=snap["total_paise"] > 200000,
        expires_at=moment + timedelta(seconds=settings().confirmation_ttl_seconds),
    )
    db.add(confirmation)
    db.commit()
    return {
        "ok": True,
        "confirmation_id": token,
        "expires_at": utc(confirmation.expires_at).isoformat(),
        "requires_high_value_confirmation": confirmation.requires_high_value_confirmation,
        "profile_revision": profile.profile_revision,
        **snap,
    }


def place(db, user_id, body: PlaceInput):
    profile = get_profile(db, user_id, lock=True)
    require_profile(profile)
    cart = owned_cart(db, user_id, lock=True)
    c = db.scalar(
        select(Confirmation)
        .where(
            Confirmation.token_digest == digest(body.confirmation_id),
            Confirmation.user_id == user_id,
        )
        .with_for_update()
    )
    if not c:
        raise DomainError(
            "CONFIRMATION_REQUIRED",
            "A valid confirmation ID from your preview is required.",
            409,
        )
    if c.consumed_at:
        existing = db.scalar(
            select(Order).where(Order.confirmation_id == c.id, Order.user_id == user_id)
        )
        raise DomainError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation has already been used.",
            409,
            {"order_id": existing.id if existing else None},
        )
    if utc(c.expires_at) <= now():
        raise DomainError("CONFIRMATION_EXPIRED", "Review your order again.", 409)
    if (
        c.revoked_at
        or c.cart_id != cart.id
        or c.cart_revision != cart.revision
        or c.profile_revision != profile.profile_revision
    ):
        raise DomainError(
            "CONFIRMATION_STALE", "Your cart or profile changed. Review it again.", 409
        )
    snap = quote_snapshot(db, profile, cart)
    if snap != c.snapshot:
        raise DomainError(
            "CONFIRMATION_STALE", "The order quote changed. Review it again.", 409
        )
    if c.requires_high_value_confirmation and not body.high_value_confirmed:
        raise DomainError(
            "HIGH_VALUE_CONFIRMATION_REQUIRED",
            "Ask the user to explicitly confirm the order above ₹2,000 again.",
            409,
        )
    order = Order(
        user_id=user_id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=snap["restaurant_name"],
        confirmation_id=c.id,
        total_paise=c.total_paise,
        delivery_city=profile.city,
        delivery_address=profile.delivery_address,
        latitude=snap["latitude"],
        longitude=snap["longitude"],
        eta_minutes=snap["eta_minutes"],
        eta_is_approximate=snap["eta_is_approximate"],
        status="PLACED",
    )
    db.add(order)
    db.flush()
    for item in snap["items"]:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item["dish_id"],
                dish_name=item["name"],
                quantity=item["quantity"],
                unit_price_paise=paise(item["unit_price"]),
                veg_type=item["veg_type"],
                jain_friendly=item["jain_friendly"],
                allergens=item["allergens"],
            )
        )
    db.add(OrderEvent(order_id=order.id, status="PLACED", occurred_at=order.placed_at))
    c.consumed_at = now()
    db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
    cart.invite_digest = cart.invite_expires = None
    cart.restaurant_id = None
    cart.request_constraints = {}
    cart.revision += 1
    db.commit()
    return order_view(db, order)


TERMINAL = {"DELIVERED", "CANCELLED"}


def owned_order(db, user_id, order_id, lock=False):
    try:
        order_id = str(UUID(order_id))
    except (ValueError, TypeError):
        raise DomainError("NOT_FOUND", "Order not found.", 404) from None
    statement = select(Order).where(Order.id == order_id, Order.user_id == user_id)
    order = db.scalar(statement.with_for_update() if lock else statement)
    if not order:
        raise DomainError("NOT_FOUND", "Order not found.", 404)
    return order


def advance(db, order):
    if order.status in TERMINAL:
        return
    config = settings()
    stages = [
        ("ACCEPTED", config.accepted_seconds),
        ("PREPARING", config.preparing_seconds),
        ("OUT_FOR_DELIVERY", config.delivery_seconds),
        ("DELIVERED", config.delivered_seconds),
    ]
    existing = set(
        db.scalars(
            select(OrderEvent.status).where(OrderEvent.order_id == order.id)
        ).all()
    )
    for status, offset in stages:
        due = utc(order.placed_at) + timedelta(seconds=offset)
        if due <= now() and status not in existing:
            db.add(OrderEvent(order_id=order.id, status=status, occurred_at=due))
            order.status = status
            order.status_updated_at = due


def order_view(db, order):
    items = db.scalars(
        select(OrderItem)
        .where(OrderItem.order_id == order.id)
        .order_by(OrderItem.dish_id)
    ).all()
    events = db.scalars(
        select(OrderEvent)
        .where(OrderEvent.order_id == order.id)
        .order_by(OrderEvent.occurred_at, OrderEvent.id)
    ).all()
    return {
        "ok": True,
        "order_id": order.id,
        "id": order.id,
        "restaurant_id": order.restaurant_id,
        "restaurant_name": order.restaurant_name,
        "status": order.status,
        "total": rupees(order.total_paise),
        "currency": "INR",
        "eta_minutes": order.eta_minutes,
        "eta_is_approximate": order.eta_is_approximate,
        "address": order.delivery_address,
        "placed_at": utc(order.placed_at).isoformat(),
        "cancelled_at": utc(order.cancelled_at).isoformat()
        if order.cancelled_at
        else None,
        "items": [
            {
                "dish_id": i.dish_id,
                "name": i.dish_name,
                "quantity": i.quantity,
                "unit_price": rupees(i.unit_price_paise),
                "veg_type": i.veg_type,
                "allergens": i.allergens,
                "jain_friendly": i.jain_friendly,
            }
            for i in items
        ],
        "timeline": [
            {
                "id": event.id,
                "status": event.status,
                "occurred_at": utc(event.occurred_at).isoformat(),
            }
            for event in events
        ],
    }


def track(db, user_id, order_id):
    order = owned_order(db, user_id, order_id, lock=True)
    advance(db, order)
    db.commit()
    return order_view(db, order)


def history(db, user_id):
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == user_id)
        .order_by(Order.placed_at.desc())
        .with_for_update()
    ).all()
    for order in orders:
        advance(db, order)
    db.commit()
    return {"ok": True, "orders": [order_view(db, order) for order in orders]}


def cancel(db, user_id, order_id):
    order = owned_order(db, user_id, order_id, lock=True)
    advance(db, order)
    if order.status == "DELIVERED":
        db.commit()
        raise DomainError(
            "ORDER_NOT_CANCELLABLE", "Delivered orders cannot be cancelled.", 409
        )
    if order.status != "CANCELLED":
        order.status = "CANCELLED"
        order.cancelled_at = now()
        order.status_updated_at = order.cancelled_at
        db.add(
            OrderEvent(
                order_id=order.id, status="CANCELLED", occurred_at=order.cancelled_at
            )
        )
    db.commit()
    return order_view(db, order)
