import json
import httpx
import pytest
from app.main import app


def send(
    client,
    headers,
    message=None,
    cid=None,
    action=None,
    dish_id=None,
    *,
    expected_error=None,
):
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
    errors = [v["code"] for k, v in events if k == "error"]
    assert errors == ([expected_error] if expected_error else []), events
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


def test_chat_group_approval_and_status_do_not_replan(client, fresh, monkeypatch):
    host = fresh()
    dish = client.get("/api/restaurants", headers=host).json()["restaurants"][0]["dishes"][0]
    first = send(client, host, action="add", dish_id=dish["id"])
    cid = event(first, "conversation")["conversation_id"]
    invite = client.post("/api/cart/invite", headers=host).json()["invite"]
    assert client.post("/api/group/add", json={"invite": invite, "dish_id": dish["id"]}).is_success
    preview = event(send(client, host, cid=cid, action="review"), "order_preview")

    async def unexpected_plan(*args):
        raise AssertionError("a direct order command must not replan the cart")

    monkeypatch.setattr("app.agent.graph.plan", unexpected_plan)
    assert not event(send(client, host, "Yes, but wait.", cid), "order_placed")
    placed = event(send(client, host, "Yes, place it.", cid), "order_placed")
    assert placed["total"] == preview["total"] == 2 * dish["price"]
    for message in ("Track my order.", "Cancel my order."):
        status = event(send(client, host, message, cid), "order_status")
        assert status["order_id"] == placed["order_id"]
    assert status["status"] == "CANCELLED"


@pytest.mark.parametrize("provider", ["demo", "gemini"])
def test_clarification_and_high_value_approval(client, fresh, provider, request):
    a = fresh(city="Pune", budget=400)
    e = send(client, a, "make it two")
    assert "which dish" in reply(e).lower()
    cid = event(e, "conversation")["conversation_id"]
    if provider == "gemini":
        # Simulate the model misreading an explicit order as a single-serving search.
        request.getfixturevalue("gemini_args").update(
            query="paneer biryanis", quantity=1
        )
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
    assert p["items"][0]["quantity"] == 10 and p["total"] > 2000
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


@pytest.fixture
def gemini_args(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    from google import genai
    from app.config import settings

    args = {"action": "search"}

    cfg = settings()
    monkeypatch.setattr(cfg, "google_api_key", "mock-provider-key")

    class FakeModels:
        async def generate_content(self, model, contents, config):
            assert "budget" not in json.loads(contents)["profile"]
            assert (
                config.tools[0].function_declarations[0].name
                == "interpret_order_request"
            )
            assert config.tool_config.function_calling_config.mode == "ANY"
            return SimpleNamespace(
                function_calls=[SimpleNamespace(args=args)],
                usage_metadata=SimpleNamespace(
                    prompt_token_count=77, candidates_token_count=11
                ),
            )

    monkeypatch.setattr(
        genai,
        "Client",
        lambda **kwargs: SimpleNamespace(
            aio=nullcontext(SimpleNamespace(models=FakeModels()))
        ),
    )
    return args


def test_vague_meal_clarifies_before_search(client, fresh, gemini_args):
    events = send(client, fresh(city="Delhi"), "something nice")
    assert "?" in reply(events)
    assert not event(events, "recommendations")
    assert not event(events, "order_preview")
    assert all(v["tool"] == "view_cart" for k, v in events if k == "tool_started")


@pytest.mark.parametrize(
    "message, model_query, expected_query",
    [
        ("vegetarian under ₹300, no peanuts", None, None),
        ("Find vegetarian paneer tikka under ₹300.", None, "paneer tikka"),
        ("Find vegetarian paneer tikka under ₹300.", "tikka", "paneer tikka"),
        (
            "Find vegetarian paneer tikka under ₹300, no peanuts",
            "veg tikka",
            "paneer tikka",
        ),
        ("Find vegetarian PANEER TIKKA under ₹300.", "paneer", "paneer tikka"),
        (
            "Find vegetarian paneer tikka salad under ₹300.",
            "paneer tikka salad",
            "paneer tikka salad",
        ),
        ("Find vegetarian masala dosa under ₹300.", "dosa", "masala dosa"),
        ("Find vegetarian dinner without paneer under ₹300.", None, None),
        ("Find vegetarian paneer or dosa under ₹300.", None, None),
        ("Find vegetarian paneer from Cafe 12 under ₹300.", "Cafe 12", "Cafe 12"),
    ],
)
async def test_gemini_function_call_adapter(
    gemini_args, message, model_query, expected_query
):
    from app.agent.planner import plan

    gemini_args["query"] = model_query
    intent, usage = await plan(
        message,
        {"items": []},
        {"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 500},
        {},
    )
    assert intent.query == expected_query
    assert intent.max_total == 300 and intent.diet == "veg"
    assert intent.exclude_allergens == (["peanut"] if "no peanuts" in message else [])
    assert usage["input_tokens"] == 77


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
