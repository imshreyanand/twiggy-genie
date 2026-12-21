from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from app.db import engine, SessionLocal
from app.models import Order, now
from app.commerce.orders import place
from app.schemas import PlaceInput
from app.errors import DomainError
from tests.helpers import tool


def prepared(client, auth):
    selected = client.get("/api/restaurants", headers=auth).json()["restaurants"][0][
        "dishes"
    ][0]
    assert tool(client, auth, "add_to_cart", {"dish_id": selected["id"]})["ok"]
    return selected, tool(client, auth, "preview_order")


@pytest.mark.skipif(
    engine.dialect.name != "postgresql",
    reason="Row-lock concurrency is verified using PostgreSQL.",
)
def test_concurrent_confirmation_only_creates_one_order(client, fresh):
    auth = fresh()
    _, p = prepared(client, auth)
    user = client.get("/api/profile", headers=auth).json()["user_id"]

    def attempt():
        with SessionLocal() as db:
            try:
                return place(db, user, PlaceInput(confirmation_id=p["confirmation_id"]))
            except DomainError as e:
                return e.envelope()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: attempt(), range(2)))
    assert sum(bool(x["ok"]) for x in results) == 1
    assert (
        next(x for x in results if not x["ok"])["error"]["code"]
        == "CONFIRMATION_ALREADY_USED"
    )
    assert len(client.get("/api/orders", headers=auth).json()["orders"]) == 1


def test_preference_memory_and_opt_out(client, fresh):
    auth = fresh()
    other = fresh()
    selected, p = prepared(client, auth)
    order = tool(client, auth, "place_order", {"confirmation_id": p["confirmation_id"]})
    with SessionLocal() as db:
        saved = db.get(Order, order["order_id"])
        saved.placed_at = now() - timedelta(seconds=100)
        db.commit()
    assert (
        tool(client, auth, "track_order", {"order_id": order["order_id"]})["status"]
        == "DELIVERED"
    )
    assert (
        client.get("/api/preferences", headers=auth).json()["dishes"][0]["id"]
        == selected["id"]
    )
    assert not client.get("/api/preferences", headers=other).json()["dishes"]
    result = client.put(
        "/api/profile",
        headers=auth,
        json={
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "budget": 500,
            "address": "Home",
            "preference_memory_enabled": False,
        },
    )
    assert result.status_code == 200
    assert client.get("/api/preferences", headers=auth).json()["dishes"] == []


@pytest.mark.skipif(
    engine.dialect.name != "postgresql",
    reason="Cart row locks are verified against PostgreSQL.",
)
def test_concurrent_cart_adds_merge_quantity(client, fresh):
    from app.commerce.cart import edit_cart
    from app.schemas import CartEdit

    auth = fresh()
    dish = client.get("/api/restaurants", headers=auth).json()["restaurants"][0][
        "dishes"
    ][0]
    user = client.get("/api/profile", headers=auth).json()["user_id"]

    def attempt():
        with SessionLocal() as db:
            return edit_cart(db, user, CartEdit(dish_id=dish["id"], quantity=1))

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: attempt(), range(2)))
    assert all(r["ok"] for r in results)
    items = client.get("/api/cart", headers=auth).json()["items"]
    assert len(items) == 1 and items[0]["quantity"] == 2
