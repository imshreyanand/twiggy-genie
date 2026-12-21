import json
import httpx
from app.main import app


def send(client, headers, message=None, cid=None, action=None, dish_id=None):
    # The agent still connects through MCP Streamable HTTP, using the in-process ASGI transport for tests.
    app.state.mcp_transport = httpx.ASGITransport(app=app)
    response = client.post(
        "/api/chat",
        headers=headers,
        json={
            "message": message or "",
            "conversation_id": cid,
            "action": action,
            "dish_id": dish_id,
        },
    )
    assert response.status_code == 200, response.text
    events = []
    for block in response.text.strip().split("\n\n"):
        lines = block.splitlines()
        if len(lines) >= 2 and lines[0].startswith("event:"):
            events.append((lines[0][7:], json.loads(lines[1][6:])))
    assert not [v for k, v in events if k == "error"], events
    return events


def event(events, name):
    return next((v for k, v in events if k == name), None)


def reply(events):
    return "".join(v["text"] for k, v in events if k == "assistant_delta")


def test_conversation_order_and_confirmation(client, fresh):
    a = fresh(allergens=["peanut"])
    b = fresh()
    e = send(
        client,
        a,
        "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
    )
    cid = event(e, "conversation")["conversation_id"]
    p = event(e, "order_preview")
    assert p and p["total"] <= 300 and p["eta_minutes"] <= 30
    assert all(
        i["veg_type"] == "veg" and "peanut" not in i["allergens"] for i in p["items"]
    )
    assert not client.get("/api/orders", headers=a).json()["orders"]
    assert client.get("/api/conversations/" + cid, headers=b).status_code == 404
    e = send(client, a, "yes", cid)
    assert (
        event(e, "order_placed")
        and len(client.get("/api/orders", headers=a).json()["orders"]) == 1
    )
    assert event(send(client, a, "yes", cid), "order_placed") is None
    assert len(client.get("/api/orders", headers=a).json()["orders"]) == 1
    tracked = send(client, a, "where is my order", cid)
    assert event(tracked, "order_status")
    cancelled = send(client, a, "cancel my order", cid)
    assert event(cancelled, "order_status")["status"] == "CANCELLED"


def test_clarification_and_high_value_approval(client, fresh):
    a = fresh(city="Pune", budget=400)
    e = send(client, a, "make it two")
    assert "which dish" in reply(e).lower()
    cid = event(e, "conversation")["conversation_id"]
    e = send(client, a, "order 10 paneer biryanis for the office", cid)
    p = event(e, "order_preview")
    if p is None:
        # The supplied Pune catalog has no paneer biryani. Select a disclosed, compatible alternative.
        alt = next(
            d for d in event(e, "recommendations")["dishes"] if d["price"] * 10 > 2000
        )
        e = send(client, a, cid=cid, action="add", dish_id=alt["id"])
        p = event(e, "order_preview")
    assert p and p["requires_high_value_confirmation"], reply(e)
    first = send(client, a, "yes", cid)
    assert event(first, "order_preview")["stage"] == "second" and not event(
        first, "order_placed"
    )
    assert event(send(client, a, "yes", cid), "order_placed")


def test_stale_quote_and_card_constraints(client, fresh):
    a = fresh()
    e = send(client, a, "vegetarian dinner under 300")
    cid = event(e, "conversation")["conversation_id"]
    dish = event(e, "recommendations")["dishes"][0]
    e = send(client, a, cid=cid, action="add", dish_id=dish["id"])
    assert event(e, "cart_updated")["total"] <= 300
    e = send(client, a, cid=cid, action="review")
    assert event(e, "order_preview")
    client.post("/api/cart/items", headers=a, json={"operation": "clear"})
    e = send(client, a, cid=cid, action="confirm")
    assert "changed or expired" in reply(e) and event(e, "order_placed") is None


async def test_gemini_function_call_adapter(monkeypatch):
    from types import SimpleNamespace
    from google import genai
    from app.config import settings
    from app.agent.planner import plan

    cfg = settings()
    monkeypatch.setattr(cfg, "google_api_key", "mock-provider-key")

    class FakeModels:
        async def generate_content(self, model, contents, config):
            assert (
                config.tools[0].function_declarations[0].name
                == "interpret_order_request"
            )
            assert config.tool_config.function_calling_config.mode == "ANY"
            return SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        args={"action": "search", "max_total": 300, "diet": "veg"}
                    )
                ],
                usage_metadata=SimpleNamespace(
                    prompt_token_count=77, candidates_token_count=11
                ),
            )

    monkeypatch.setattr(
        genai,
        "Client",
        lambda **kwargs: SimpleNamespace(aio=SimpleNamespace(models=FakeModels())),
    )
    intent, usage = await plan(
        "vegetarian under ₹300, no peanuts",
        {"items": []},
        {"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 500},
        {},
    )
    assert (
        intent.max_total == 300
        and intent.exclude_allergens == ["peanut"]
        and usage["input_tokens"] == 77
    )


def test_multi_turn_quantity_and_milder_swap(client, fresh):
    auth = fresh()
    results = client.get(
        "/api/restaurants", headers=auth, params={"min_spice_level": 4}
    ).json()["restaurants"]
    chosen = None
    for restaurant in results:
        menu = client.get(
            "/api/restaurants/" + restaurant["id"] + "/menu", headers=auth
        ).json()["dishes"]
        if any(d["eligible"] and d["spice_level"] <= 2 for d in menu):
            chosen = restaurant["dishes"][0]
            break
    assert chosen
    first = send(client, auth, action="add", dish_id=chosen["id"])
    cid = event(first, "conversation")["conversation_id"]
    assert event(first, "cart_updated")["items"][0]["dish_id"] == chosen["id"]
    second = send(client, auth, "make it two", cid)
    assert event(second, "cart_updated")["items"][0]["quantity"] == 2
    swapped = send(client, auth, "swap it for something less spicy", cid)
    item = event(swapped, "cart_updated")["items"][0]
    assert (
        item["dish_id"] != chosen["id"]
        and item["quantity"] == 2
        and item["spice_level"] <= 2
    )
