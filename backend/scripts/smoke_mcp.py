"""Run the public evaluator-token contract and all eight tools via the official MCP client."""

import asyncio
import os
import httpx
from app.mcp.client import connect, call


async def main():
    base = os.environ.get("TWIGGY_TEST_URL", "http://127.0.0.1:8000").rstrip("/")
    async with httpx.AsyncClient(timeout=30) as http:
        token_response = await http.post(
            base + "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        token_response.raise_for_status()
        token = token_response.json()["token"]
        async with connect(token, base + "/mcp") as session:
            names = {t.name for t in (await session.list_tools()).tools}
            required = {
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            }
            assert required <= names, names
            results = await call(
                session, "search_restaurants", {"max_price": 300, "max_eta_minutes": 30}
            )
            dish = results["restaurants"][0]["dishes"][0]
            menu = await call(
                session, "get_menu", {"restaurant_id": dish["restaurant_id"]}
            )
            assert menu["ok"] and dish["id"] in {d["id"] for d in menu["dishes"]}
            added = await call(
                session,
                "add_to_cart",
                {"dish_id": dish["id"], "quantity": 1, "max_total": 300},
            )
            assert added["ok"] and added["total"] <= 300
            cart = await call(session, "view_cart", {})
            assert cart["items"][0]["dish_id"] == dish["id"]
            preview = await call(session, "preview_order", {})
            assert preview["ok"]
            placed = await call(
                session, "place_order", {"confirmation_id": preview["confirmation_id"]}
            )
            assert placed["ok"], placed
            status = await call(
                session, "track_order", {"order_id": placed["order_id"]}
            )
            assert status["ok"]
            cancelled = await call(
                session, "cancel_order", {"order_id": placed["order_id"]}
            )
            assert cancelled["status"] == "CANCELLED"
            print(
                "PASS: authenticated official MCP SDK client discovered and executed all eight tools."
            )


if __name__ == "__main__":
    asyncio.run(main())
