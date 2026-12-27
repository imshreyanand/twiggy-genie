def test_catalog_filters_and_menu(client, fresh):
    auth = fresh(diet="veg", allergens=["peanut"])
    r = client.get(
        "/api/restaurants",
        headers=auth,
        params={"max_price": 300, "max_eta_minutes": 30, "min_spice_level": 3},
    )
    assert r.status_code == 200, r.text
    restaurants = r.json()["restaurants"]
    assert restaurants
    for restaurant in restaurants:
        assert restaurant["city"] == "Bengaluru" and restaurant["is_open"]
        for dish in restaurant["dishes"]:
            assert dish["veg_type"] == "veg" and "peanut" not in dish["allergens"]
            assert (
                dish["price"] <= 300
                and dish["eta_minutes"] <= 30
                and dish["spice_level"] >= 3
            )
    menu = client.get("/api/restaurants/R001/menu", headers=auth).json()
    assert len(menu["dishes"]) == 25 and menu["dishes"][0]["id"] == "D0001"
    assert client.get("/api/restaurants/invalid/menu", headers=auth).status_code == 404


def test_mcp_auth_and_discovery(client, fresh):
    headers = fresh()
    headers.update({"Accept": "application/json, text/event-stream"})
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    assert (
        client.post(
            "/mcp", json=body, headers={"Accept": headers["Accept"]}
        ).status_code
        == 401
    )
    result = client.post("/mcp", headers=headers, json=body)
    assert result.status_code == 200, result.text
    names = {t["name"] for t in result.json()["result"]["tools"]}
    assert {"search_restaurants", "get_menu"} <= names
    result = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "get_menu", "arguments": {"restaurant_id": "R001"}},
        },
    )
    assert "structuredContent" in result.json()["result"], result.json()
    payload = result.json()["result"]["structuredContent"]
    assert payload["restaurant"]["id"] == "R001"

def test_search_filters_match_catalog_and_travel_time(client, fresh):
    from app.db import SessionLocal
    from app.models import Restaurant
    from app.auth.service import get_profile
    from app.commerce.policy import eta

    auth = fresh(diet="nonveg", allergens=["peanut"])
    def discover(**kwargs):
        return client.get("/api/restaurants", headers=auth, params=kwargs)

    restaurants = discover(cuisine="south indian", query="dosa", veg_only=True,
                           min_price=90, max_price=450, min_rating=3,
                           max_eta_minutes=65).json()["restaurants"]
    assert restaurants
    uid = client.get("/api/profile", headers=auth).json()["user_id"]
    with SessionLocal() as db:
        profile = get_profile(db, uid)
        for place in restaurants:
            assert place["city"] == profile.city and place["is_open"]
            assert place["cuisine"] == "South Indian" and place["rating"] >= 3
            r = db.get(Restaurant, place["id"])
            for d in place["dishes"]:
                assert "dosa" in d["name"].lower()
                assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
                assert 90 <= d["price"] <= 450
                assert d["eta_minutes"] == eta(r, profile, d["prep_minutes"]) <= 65
    assert discover(min_price=400, max_price=150).status_code == 422
    assert discover(min_rating=5.1).status_code == 422
    assert not discover(cuisine="%").json()["restaurants"]
    assert not discover(max_eta_minutes=1).json()["restaurants"]


def test_city_switch_preserves_preferences_and_requires_cart_consent(client, fresh):
    from tests.helpers import tool

    auth = fresh(diet="veg", allergens=["peanut"], budget=700)
    before = client.get("/api/profile", headers=auth).json()
    dish = client.get("/api/restaurants", headers=auth).json()["restaurants"][0]["dishes"][0]
    cart = tool(client, auth, "add_to_cart", {"dish_id": dish["id"]})
    share = client.post("/api/cart/invite", headers=auth).json()
    path = "/api/profile/city"
    change = {"city": "Mumbai", "profile_revision": before["profile_revision"]}
    assert client.patch(path, headers=auth, json={**change, "city": "unknown"}).status_code == 422
    assert client.patch(path, headers=auth, json=change).status_code == 409
    assert client.get("/api/profile", headers=auth).json()["city"] == before["city"]
    assert client.get("/api/cart", headers=auth).json()["items"]
    stale = {**change, "clear_cart_revision":cart["revision"]}
    assert client.post("/api/group/add", json={"invite":share["invite"],"dish_id":dish["id"]}).is_success
    assert client.patch(path, headers=auth, json=stale).status_code == 409
    revision = client.get("/api/cart", headers=auth).json()["revision"]
    result = client.patch(path, headers=auth, json={**change,"clear_cart_revision":revision})
    assert result.is_success, result.text
    after = client.get("/api/profile", headers=auth).json()
    assert after["city"] == "Mumbai" and "Mumbai" in after["address"]
    assert after["latitude"] != before["latitude"]
    assert all(after[key] == before[key] for key in ("diet", "allergens", "budget"))
    assert client.get("/api/cart", headers=auth).json()["items"] == []
    assert client.post("/api/group/menu", json={"invite":share["invite"]}).status_code == 410
    venues = client.get("/api/restaurants", headers=auth).json()["restaurants"]
    assert venues and all(v["city"] == "Mumbai" for v in venues)
    assert client.patch(path, headers=auth, json={**change, "city":"Pune"}).status_code == 409


def test_closing_restaurant_after_preview_blocks_checkout(client, fresh):
    from app.db import SessionLocal
    from app.models import Restaurant
    from tests.helpers import tool

    headers = fresh()
    venue = client.get("/api/restaurants", headers=headers).json()["restaurants"][0]
    dish = venue["dishes"][0]
    assert tool(client, headers, "add_to_cart", {"dish_id": dish["id"]})["ok"]
    ticket = tool(client, headers, "preview_order")["confirmation_id"]
    with SessionLocal() as db:
        restaurant = db.get(Restaurant, venue["id"])
        restaurant.is_open = False
        db.commit()
        try:
            visible = client.get("/api/restaurants", headers=headers, params={"query":venue["name"]})
            assert all(r["id"] != venue["id"] for r in visible.json()["restaurants"])
            result = tool(client, headers, "place_order", {"confirmation_id": ticket})
            assert result["error"]["code"] == "RESTAURANT_CLOSED"
            assert not client.get("/api/orders", headers=headers).json()["orders"]
        finally:
            restaurant.is_open = True
            db.commit()
