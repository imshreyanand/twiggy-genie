from datetime import timedelta
from sqlalchemy import select
from app.db import SessionLocal
from app.models import Confirmation, Order, now
from tests.helpers import tool


def suitable(client, a):
    return client.get("/api/restaurants", headers=a).json()["restaurants"][0]["dishes"][
        0
    ]


def test_cart_edit_safety_and_isolation(client, fresh):
    a = fresh(allergens=["peanut"])
    b = fresh()
    safe = suitable(client, a)
    assert client.get("/api/cart", headers=a).json()["items"] == []
    assert (
        tool(client, a, "add_to_cart", {"dish_id": safe["id"]})["total"]
        == safe["price"]
    )
    assert (
        tool(
            client,
            a,
            "add_to_cart",
            {"dish_id": safe["id"], "quantity": 2, "operation": "set"},
        )["total"]
        == safe["price"] * 2
    )
    assert tool(client, b, "view_cart")["items"] == []
    rows = client.get("/api/restaurants", headers=a).json()["restaurants"]
    other = next(
        d for r in rows for d in r["dishes"] if r["id"] != safe["restaurant_id"]
    )
    assert (
        tool(client, a, "add_to_cart", {"dish_id": other["id"]})["error"]["code"]
        == "CART_RESTAURANT_MISMATCH"
    )
    assert (
        tool(client, a, "add_to_cart", {"dish_id": safe["id"], "max_total": 1})[
            "error"
        ]["code"]
        == "BUDGET_EXCEEDED"
    )
    assert tool(client, a, "view_cart")["items"][0]["quantity"] == 2
    assert (
        tool(client, a, "add_to_cart", {"operation": "remove", "dish_id": safe["id"]})[
            "items"
        ]
        == []
    )
    from app.models import Dish, Restaurant

    with SessionLocal() as db:
        unsafe = (
            db.execute(
                select(Dish)
                .join(Restaurant)
                .where(
                    Restaurant.city == "Bengaluru",
                    Restaurant.is_open.is_(True),
                    Dish.veg_type == "nonveg",
                )
            )
            .scalars()
            .first()
            .id
        )
        closed = (
            db.execute(
                select(Dish)
                .join(Restaurant)
                .where(Restaurant.city == "Bengaluru", Restaurant.is_open.is_(False))
            )
            .scalars()
            .first()
        )
        closed_id = closed.id if closed else None
    assert (
        tool(client, a, "add_to_cart", {"dish_id": unsafe})["error"]["code"]
        == "DIET_CONFLICT"
    )
    if closed_id:
        assert (
            tool(client, a, "add_to_cart", {"dish_id": closed_id})["error"]["code"]
            == "RESTAURANT_CLOSED"
        )


def test_confirmation_flow_and_replay(client, fresh):
    a, b = fresh(), fresh()
    safe = suitable(client, a)
    tool(client, a, "add_to_cart", {"dish_id": safe["id"]})
    p = tool(client, a, "preview_order")
    id = p["confirmation_id"]
    assert client.get("/api/orders", headers=a).json()["orders"] == []
    assert (
        tool(client, b, "place_order", {"confirmation_id": id})["error"]["code"]
        == "CONFIRMATION_REQUIRED"
    )
    tool(client, a, "add_to_cart", {"dish_id": safe["id"]})
    assert (
        tool(client, a, "place_order", {"confirmation_id": id})["error"]["code"]
        == "CONFIRMATION_STALE"
    )
    p = tool(client, a, "preview_order")
    placed = tool(client, a, "place_order", {"confirmation_id": p["confirmation_id"]})
    assert placed["status"] == "PLACED" and placed["total"] == 2 * safe["price"]
    assert (
        tool(client, a, "place_order", {"confirmation_id": p["confirmation_id"]})[
            "error"
        ]["code"]
        == "CONFIRMATION_ALREADY_USED"
    )
    assert (
        tool(client, b, "track_order", {"order_id": placed["order_id"]})["error"][
            "code"
        ]
        == "NOT_FOUND"
    )
    assert tool(client, a, "view_cart")["items"] == []
    assert (
        tool(client, a, "cancel_order", {"order_id": placed["order_id"]})["status"]
        == "CANCELLED"
    )
    assert (
        tool(client, a, "track_order", {"order_id": placed["order_id"]})["status"]
        == "CANCELLED"
    )


def test_expiry_high_value_and_lifecycle(client, fresh):
    a = fresh()
    safe = suitable(client, a)
    tool(client, a, "add_to_cart", {"dish_id": safe["id"], "quantity": 30})
    p = tool(client, a, "preview_order")
    assert p["requires_high_value_confirmation"]
    assert (
        tool(client, a, "place_order", {"confirmation_id": p["confirmation_id"]})[
            "error"
        ]["code"]
        == "HIGH_VALUE_CONFIRMATION_REQUIRED"
    )
    with SessionLocal() as db:
        c = db.scalar(
            select(Confirmation).where(
                Confirmation.user_id
                == client.get("/api/profile", headers=a).json()["user_id"]
            )
        )
        c.expires_at = now() - timedelta(seconds=1)
        db.commit()
    assert (
        tool(
            client,
            a,
            "place_order",
            {"confirmation_id": p["confirmation_id"], "high_value_confirmed": True},
        )["error"]["code"]
        == "CONFIRMATION_EXPIRED"
    )
    p = tool(client, a, "preview_order")
    o = tool(
        client,
        a,
        "place_order",
        {"confirmation_id": p["confirmation_id"], "high_value_confirmed": True},
    )
    with SessionLocal() as db:
        order = db.get(Order, o["order_id"])
        order.placed_at = now() - timedelta(seconds=100)
        db.commit()
    last = tool(client, a, "track_order", {"order_id": o["order_id"]})
    assert last["status"] == "DELIVERED"
    assert {x["status"] for x in last["timeline"]} == {
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED",
    }
    assert (
        tool(client, a, "cancel_order", {"order_id": o["order_id"]})["error"]["code"]
        == "ORDER_NOT_CANCELLABLE"
    )


def test_saved_allergen_and_profile_revision_guard(client, fresh):
    from app.models import Dish, Restaurant

    auth = fresh(allergens=["peanut"])
    with SessionLocal() as db:
        unsafe = next(
            d
            for d in db.scalars(
                select(Dish)
                .join(Restaurant)
                .where(
                    Restaurant.city == "Bengaluru",
                    Restaurant.is_open.is_(True),
                    Dish.veg_type == "veg",
                )
            )
            if "peanut" in d.allergens
        )
        unsafe_id = unsafe.id
    assert (
        tool(client, auth, "add_to_cart", {"dish_id": unsafe_id})["error"]["code"]
        == "ALLERGEN_CONFLICT"
    )
    dish = suitable(client, auth)
    tool(client, auth, "add_to_cart", {"dish_id": dish["id"]})
    quote = tool(client, auth, "preview_order")
    profile = client.put(
        "/api/profile",
        headers=auth,
        json={
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": ["peanut"],
            "budget": 500,
            "address": "Updated address",
        },
    )
    assert profile.status_code == 200
    assert (
        tool(
            client, auth, "place_order", {"confirmation_id": quote["confirmation_id"]}
        )["error"]["code"]
        == "CONFIRMATION_STALE"
    )


def test_atomic_replacement_rejects_ineligible_dish(client, fresh):
    auth = fresh()
    menu = tool(client, auth, "get_menu", {"restaurant_id": "R085"})["dishes"]
    original = next(d for d in menu if d["eligible"])
    blocked = next(d for d in menu if not d["eligible"])
    cart = tool(client, auth, "add_to_cart", {"dish_id": original["id"]})
    assert cart["ok"]
    result = tool(
        client,
        auth,
        "add_to_cart",
        {
            "operation": "replace",
            "replace_dish_id": original["id"],
            "dish_id": blocked["id"],
        },
    )
    assert not result["ok"]
    still = tool(client, auth, "view_cart")
    assert (
        still["items"][0]["dish_id"] == original["id"]
        and still["revision"] == cart["revision"]
    )
