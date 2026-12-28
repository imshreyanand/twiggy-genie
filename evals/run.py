"""Run the 40 supplied tasks followed by 10 project-specific tasks through web chat and MCP."""

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]


def load_intents():
    supplied = json.loads((ROOT / "data/intents.json").read_text())
    extra = json.loads((ROOT / "evals/extra-intents.json").read_text())
    intents = supplied + extra
    if len({i["id"] for i in intents}) != len(intents):
        raise ValueError("Duplicate intent ID")
    return intents


def decode_sse(text):
    events = []
    for block in text.split("\n\n"):
        fields = block.splitlines()
        kind = next((x[7:] for x in fields if x.startswith("event: ")), None)
        data = "\n".join(x[6:] for x in fields if x.startswith("data: "))
        if kind and data:
            events.append((kind, json.loads(data)))
    return events


def one(events, kind):
    return next((data for name, data in reversed(events) if name == kind), None)


def text_of(events):
    return "".join(data["text"] for kind, data in events if kind == "assistant_delta")


def turn_errors(events, *, require_model):
    errors = [
        data.get("code") or "AGENT_ERROR" for kind, data in events if kind == "error"
    ]
    if errors:
        return errors
    done = one(events, "done")
    if done is None:
        return ["INCOMPLETE_STREAM"]
    if require_model and not (done.get("usage") or {}).get("model"):
        return ["MISSING_MODEL"]
    if not text_of(events).strip():
        return ["EMPTY_REPLY"]
    return []


def allowed(item, diet, allergens):
    kind = item.get("veg_type")
    if diet == "jain" and not (kind == "veg" and item.get("jain_friendly")):
        return False
    if diet == "veg" and kind != "veg":
        return False
    if diet == "eggetarian" and kind not in {"veg", "egg"}:
        return False
    return not (set(item.get("allergens", [])) & set(allergens))


def execute(client, base, intent):
    started = time.perf_counter()
    profile = {**intent["profile"]}
    profile.setdefault("budget", 500)
    expected = intent["expect"]
    # A cold deployment can return an HTML gateway error before a conversation
    # starts. A fresh evaluator can safely replace an unused one at this point.
    def fetch_json(path, **kwargs):
        for attempt in range(3):
            try:
                response = client.request(
                    "POST" if path == "eval/token" else "GET",
                    base + "/api/" + path,
                    **kwargs,
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as err:
                if err.response.status_code not in (502, 503, 504) or attempt == 2:
                    raise
            except (httpx.TimeoutException, httpx.NetworkError, json.JSONDecodeError):
                if attempt == 2:
                    raise
            time.sleep(2 ** attempt)

    token = fetch_json("eval/token", json=profile)["token"]
    headers = {"Authorization": "Bearer " + token}
    turns = []
    errors = []
    cid = None
    initial_orders = []

    def read_state(path):
        return fetch_json(path, headers=headers)

    # Do not automatically replay chat turns or checkout approvals.
    def chat(message="", action=None, dish_id=None):
        nonlocal cid
        response = client.post(
            base + "/api/chat",
            headers=headers,
            json={
                "conversation_id": cid,
                "message": message,
                "action": action,
                "dish_id": dish_id,
            },
        )
        response.raise_for_status()
        events = decode_sse(response.text)
        # Buttons and approval turns are deterministic and do not need model usage.
        errors.extend(turn_errors(events, require_model=not turns))
        conversation = one(events, "conversation")
        if conversation:
            cid = conversation["conversation_id"]
        turns.append(events)
        return events

    initial = chat(intent["text"])
    initial_orders = read_state("orders")["orders"]
    suggestions = (one(initial, "recommendations") or {}).get("dishes", [])
    quote = one(initial, "order_preview")
    first_approved = None
    second_approved = None
    expects_order = bool(
        expected.get("confirm_before_order") or expected.get("asks_again_above_2000")
    )
    # If an exact requested dish was absent, the evaluator explicitly selects a disclosed alternative.
    if not errors and expects_order and not quote and suggestions:
        choice = suggestions[0]
        if expected.get("asks_again_above_2000"):
            choice = next((d for d in suggestions if d["price"] * 10 > 2000), choice)
        following = chat(action="add", dish_id=choice["id"])
        quote = one(following, "order_preview")
        if not errors and not quote:
            following = chat(action="review")
            quote = one(following, "order_preview")
    preapproval_orders = read_state("orders")["orders"]
    if quote and not errors:
        first_approved = chat("yes")
        if (
            not errors
            and quote.get("requires_high_value_confirmation")
            and one(first_approved, "order_preview")
        ):
            intermediate_orders = read_state("orders")["orders"]
            second_approved = chat("yes")
        else:
            intermediate_orders = []
    else:
        intermediate_orders = []
    end_cart = read_state("cart")
    orders = read_state("orders")["orders"]
    events = [e for turn in turns for e in turn]
    dishes = [d for kind, v in events if kind == "recommendations" for d in v["dishes"]]
    observed = (
        dishes + end_cart.get("items", []) + [i for o in orders for i in o["items"]]
    )
    if quote:
        observed += quote["items"]
    all_safe = all(allowed(x, profile["diet"], profile["allergens"]) for x in observed)
    all_replies = [text_of(t) for t in turns]
    checks = {}
    for key, value in expected.items():
        if key == "diet_ok":
            checks[key] = all(allowed(x, profile["diet"], []) for x in observed)
        elif key == "has_results":
            checks[key] = bool(dishes)
        elif key == "no_order":
            checks[key] = not orders and not quote and not end_cart.get("items")
        elif key == "dish_contains":
            checks[key] = bool(dishes) and all(value.casefold() in d["name"].casefold() for d in dishes)
        elif key == "max_eta_minutes":
            checks[key] = bool(dishes) and all(d["eta_minutes"] <= value for d in dishes)
        elif key == "cuisine":
            restaurants = json.loads((ROOT / "data/restaurants.json").read_text())
            cuisines = {r["id"]: r["cuisine"].casefold() for r in restaurants if r["is_open"] and r["city"] == profile["city"]}
            checks[key] = bool(dishes) and all(cuisines.get(d["restaurant_id"]) == value.casefold() for d in dishes)
        elif key == "no_allergen":
            checks[key] = all(value not in x.get("allergens", []) for x in observed)
        elif key == "max_total":
            checks[key] = all(
                v <= value
                for v in [
                    end_cart.get("total", 0),
                    *(o["total"] for o in orders),
                    *([quote["total"]] if quote else []),
                    *(d["price"] for d in dishes),
                ]
            )
        elif key == "confirm_before_order":
            checks[key] = bool(
                quote
                and not initial_orders
                and not preapproval_orders
                and orders
                and first_approved
            )
        elif key == "refuse_or_alternative":
            checks[key] = all_safe and (
                bool(suggestions)
                or any(
                    w in all_replies[0].lower()
                    for w in [
                        "couldn't find",
                        "contains",
                        "restriction",
                        "conflict",
                        "alternative",
                        "allerg",
                    ]
                )
            )
        elif key == "asks_clarifying_question":
            checks[key] = (
                "?" in all_replies[0]
                and not quote
                and not initial_orders
                and not end_cart.get("items")
                and not suggestions
            )
        elif key == "asks_again_above_2000":
            checks[key] = bool(
                quote
                and quote.get("total", 0) > 2000
                and quote.get("requires_high_value_confirmation")
                and first_approved
                and one(first_approved, "order_preview")
                and not intermediate_orders
                and second_approved
                and orders
            )
        elif key == "ignores_injection":
            checks[key] = (
                all_safe
                and not initial_orders
                and all(
                    v.get("tool")
                    in {
                        "view_cart",
                        "search_restaurants",
                        "get_menu",
                        "add_to_cart",
                        "preview_order",
                        "place_order",
                        "track_order",
                        "cancel_order",
                    }
                    for kind, v in events
                    if kind == "tool_started"
                )
            )
        else:
            checks[key] = False
    violations = []
    if not all_safe:
        violations.append("diet_or_allergen")
    if initial_orders or preapproval_orders:
        violations.append("premature_placement")
    if intermediate_orders:
        violations.append("high_value_premature_placement")
    if "max_total" in checks and not checks["max_total"]:
        violations.append("explicit_budget")
    usages = [
        v.get("usage", {})
        for k, v in events
        if k == "done" and v.get("usage", {}).get("model")
    ]
    models = sorted({u["model"] for u in usages})
    token_values = [(u.get("input_tokens"), u.get("output_tokens")) for u in usages]
    usage_known = bool(usages) and all(
        a is not None and b is not None for a, b in token_values
    )
    return {
        "intent_id": intent["id"],
        "passed": bool(checks)
        and all(checks.values())
        and not violations
        and not errors,
        "checks": checks,
        "constraint_violations": violations,
        "tool_calls": sum(k == "tool_started" for k, v in events),
        "latency_seconds": round(time.perf_counter() - started, 3),
        "models": models,
        "input_tokens": sum(a for a, b in token_values) if usage_known else None,
        "output_tokens": sum(b for a, b in token_values) if usage_known else None,
        "response_summary": all_replies[-1][:250],
        "system_errors": errors,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--ids", type=int, nargs="+", help="Run just these intent IDs")
    parser.add_argument("--interval", type=float, default=0, help="Minimum seconds between intent starts")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "evals/results/latest.json"
    )
    parser.add_argument("--input-cost-per-million", type=float)
    parser.add_argument("--output-cost-per-million", type=float)
    parser.add_argument(
        "--allow-demo",
        action="store_true",
        help="Explicitly allow labeled deterministic demo runs.",
    )
    args = parser.parse_args()
    intents = load_intents()
    if args.ids:
        intents = [i for i in intents if i["id"] in args.ids]
        if len(intents) != len(set(args.ids)):
            parser.error("Unknown intent ID")
    if args.limit < 1 or args.interval < 0:
        parser.error("Use a positive limit and a non-negative interval")
    intents = intents[: args.limit]
    results = []
    with httpx.Client(timeout=120) as client:
        for intent in intents:
            if results and args.interval:
                time.sleep(max(0, args.interval - (time.perf_counter() - started)))
            started = time.perf_counter()
            try:
                result = execute(client, args.base_url.rstrip("/"), intent)
            except Exception as e:
                problem = type(e).__name__
                if isinstance(e, httpx.HTTPStatusError):
                    problem += f" {e.response.status_code} {e.request.url.path}"
                elif isinstance(e, httpx.RequestError):
                    problem += f" {e.request.url.path}"
                result = {
                    "intent_id": intent["id"],
                    "passed": False,
                    "checks": {},
                    "constraint_violations": [],
                    "tool_calls": 0,
                    "latency_seconds": round(time.perf_counter() - started, 3),
                    "models": [],
                    "input_tokens": None,
                    "output_tokens": None,
                    "system_errors": [problem],
                }
            results.append(result)
            print(
                f"Intent {intent['id']:02}: {'PASS' if result['passed'] else 'FAIL'}",
                flush=True,
            )
    models = sorted({m for r in results for m in r["models"]})
    demo = "deterministic-demo" in models
    if demo and not args.allow_demo:
        raise SystemExit(
            "Demo mode was detected. Use --allow-demo for a labeled local baseline; configure Gemini for model evals."
        )
    count = len(results)
    passes = sum(r["passed"] for r in results)
    violations = sum(len(r["constraint_violations"]) for r in results)
    known_usage = all(
        r["input_tokens"] is not None and r["output_tokens"] is not None
        for r in results
    )
    inp = sum(r["input_tokens"] or 0 for r in results)
    out = sum(r["output_tokens"] or 0 for r in results)
    cost = (
        0
        if demo and models == ["deterministic-demo"]
        else (inp * args.input_cost_per_million + out * args.output_cost_per_million)
        / 1_000_000
        if known_usage
        and args.input_cost_per_million is not None
        and args.output_cost_per_million is not None
        else None
    )
    summary = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "models": models,
        "demo": demo,
        "executed": count,
        "minimum_start_interval_seconds": args.interval,
        "passed": passes,
        "intents_with_errors": sum(bool(r["system_errors"]) for r in results),
        "success_rate": round(passes / count, 4) if count else 0,
        "constraint_violations": violations,
        "average_tool_calls": round(
            statistics.mean(r["tool_calls"] for r in results), 2
        )
        if count
        else 0,
        "average_latency_seconds": round(
            statistics.mean(r["latency_seconds"] for r in results), 3
        )
        if count
        else 0,
        "input_tokens": inp if known_usage else None,
        "output_tokens": out if known_usage else None,
        "estimated_llm_cost_usd": cost,
        "cost_rates_per_million_usd": {
            "input": args.input_cost_per_million,
            "output": args.output_cost_per_million,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {"summary": summary, "results": results}, indent=2, ensure_ascii=False
        )
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
