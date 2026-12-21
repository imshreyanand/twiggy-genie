from collections import Counter
from sqlalchemy import select
from ..auth.service import get_profile
from ..models import Order, OrderItem, Dish, Restaurant
from .catalog import dish_view
from .policy import eligibility


def preferences(db, user_id):
    profile = get_profile(db, user_id)
    if not profile.preference_memory_enabled or not profile.city or not profile.diet:
        return {"ok": True, "dishes": []}
    history = db.execute(
        select(OrderItem.dish_id, OrderItem.quantity)
        .join(Order)
        .where(Order.user_id == user_id, Order.status == "DELIVERED")
        .order_by(Order.placed_at.desc())
    ).all()
    ranked = Counter()
    for dish_id, quantity in history:
        ranked[dish_id] += quantity
    results = []
    for dish_id, _ in ranked.most_common():
        dish = db.get(Dish, dish_id)
        if not dish:
            continue
        restaurant = db.get(Restaurant, dish.restaurant_id)
        if eligibility(dish, restaurant, profile):
            continue
        results.append(dish_view(dish, restaurant, profile))
        if len(results) >= 5:
            break
    return {"ok": True, "dishes": results}
