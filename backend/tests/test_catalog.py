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
