import secrets
from datetime import timedelta

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from ..auth.service import get_profile
from ..commerce.cart import owned_cart, check_invite
from ..commerce.orders import digest
from ..commerce.policy import eligibility
from ..errors import DomainError
from ..models import Cart, Dish, Restaurant, now
from ..schemas import rupees
from .accounts import DB, UserID
from ..schemas import CartEdit
from ..commerce.cart import cart_view, edit_cart

router = APIRouter(prefix="/api")


@router.get("/cart")
def view(db: DB, user_id: UserID):
    return cart_view(db, user_id)


@router.post("/cart/items")
def edit(body: CartEdit, db: DB, user_id: UserID):
    return edit_cart(db, user_id, body)


# Guests have a short-lived, add-only capability. Never put the link secret in a URL
# sent to the server, an access log, an MCP response or the host's conversation.
@router.post("/cart/invite")
def invite(db: DB, user_id: UserID, response: Response):
    cart = owned_cart(db, user_id, lock=True)
    if not cart.restaurant_id:
        raise DomainError("EMPTY_CART", "Add a dish first to choose a restaurant.", 409)
    key = secrets.token_urlsafe(32)
    cart.invite_digest = digest(key)
    cart.invite_expires = now() + timedelta(minutes=30)
    expires = cart.invite_expires
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"invite": key, "expires_at": expires}


@router.delete("/cart/invite")
def revoke(db: DB, user_id: UserID):
    cart = owned_cart(db, user_id, lock=True)
    cart.invite_digest = cart.invite_expires = None
    db.commit()
    return {"ok": True}


class Invite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invite: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$", repr=False)

    def resolve(self, db):
        hashed = digest(self.invite)
        cart = db.scalar(select(Cart).where(Cart.invite_digest == hashed))
        check_invite(cart, hashed)
        return cart


class GuestPick(Invite):
    dish_id: str = Field(min_length=1, max_length=64)


@router.post("/group/menu")
def shared_menu(body: Invite, db: DB, response: Response):
    cart = body.resolve(db)
    profile = get_profile(db, cart.user_id)
    restaurant = db.get(Restaurant, cart.restaurant_id)
    cap = cart.request_constraints.get("max_total_paise")
    # Show only servings that fit, without exposing the host's cart or spending limit.
    remaining = None
    if cap is not None:
        remaining = cap - cart_view(db, cart.user_id, cart, profile)["total_paise"]
    dishes = db.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant.id).order_by(Dish.name)
    )
    response.headers["Cache-Control"] = "no-store"
    return {
        "restaurant": restaurant.name,
        "expires_at": cart.invite_expires,
        "dishes": [
            {
                "id": d.id,
                "name": d.name,
                "price": rupees(d.price_paise),
                "veg_type": d.veg_type,
                "allergens": d.allergens,
            }
            for d in dishes
            if (remaining is None or d.price_paise <= remaining)
            and not eligibility(d, restaurant, profile, cart.request_constraints)
        ],
    }


@router.post("/group/add")
def guest_add(body: GuestPick, db: DB):
    cart = body.resolve(db)
    edit_cart(
        db,
        cart.user_id,
        CartEdit(dish_id=body.dish_id),
        invite_digest=digest(body.invite),
    )
    return {"ok": True}
