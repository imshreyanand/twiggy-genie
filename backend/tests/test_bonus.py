from datetime import timedelta

from app.agent.planner import literal_constraints
from app.api.catalog import meal_period
from app.db import SessionLocal
from app.models import Cart, now
from tests.helpers import tool
from tests.test_agent import send, reply, event


def test_shared_cart(client, fresh):
    host, other = fresh(allergens=["peanut"]), fresh()
    endpoint = "/api/cart/invite"
    assert client.post(endpoint, headers=host).status_code == 409
    results = client.get("/api/restaurants", headers=host).json()["restaurants"]
    dish = results[0]["dishes"][0]
    tool(client, host, "add_to_cart", {"dish_id": dish["id"]})
    quote = tool(client, host, "preview_order")
    invite = client.post(endpoint, headers=host).json()["invite"]
    guest = {"invite": invite}
    menu = client.post("/api/group/menu", json=guest).json()
    assert set(menu) == {"restaurant", "expires_at", "dishes"}
    assert all(
        "peanut" not in d["allergens"] and d["veg_type"] == "veg"
        for d in menu["dishes"]
    )
    assert client.post("/api/group/menu", json={"invite": "x" * 43}).status_code == 410
    pick = {**guest, "dish_id": dish["id"]}
    assert (
        client.post("/api/group/add", json={**pick, "operation": "clear"}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/group/add", json={**pick, "dish_id": results[1]["dishes"][0]["id"]}
        ).status_code
        == 409
    )
    assert client.post("/api/group/add", json=pick).json() == {"ok": True}
    assert not client.get("/api/cart", headers=other).json()["items"]
    assert client.get("/api/cart", headers=host).json()["items"][0]["quantity"] == 2
    assert not tool(
        client, host, "place_order", {"confirmation_id": quote["confirmation_id"]}
    )["ok"]
    client.delete(endpoint, headers=other)
    assert client.post("/api/group/menu", json=guest).status_code == 200
    client.delete(endpoint, headers=host)
    assert client.post("/api/group/add", json=pick).status_code == 410
    new = client.post(endpoint, headers=host).json()
    assert new["invite"] != invite
    with SessionLocal() as db:
        cart = db.get(Cart, client.get("/api/cart", headers=host).json()["cart_id"])
        cart.invite_expires = now() - timedelta(seconds=5)
        db.commit()
    assert (
        client.post("/api/group/menu", json={"invite": new["invite"]}).status_code
        == 410
    )


def test_daily_picks(client, fresh):
    assert [meal_period(h)[0] for h in (8, 13, 17, 21, 1)] == [
        "Breakfast",
        "Lunch",
        "Evening snacks",
        "Dinner",
        "Late-night bites",
    ]
    d = client.get("/api/suggestions/now", headers=fresh(allergens=["peanut"])).json()[
        "dishes"
    ]
    assert 0 < len(d) <= 3
    assert all(
        x["eligible"] and x["veg_type"] == "veg" and "peanut" not in x["allergens"]
        for x in d
    )


def test_hinglish_turns(client, fresh):
    c = literal_constraints(
        "Kuch veg dikhao 350 ke andar, bina moongfali, kam teekha, 40 min mein"
    )
    assert c["max_total"] == 350 and c["max_eta_minutes"] == 40
    assert (
        c["diet"] == "veg"
        and c["exclude_allergens"] == ["peanut"]
        and c["max_spice_level"] == 2
    )
    assert (
        literal_constraints("३०० रुपये के अंदर बिना मूंगफली पनीर दिखाओ")["max_total"] == 300
    )
    auth = fresh()
    turn = send(client, auth, "Veg khana dikhao 500 ke andar")
    assert "kaunsa" in reply(turn)
    assert event(turn, "recommendations")
    cid = event(turn, "conversation")["conversation_id"]
    assert not event(send(client, auth, "haan", cid), "order_placed")


def test_guest_link_does_not_survive_a_new_cart(client, fresh):
    host = fresh()
    dish = client.get("/api/restaurants", headers=host).json()["restaurants"][0][
        "dishes"
    ][0]
    path = "/api/cart/invite"
    item = {"dish_id": dish["id"]}
    tool(client, host, "add_to_cart", item)
    a = client.post(path, headers=host).json()["invite"]
    b = client.post(path, headers=host).json()["invite"]
    assert client.post("/api/group/add", json={**item, "invite": a}).status_code == 410
    tool(client, host, "add_to_cart", {"operation": "clear"})
    tool(client, host, "add_to_cart", item)
    assert client.post("/api/group/add", json={**item, "invite": b}).status_code == 410
    assert client.get("/api/cart", headers=host).json()["items"][0]["quantity"] == 1


def test_host_budget_applies_to_guests(client, fresh):
    host = fresh()
    dish = client.get("/api/restaurants", headers=host).json()["restaurants"][0][
        "dishes"
    ][0]
    tool(
        client, host, "add_to_cart", {"dish_id": dish["id"], "max_total": dish["price"]}
    )
    invite = client.post("/api/cart/invite", headers=host).json()["invite"]
    menu = client.post("/api/group/menu", json={"invite": invite}).json()
    assert menu["dishes"] == []
    res = client.post("/api/group/add", json={"invite": invite, "dish_id": dish["id"]})
    assert res.status_code == 409
    assert client.get("/api/cart", headers=host).json()["total"] == dish["price"]
