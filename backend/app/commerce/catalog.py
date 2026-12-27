from sqlalchemy import select
from ..auth.service import get_profile
from ..models import Dish, Restaurant
from ..schemas import SearchInput, rupees, paise
from ..errors import DomainError
from .policy import eligibility, eta, require_profile


def restaurant_view(r):
    return {
        "id": r.id,
        "restaurant_id": r.id,
        "name": r.name,
        "city": r.city,
        "cuisine": r.cuisine,
        "rating": r.rating,
        "is_open": r.is_open,
        "open_hours": r.open_hours,
        "price_band": r.price_band,
    }


def dish_view(d, r, p, restrictions=None):
    reason = eligibility(d, r, p, restrictions)
    return {
        "id": d.id,
        "dish_id": d.id,
        "restaurant_id": r.id,
        "restaurant_name": r.name,
        "name": d.name,
        "veg_type": d.veg_type,
        "jain_friendly": d.jain_friendly,
        "spice_level": d.spice_level,
        "allergens": d.allergens,
        "price": rupees(d.price_paise),
        "prep_minutes": d.prep_minutes,
        "rating": d.rating,
        "eta_minutes": eta(r, p, d.prep_minutes),
        "eligible": reason is None,
        "reason": reason[1] if reason else None,
    }


def search(db, user_id, filters: SearchInput, *, dish_limit: int = 8):
    p = get_profile(db, user_id)
    require_profile(p)
    words = (filters.query or "").casefold().split()
    if filters.city and filters.city != p.city:
        return {"ok": True, "restaurants": []}
    conditions = [Restaurant.city == p.city, Restaurant.is_open.is_(True)]
    if filters.cuisine:
        conditions.append(
            Restaurant.cuisine.icontains(filters.cuisine.strip(), autoescape=True)
        )
    if filters.min_price is not None:
        conditions.append(Dish.price_paise * filters.quantity >= paise(filters.min_price))
    if filters.min_rating is not None:
        conditions.append(Restaurant.rating >= filters.min_rating)
    rows = db.execute(
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(*conditions)
    ).all()
    opts = filters.model_dump(exclude_none=True)
    # Both the explicit and the saved diet must hold.
    if filters.veg_only:
        opts["diet"] = "jain" if filters.diet == "jain" else "veg"
    groups = {}
    for r, d in rows:
        text = f"{r.name} {r.cuisine} {d.name}".casefold()
        if not all(word in text for word in words):
            continue
        if eligibility(d, r, p, opts):
            continue
        if filters.max_price is not None and d.price_paise * filters.quantity > paise(
            filters.max_price
        ):
            continue
        value = dish_view(d, r, p, opts)
        group = groups.setdefault(r.id, {**restaurant_view(r), "dishes": []})
        group["dishes"].append(value)
    for group in groups.values():
        group["dishes"].sort(
            key=lambda d: (
                d["price"] * filters.quantity > rupees(p.default_budget_paise),
                -d["rating"],
                d["eta_minutes"],
                d["price"],
                d["id"],
            )
        )
        group["matching_dishes"] = len(group["dishes"])
        group["dishes"] = group["dishes"][:dish_limit]
        group["eta_minutes"] = min(d["eta_minutes"] for d in group["dishes"])
    restaurants = sorted(
        groups.values(),
        key=lambda r: (
            all(
                d["price"] * filters.quantity > rupees(p.default_budget_paise)
                for d in r["dishes"]
            ),
            -r["rating"],
            r["eta_minutes"],
            r["id"],
        ),
    )[: filters.limit]
    return {"ok": True, "restaurants": restaurants}


def menu(db, user_id, restaurant_id, include_ineligible=True):
    p = get_profile(db, user_id)
    require_profile(p)
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise DomainError("NOT_FOUND", "Restaurant not found.", 404)
    items = db.scalars(
        select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
    ).all()
    dishes = [dish_view(d, r, p) for d in items]
    return {
        "ok": True,
        "restaurant": restaurant_view(r),
        "dishes": [d for d in dishes if include_ineligible or d["eligible"]],
    }
