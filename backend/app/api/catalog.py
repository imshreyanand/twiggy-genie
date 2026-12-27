from datetime import datetime, timedelta, timezone
from ..auth.service import get_profile
from fastapi import APIRouter, Response
from typing import Annotated
from fastapi import Query
from .accounts import DB, UserID
from ..schemas import SearchInput
from ..commerce.catalog import search, menu

router = APIRouter(prefix="/api")


@router.get("/restaurants")
def restaurants(filters: Annotated[SearchInput, Query()], db: DB, user_id: UserID):
    return search(db, user_id, filters, dish_limit=25)


@router.get("/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str, db: DB, user_id: UserID, include_ineligible: bool = True
):
    return menu(db, user_id, restaurant_id, include_ineligible)


def meal_period(hour: int):
    if 5 <= hour < 11:
        return "Breakfast", ("idli", "dosa", "upma", "paratha", "poha", "sambar")
    if 11 <= hour < 16:
        return "Lunch", ("thali", "rice", "biryani", "bowl", "salad", "khichdi")
    if 16 <= hour < 19:
        return "Evening snacks", ("chaat", "puri", "roll", "vada", "pav", "bhel")
    if 19 <= hour < 23:
        return "Dinner", ("curry", "paneer", "masala", "biryani", "thali", "noodles")
    return "Late-night bites", ("sandwich", "roll", "noodles", "pizza", "idli", "dosa")


@router.get("/suggestions/now")
def suggestions(db: DB, user_id: UserID, response: Response):
    # Each supported city uses IST, including when the user is browsing abroad.
    current = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    label, keywords = meal_period(current.hour)
    profile = get_profile(db, user_id)
    results = search(db, user_id, SearchInput(limit=25))
    candidates = [d for r in results["restaurants"] for d in r["dishes"]]

    def rank(d):
        matches = any(word in d["name"].casefold() for word in keywords)
        return (
            d["price"] > profile.default_budget_paise / 100,
            not matches,
            d["eta_minutes"],
            -d["rating"],
        )

    # One result per dish family, even when the menu has several portion sizes.
    unique = {}
    for dish in sorted(candidates, key=rank):
        unique.setdefault(dish["name"].split(" (")[0].casefold(), dish)
        if len(unique) == 3:
            break
    response.headers["Cache-Control"] = "private, no-store"
    return {"period": label, "dishes": list(unique.values())}
