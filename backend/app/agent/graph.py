"""LangGraph workflow with a deterministic approval gate and MCP-only commerce actions."""

import re
from typing import Any, TypedDict
from datetime import datetime, timezone
from langgraph.graph import StateGraph, START, END
from .planner import Intent, plan, literal_constraints
from ..mcp.client import call
from ..errors import DomainError


class Turn(TypedDict, total=False):
    message: str
    action: str | None
    selected_dish_id: str | None
    context: dict
    profile: dict
    cart: dict
    session: Any
    emit: Any
    intent: Any
    reply: str
    usage: dict
    tools: int
    order_candidates: list
    preference_dishes: list


def safe(data: dict):
    return {k: v for k, v in data.items() if k != "confirmation_id"}


LABELS = {
    "search_restaurants": "Searching restaurants",
    "get_menu": "Checking menu",
    "add_to_cart": "Updating cart",
    "view_cart": "Checking your cart",
    "preview_order": "Preparing order preview",
    "place_order": "Placing approved order",
    "track_order": "Checking order status",
    "cancel_order": "Cancelling order",
}


async def invoke(state: Turn, name: str, args: dict | None = None):
    call_id = str(state.get("tools", 0) + 1)
    state["tools"] = int(call_id)
    await state["emit"](
        "tool_started", {"call_id": call_id, "tool": name, "label": LABELS[name]}
    )
    result = await call(state["session"], name, args or {})
    await state["emit"](
        "tool_finished",
        {
            "call_id": call_id,
            "tool": name,
            "ok": result.get("ok", False),
            "label": LABELS[name],
            "result": safe(result),
        },
    )
    return result


def error_message(result):
    return result.get("error", {}).get(
        "message", "I couldn't complete that request. Please try again."
    )


def affirmative(text):
    return bool(
        re.fullmatch(
            r"(?:haan(?: ji)?|han ji|हाँ|हां|yes(?: please)?"
            r"(?:,? (?:please )?(?:place (?:it|the order|my order)|confirm(?: order)?|go ahead))?|"
            r"yep|yeah|confirm(?: order)?|go ahead|place (?:it|the order)|ok(?:ay)?|i confirm|proceed)[\s.!]*",
            text.lower().strip(),
        )
    )


def negative(text):
    return bool(
        re.fullmatch(
            r"(?:nahi|nahin|नहीं|mat karo|no(?: thanks)?|nope|decline|cancel(?: review)?|don't order|do not order)[\s.!]*",
            text.lower().strip(),
        )
    )


async def interpret(state: Turn):
    cart = await invoke(state, "view_cart")
    if not cart.get("ok"):
        state["reply"] = error_message(cart)
        return state
    state["cart"] = cart
    context = state["context"]
    pending = context.get("pending")
    action = state.get("action")
    message = state["message"]
    if action == "decline" or pending and negative(message):
        context.pop("pending", None)
        state["reply"] = "Review cancelled. Your cart is still available."
        return state
    if action == "confirm" or affirmative(message):
        if not pending:
            state["reply"] = "Please review your cart before confirming an order."
            return state
        if (
            cart["revision"] != pending["revision"]
            or state["profile"]["profile_revision"] != pending["profile_revision"]
            or datetime.fromisoformat(pending["expires_at"])
            <= datetime.now(timezone.utc)
        ):
            context.pop("pending", None)
            state["reply"] = (
                "That preview has changed or expired. Please review the cart again."
            )
            return state
        if pending["requires_high_value_confirmation"] and pending["stage"] != "second":
            pending["stage"] = "second"
            await state["emit"]("order_preview", {**safe(pending), "stage": "second"})
            state["reply"] = (
                f"Your total is ₹{pending['total']:g}, above ₹2,000. Please confirm once more that you want to place this order."
            )
            return state
        # Only this deterministic branch can call place_order.
        result = await invoke(
            state,
            "place_order",
            {
                "confirmation_id": pending["confirmation_id"],
                "high_value_confirmed": pending["stage"] == "second",
            },
        )
        context.pop("pending", None)
        if result.get("ok"):
            context["last_order_id"] = result["order_id"]
            context["constraints"] = {}
            await state["emit"]("order_placed", result)
            state["cart"] = await invoke(state, "view_cart")
            await state["emit"]("cart_updated", state["cart"])
            state["reply"] = (
                f"Your order is placed with {result['restaurant_name']} for ₹{result['total']:g}. You can track it here."
            )
        else:
            state["reply"] = error_message(result)
        return state
    if action == "add":
        state["intent"] = Intent(action="add", dish_id=state.get("selected_dish_id"))
        return state
    if action == "review":
        state["intent"] = Intent(action="review")
        return state
    # Resolve direct status requests without waiting on model latency during
    # the simulator's cancellation window. Keep ID selection in execute().
    if not pending and context.get("last_order_id"):
        command = message.lower().strip().rstrip(".!?")
        if command in {
            "track my order", "track order", "where is my order", "order status"
        }:
            state["intent"] = Intent(action="track")
            return state
        if command in {"cancel my order", "cancel order", "please cancel my order"}:
            state["intent"] = Intent(action="cancel")
            return state
    if pending and re.match(r"^(?:yes|confirm|place it)\b", message.strip(), re.I):
        state["reply"] = "Please confirm the preview with yes, or describe the cart change separately."
        return state
    try:
        intent, usage = await plan(message, cart, state["profile"], context)
    except DomainError as error:
        # Report the error before the MCP task group wraps it in an ExceptionGroup.
        await state["emit"]("error", error.envelope()["error"])
        state["reply"] = error.message
        return state
    state["intent"] = intent
    state["usage"] = usage
    return state


def combine_constraints(state, intent):
    context = state["context"]
    constraints = dict(context.get("constraints", {}))
    explicit = literal_constraints(state["message"])
    for k in (
        "diet",
        "max_total",
        "max_eta_minutes",
        "min_spice_level",
        "max_spice_level",
    ):
        value = getattr(intent, k)
        if value is not None:
            # A provider may only replace a confirmed spending limit when the user explicitly supplies one.
            if (
                k == "max_total"
                and constraints.get(k) is not None
                and not explicit.get("max_total")
            ):
                continue
            constraints[k] = value
    if intent.exclude_allergens:
        constraints["exclude_allergens"] = sorted(
            set(constraints.get("exclude_allergens", []))
            | set(intent.exclude_allergens)
        )
    if (
        intent.max_spice_level is not None
        and constraints.get("min_spice_level", 0) > intent.max_spice_level
    ):
        constraints.pop("min_spice_level", None)
    if (
        intent.min_spice_level is not None
        and constraints.get("max_spice_level", 5) < intent.min_spice_level
    ):
        constraints.pop("max_spice_level", None)
    context["constraints"] = constraints
    return constraints


async def review(state):
    constraints = state["context"].get("constraints", {})
    result = await invoke(
        state,
        "preview_order",
        {"max_total": constraints["max_total"]} if constraints.get("max_total") else {},
    )
    if not result.get("ok"):
        state["context"].pop("pending", None)
        state["reply"] = error_message(result)
        return
    pending = {**result, "stage": "first"}
    state["context"]["pending"] = pending
    await state["emit"]("order_preview", safe(pending))
    state["reply"] = (
        f"Please review your order from {result['restaurant_name']}. The total is ₹{result['total']:g} and estimated delivery is {result['eta_minutes']} minutes. Shall I place it?"
    )
    if result["requires_high_value_confirmation"]:
        state["reply"] += (
            " This order is above ₹2,000, so I will ask you to confirm again."
        )


def choose_target(state, intent):
    items = state["cart"].get("items", [])
    if intent.dish_id:
        return next((i for i in items if i["dish_id"] == intent.dish_id), None)
    if intent.target:
        choices = [i for i in items if intent.target.casefold() in i["name"].casefold()]
        if len(choices) == 1:
            return choices[0]
    return items[0] if len(items) == 1 else None


async def apply_edit(state, arguments, auto_review=False):
    previous = bool(state["context"].pop("pending", None))
    result = await invoke(state, "add_to_cart", arguments)
    if not result.get("ok"):
        state["reply"] = error_message(result)
        return
    state["cart"] = result
    await state["emit"]("cart_updated", result)
    if (previous or auto_review) and result["items"]:
        await review(state)
    else:
        state["reply"] = (
            f"Your cart is updated. Total: ₹{result['total']:g}."
            if result["items"]
            else "Your cart is empty."
        )


def search_args(constraints, intent, query=None):
    args = {
        k: v
        for k, v in constraints.items()
        if k
        in {
            "diet",
            "exclude_allergens",
            "max_eta_minutes",
            "min_spice_level",
            "max_spice_level",
        }
    }
    if constraints.get("max_total"):
        args["max_price"] = constraints["max_total"]
    if intent.quantity:
        args["quantity"] = intent.quantity
    if query is not None:
        args["query"] = query
    elif intent.query:
        args["query"] = intent.query
    if intent.cuisine:
        args["cuisine"] = intent.cuisine
    args["limit"] = 6
    return args


async def execute(state: Turn):
    if state.get("reply"):
        return state
    intent = state["intent"]
    context = state["context"]
    action = intent.action
    if action in {"clarify", "chat"}:
        state["reply"] = intent.question or "What kind of food are you in the mood for?"
        return state
    if action == "review":
        await review(state)
        return state
    if action in {"track", "cancel"}:
        oid = intent.order_id or context.get("last_order_id")
        if not oid:
            active = [
                o
                for o in state.get("order_candidates", [])
                if o["status"] not in {"DELIVERED", "CANCELLED"}
            ]
            if len(active) == 1:
                oid = active[0]["order_id"]
        if not oid:
            state["reply"] = (
                "Which order do you mean? Share its order ID or choose it from Orders."
            )
            return state
        result = await invoke(
            state,
            "track_order" if action == "track" else "cancel_order",
            {"order_id": oid},
        )
        if result.get("ok"):
            await state["emit"]("order_status", result)
            state["reply"] = (
                f"Your order is {result['status'].replace('_', ' ').lower()}."
            )
        else:
            state["reply"] = error_message(result)
        return state
    if action == "view":
        await state["emit"]("cart_updated", state["cart"])
        state["reply"] = f"Your cart total is ₹{state['cart']['total']:g}."
        return state
    if action == "clear":
        await apply_edit(state, {"operation": "clear"})
        context["constraints"] = {}
        return state
    constraints = combine_constraints(state, intent)
    edits = {
        k: v
        for k, v in constraints.items()
        if k
        in {
            "diet",
            "exclude_allergens",
            "max_total",
            "max_eta_minutes",
            "min_spice_level",
            "max_spice_level",
        }
    }
    if action in {"remove", "set", "replace"}:
        target = choose_target(state, intent)
        if not target:
            state["reply"] = "Which dish in your cart would you like to change?"
            return state
        if action in {"remove", "set"}:
            await apply_edit(
                state,
                {
                    "dish_id": target["dish_id"],
                    "operation": action,
                    "quantity": intent.quantity or 1,
                    **edits,
                },
            )
            return state
        menu = await invoke(
            state,
            "get_menu",
            {"restaurant_id": target["restaurant_id"], "include_ineligible": False},
        )
        eligible = [
            d
            for d in menu.get("dishes", [])
            if d["id"] != target["dish_id"]
            and d["eligible"]
            and d["spice_level"] < target["spice_level"]
            and not set(d["allergens"]) & set(edits.get("exclude_allergens", []))
        ]
        if (effective := edits.get("max_spice_level")) is not None:
            eligible = [d for d in eligible if d["spice_level"] <= effective]
        if cap := edits.get("max_total"):
            eligible = [
                d
                for d in eligible
                if state["cart"]["total"]
                - target["subtotal"]
                + d["price"] * target["quantity"]
                <= cap
            ]
        if not eligible:
            state["reply"] = (
                "I couldn't find a compatible milder replacement at this restaurant."
            )
            return state
        chosen = min(
            eligible, key=lambda d: (d["spice_level"], -d["rating"], d["price"])
        )
        await apply_edit(
            state,
            {
                "dish_id": chosen["id"],
                "operation": "replace",
                "replace_dish_id": target["dish_id"],
                "quantity": target["quantity"],
                **edits,
            },
        )
        return state
    if action == "usual":
        dishes = state.get("preference_dishes", [])
        if dishes:
            await state["emit"]("recommendations", {"dishes": dishes})
            state["reply"] = (
                "Here are eligible dishes from your past orders. Which would you like?"
            )
        else:
            state["reply"] = (
                "I don't have a suitable usual order yet. What are you craving?"
            )
        return state
    if action == "add" and intent.dish_id:
        alternative = context.pop("pending_order_alternative", False)
        quantity = intent.quantity or (
            context.pop("suggested_quantity", 1) if alternative else 1
        )
        await apply_edit(
            state,
            {"dish_id": intent.dish_id, "quantity": quantity, **edits},
            auto_review=alternative,
        )
        return state
    context.pop("pending_order_alternative", None)
    context.pop("suggested_quantity", None)
    result = await invoke(state, "search_restaurants", search_args(constraints, intent))
    if not result.get("ok"):
        state["reply"] = error_message(result)
        return state
    dishes = [d for r in result.get("restaurants", []) for d in r["dishes"]][:15]
    if not dishes:
        context.pop("pending", None)
        if intent.query or intent.cuisine:
            args = search_args(constraints, intent, query="")
            args.pop("query", None)
            args.pop("cuisine", None)
            if intent.query and "paneer" in intent.query.casefold():
                args["query"] = "paneer"
            alternate = await invoke(state, "search_restaurants", args)
            alternatives = [
                d for r in alternate.get("restaurants", []) for d in r["dishes"]
            ][:5]
            if alternatives:
                await state["emit"]("recommendations", {"dishes": alternatives})
                if action == "order":
                    context["pending_order_alternative"] = True
                    context["suggested_quantity"] = intent.quantity or 1
            state["reply"] = (
                "I couldn't find that request within your dietary, allergy, budget or delivery constraints. "
                + (
                    "Here are compatible alternatives to consider."
                    if alternatives
                    else "Would you like to try a different dish or cuisine?"
                )
            )
            if alternatives and action == "order" and (intent.quantity or 1) > 1:
                state["reply"] += (
                    f" Choose an alternative for {intent.quantity} servings; I will show its actual total for approval."
                )
        else:
            state["reply"] = (
                "I couldn't find a suitable dish within all your constraints. Would you like to change a flexible preference?"
            )
        return state
    context["recent_dishes"] = dishes[:8]
    await state["emit"]("recommendations", {"dishes": dishes[:6]})
    if action == "order":
        chosen = dishes[0]
        await apply_edit(
            state,
            {"dish_id": chosen["id"], "quantity": intent.quantity or 1, **edits},
            auto_review=True,
        )
    else:
        state["reply"] = (
            "Here are suitable options from the live menu: "
            + ", ".join(
                f"{d['name']} (₹{d['price']:g}, {d['eta_minutes']} min)"
                for d in dishes[:3]
            )
            + ". Which would you like?"
        )
    return state


builder = StateGraph(Turn)
builder.add_node("interpret", interpret)
builder.add_node("execute", execute)
builder.add_edge(START, "interpret")
builder.add_edge("interpret", "execute")
builder.add_edge("execute", END)
graph = builder.compile()
