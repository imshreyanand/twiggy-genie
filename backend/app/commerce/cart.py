from sqlalchemy import select
from ..auth.service import get_profile
from ..errors import DomainError
from ..models import Cart, CartItem, Dish, Restaurant, now, utc
from ..schemas import CartEdit, paise, rupees
from .policy import require_profile, eligibility, eta


def owned_cart(db, user_id, lock=False):
    statement = select(Cart).where(Cart.user_id == user_id)
    cart = db.scalar(
        statement.with_for_update().execution_options(populate_existing=True)
        if lock
        else statement
    )
    if not cart:
        raise DomainError("NOT_FOUND", "Cart not found.", 404)
    return cart


def lines(db, cart):
    return db.scalars(
        select(CartItem)
        .where(CartItem.cart_id == cart.id)
        .order_by(CartItem.created_at, CartItem.dish_id)
    ).all()


def cart_view(db, user_id, cart=None, profile=None):
    profile = profile or get_profile(db, user_id)
    cart = cart or owned_cart(db, user_id)
    restaurant = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    result = []
    total = 0
    prep = 0
    warnings = []
    for line in lines(db, cart):
        dish = db.get(Dish, line.dish_id)
        if not dish or not restaurant:
            continue
        reason = eligibility(dish, restaurant, profile, cart.request_constraints)
        if reason:
            warnings.append(reason[1])
        subtotal = dish.price_paise * line.quantity
        total += subtotal
        prep = max(prep, dish.prep_minutes)
        result.append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "restaurant_id": restaurant.id,
                "quantity": line.quantity,
                "unit_price": rupees(dish.price_paise),
                "subtotal": rupees(subtotal),
                "veg_type": dish.veg_type,
                "allergens": dish.allergens,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "eligible": not reason,
                "reason": reason[1] if reason else None,
            }
        )
    if total > profile.default_budget_paise:
        warnings.append("Total is above your default budget.")
    cap = cart.request_constraints.get("max_total_paise")
    if cap is not None and total > cap:
        warnings.append("Total exceeds the current requested budget.")
    return {
        "ok": True,
        "cart_id": cart.id,
        "revision": cart.revision,
        "sharing_until": utc(cart.invite_expires).isoformat()
        if cart.invite_expires and utc(cart.invite_expires) > now()
        else None,
        "restaurant_id": cart.restaurant_id,
        "restaurant_name": restaurant.name if restaurant else None,
        "items": result,
        "total": rupees(total),
        "total_paise": total,
        "currency": "INR",
        "eta_minutes": eta(restaurant, profile, prep)
        if restaurant and result
        else None,
        "eta_is_approximate": profile.location_source == "city_centroid",
        "warnings": list(dict.fromkeys(warnings)),
        "constraints": cart.request_constraints,
        "eligible": all(x["eligible"] for x in result)
        and (cap is None or total <= cap),
    }


def check_invite(cart, digest):
    if (
        not cart
        or not cart.restaurant_id
        or not cart.invite_expires
        or cart.invite_digest != digest
        or utc(cart.invite_expires) <= now()
    ):
        raise DomainError(
            "INVITE_CLOSED",
            "This group link has closed. Ask the host for a new one.",
            410,
        )


def edit_cart(db, user_id, edit: CartEdit, *, invite_digest: str | None = None):
    profile = get_profile(db, user_id, lock=True)
    require_profile(profile)
    cart = owned_cart(db, user_id, lock=True)
    if invite_digest is not None:
        # Recheck after taking the same locks as checkout, including after a wait.
        check_invite(cart, invite_digest)
        if edit.operation != "add" or edit.quantity != 1:
            raise DomainError("ADD_ONLY", "Guests may add one serving at a time.", 403)
    current = {line.dish_id: line for line in lines(db, cart)}
    quantities = {id: line.quantity for id, line in current.items()}
    constraints = dict(cart.request_constraints)
    if edit.operation == "clear":
        quantities = {}
        constraints = {}
    else:
        if edit.max_total is not None:
            constraints["max_total_paise"] = paise(edit.max_total)
        if edit.diet:
            constraints["diet"] = edit.diet
        if edit.exclude_allergens:
            constraints["exclude_allergens"] = sorted(
                set(constraints.get("exclude_allergens", []))
                | set(edit.exclude_allergens)
            )
        for key in ("max_eta_minutes", "min_spice_level", "max_spice_level"):
            value = getattr(edit, key)
            if value is not None:
                constraints[key] = value
        if (
            edit.max_spice_level is not None
            and constraints.get("min_spice_level", 0) > edit.max_spice_level
        ):
            constraints.pop("min_spice_level", None)
        if (
            edit.min_spice_level is not None
            and constraints.get("max_spice_level", 5) < edit.min_spice_level
        ):
            constraints.pop("max_spice_level", None)
        if edit.operation == "remove":
            if edit.dish_id not in quantities:
                raise DomainError("NOT_FOUND", "Dish is not in your cart.", 404)
            quantities.pop(edit.dish_id)
        else:
            dish = db.get(Dish, edit.dish_id)
            if not dish:
                raise DomainError("NOT_FOUND", "Dish not found.", 404)
            if cart.restaurant_id and dish.restaurant_id != cart.restaurant_id:
                raise DomainError(
                    "CART_RESTAURANT_MISMATCH",
                    "Clear your current restaurant cart before choosing another.",
                    409,
                )
            if edit.operation == "replace":
                if edit.replace_dish_id not in quantities:
                    raise DomainError(
                        "NOT_FOUND", "The dish to replace is not in your cart.", 404
                    )
                quantities.pop(edit.replace_dish_id)
                quantities[dish.id] = quantities.get(dish.id, 0) + edit.quantity
            elif edit.operation == "set":
                if dish.id not in quantities:
                    raise DomainError("NOT_FOUND", "Dish is not in your cart.", 404)
                quantities[dish.id] = edit.quantity
            else:
                quantities[dish.id] = quantities.get(dish.id, 0) + edit.quantity
    total = 0
    restaurant_id = None
    for dish_id, quantity in quantities.items():
        if not 1 <= quantity <= 100:
            raise DomainError("INVALID_INPUT", "Quantity must be 1–100.", 422)
        dish = db.get(Dish, dish_id)
        restaurant = db.get(Restaurant, dish.restaurant_id)
        if restaurant_id and restaurant_id != restaurant.id:
            raise DomainError(
                "CART_RESTAURANT_MISMATCH", "A cart can contain one restaurant.", 409
            )
        restaurant_id = restaurant.id
        reason = eligibility(dish, restaurant, profile, constraints)
        # Removing items is always permitted so users can resolve an invalidated cart.
        if reason and edit.operation != "remove":
            raise DomainError(*reason, 409)
        total += dish.price_paise * quantity
    cap = constraints.get("max_total_paise")
    if cap is not None and total > cap and edit.operation != "remove":
        raise DomainError(
            "BUDGET_EXCEEDED",
            "This cart would exceed your stated budget.",
            409,
            {"max_total": rupees(cap), "total": rupees(total)},
        )
    for dish_id, line in current.items():
        if dish_id not in quantities:
            db.delete(line)
        else:
            line.quantity = quantities[dish_id]
    for dish_id, quantity in quantities.items():
        if dish_id not in current:
            db.add(CartItem(cart_id=cart.id, dish_id=dish_id, quantity=quantity))
    if not restaurant_id:
        cart.invite_digest = cart.invite_expires = None
    cart.restaurant_id = restaurant_id
    cart.request_constraints = constraints if quantities else {}
    cart.revision += 1
    db.commit()
    return cart_view(db, user_id)
