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
