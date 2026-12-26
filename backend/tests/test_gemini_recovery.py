"""Exercise the real Gemini SDK retry policy without sending any traffic to Google."""

import httpx
import pytest
from google import genai
from app.config import settings
from .test_agent import send, event, reply


@pytest.fixture
def provider(monkeypatch):
    real_client = genai.Client
    monkeypatch.setattr(settings(), "google_api_key", "test-key")

    def install(status_codes, *, action="search"):
        requests = []

        def respond(request):
            requests.append(request)
            code = status_codes[len(requests) - 1]
            if code != 200:
                return httpx.Response(
                    code,
                    json={"error": {"code": code, "message": "private diagnostic"}},
                )
            call = {
                "name": "interpret_order_request",
                "args": {"action": action, "query": "dosa"},
            }
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [{"functionCall": call}],
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 100,
                        "candidatesTokenCount": 10,
                    },
                },
            )

        def client(**kwargs):
            options = kwargs.pop("http_options", genai.types.HttpOptions())
            options.async_client_args = {"transport": httpx.MockTransport(respond)}
            if options.retry_options:
                options.retry_options.initial_delay = 0.001
                options.retry_options.jitter = 0.001
            return real_client(**kwargs, http_options=options)

        monkeypatch.setattr(genai, "Client", client)
        return requests

    return install


def test_transient_failure_recovers_without_repeating_tools(client, fresh, provider):
    requests = provider([503, 200])
    events = send(client, fresh(), "Find vegetarian dosa")
    assert len(requests) == 2
    assert event(events, "recommendations")["dishes"]
    assert [data["tool"] for kind, data in events if kind == "tool_started"] == [
        "view_cart",
        "search_restaurants",
    ]
    assert event(events, "done")["usage"]["input_tokens"] == 100


def test_recovered_order_only_edits_cart_once_and_waits_for_approval(
    client, fresh, provider
):
    requests = provider([503, 200], action="order")
    auth = fresh()
    events = send(client, auth, "Order a dosa")
    assert len(requests) == 2
    assert event(events, "order_preview")["items"][0]["quantity"] == 1
    tools = [data["tool"] for kind, data in events if kind == "tool_started"]
    assert tools.count("add_to_cart") == 1
    assert "place_order" not in tools
    assert not client.get("/api/orders", headers=auth).json()["orders"]


@pytest.mark.parametrize(
    "statuses,code",
    [
        ([503, 503, 503], "MODEL_UNAVAILABLE"),
        ([403], "MODEL_ACCESS"),
        ([429], "MODEL_LIMIT"),
    ],
)
def test_provider_error_stops_before_order_and_releases_turn(
    client, fresh, provider, statuses, code
):
    requests = provider(statuses)
    auth = fresh()
    events = send(client, auth, "Order a dosa", expected_error=code)
    assert len(requests) == len(statuses)
    assert "private diagnostic" not in str(events)
    assert event(events, "done")["usage"] == {}
    assert not client.get("/api/cart", headers=auth).json()["items"]
    assert not client.get("/api/orders", headers=auth).json()["orders"]
    cid = event(events, "conversation")["conversation_id"]
    review = send(client, auth, cid=cid, action="review")
    assert reply(review) and not event(review, "order_preview")
    assert len(requests) == len(statuses)
