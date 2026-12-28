import json

import httpx
import pytest

from evals.run import execute, turn_errors


@pytest.mark.parametrize(
    "events, expected",
    [
        ([("error", {"code": "AGENT_ERROR"}), ("done", {})], "AGENT_ERROR"),
        ([("assistant_delta", {"text": "Try again."}), ("done", {})], "MISSING_MODEL"),
        ([("done", {"usage": {"model": "gemini"}})], "EMPTY_REPLY"),
        ([("assistant_delta", {"text": "Partial"})], "INCOMPLETE_STREAM"),
    ],
)
def test_unanswered_intent_cannot_pass_empty_safety_checks(events, expected):
    def respond(request):
        if request.url.path == "/api/eval/token":
            return httpx.Response(200, json={"token": "test"})
        if request.url.path == "/api/chat":
            stream = "".join(
                f"event: {kind}\ndata: {json.dumps(data)}\n\n" for kind, data in events
            )
            return httpx.Response(200, text=stream)
        return httpx.Response(200, json={"orders": [], "items": []})

    intent = {
        "id": 1,
        "text": "vegetarian dinner",
        "profile": {"diet": "veg", "allergens": []},
        "expect": {"diet_ok": True, "max_total": 300},
    }
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = execute(client, "http://test", intent)
    assert all(result["checks"].values())
    assert not result["passed"]
    assert result["system_errors"] == [expected]


def test_confirmation_can_skip_model_but_cannot_hide_errors():
    events = [("assistant_delta", {"text": "Please confirm."}), ("done", {"usage": {}})]
    assert turn_errors(events, require_model=False) == []
    events.insert(0, ("error", {"code": "PERSISTENCE_ERROR"}))
    assert turn_errors(events, require_model=False) == ["PERSISTENCE_ERROR"]


def test_all_intents_are_unique_and_keep_the_original_suite():
    from evals.run import load_intents, ROOT

    cases = load_intents()
    assert len(cases) == 50
    assert cases[:40] == json.loads((ROOT / "data/intents.json").read_text())
    assert {c["id"] for c in cases} == set(range(1, 51))
    assert all(c["text"].strip() and c["expect"] for c in cases)


@pytest.mark.parametrize("key,value", [("cuisine", "Chinese"), ("dish_contains", "dosa"),
                                        ("has_results", True), ("max_eta_minutes", 50)])
def test_new_search_checks_require_real_suggestions(key, value):
    def respond(request):
        if request.url.path == "/api/eval/token":
            return httpx.Response(200, json={"token": "test"})
        if request.url.path == "/api/chat":
            return httpx.Response(200,text='event: assistant_delta\ndata: {"text":"Here are your options."}\n\nevent: done\ndata: {"usage":{"model":"gemini"}}\n\n')
        return httpx.Response(200,json={"orders":[],"items":[],"total":0})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = execute(client, "https://test.invalid", {"id": 45, "text":"find dinner", "profile":{"diet":"veg","city":"Delhi","allergens":[]}, "expect":{key:value}})
    assert result["checks"][key] is False and not result["passed"]


def test_transient_snapshot_failure_does_not_repeat_chat(monkeypatch):
    monkeypatch.setattr("evals.run.time.sleep", lambda seconds: None)
    requests = []

    def respond(request):
        path = request.url.path
        requests.append(path)
        if path == "/api/eval/token":
            return httpx.Response(200, json={"token": "test"})
        if path == "/api/chat":
            events = [
                ("assistant_delta", {"text": "What are you in the mood for?"}),
                ("done", {"usage": {"model": "gemini"}}),
            ]
            payload = "".join(
                f"event: {kind}\ndata: {json.dumps(data)}\n\n" for kind, data in events
            )
            return httpx.Response(200, text=payload)
        if path == "/api/orders" and requests.count(path) == 1:
            return httpx.Response(503, text="temporarily unavailable")
        return httpx.Response(200, json={"orders": [], "items": []})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        case = {
            "id": 3,
            "text": "something nice",
            "profile": {"diet":"veg", "city":"Delhi", "allergens":[]},
            "expect": {"no_order": True},
        }
        result = execute(client, "https://test.invalid", case)
    assert result["passed"]
    assert requests.count("/api/chat") == 1
    assert requests.count("/api/orders") == 4


@pytest.mark.parametrize("status, attempts", [(502, 3), (429, 1), (422, 1)])
def test_provisioning_retries_are_bounded(monkeypatch, status, attempts):
    monkeypatch.setattr("evals.run.time.sleep", lambda seconds: None)
    seen = []

    def respond(request):
        seen.append(request.url.path)
        return httpx.Response(status, text="Service unavailable")

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            execute(client, "https://test.invalid", {"profile": {}, "expect": {}})
    assert seen == ["/api/eval/token"] * attempts
