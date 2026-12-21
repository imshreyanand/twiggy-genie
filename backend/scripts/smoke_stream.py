"""Verify push tracking against a running server using a fresh synthetic order."""

import asyncio
import json
import os
import httpx
from app.mcp.client import connect, call


async def main():
    base = os.environ.get("TWIGGY_TEST_URL", "http://127.0.0.1:8000").rstrip("/")
    async with httpx.AsyncClient(timeout=40) as http:
        result = await http.post(
            base + "/api/eval/token",
            json={"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 500},
        )
        result.raise_for_status()
        token = result.json()["token"]
        headers = {"Authorization": "Bearer " + token}
        async with connect(token, base + "/mcp") as mcp:
            catalog = await call(mcp, "search_restaurants", {"max_price": 300})
            dish = catalog["restaurants"][0]["dishes"][0]
            assert (await call(mcp, "add_to_cart", {"dish_id": dish["id"]}))["ok"]
            quote = await call(mcp, "preview_order", {})
            order = await call(
                mcp, "place_order", {"confirmation_id": quote["confirmation_id"]}
            )
            assert order["ok"]
            order_id = order["order_id"]
            observed = []
            async with asyncio.timeout(35):
                async with http.stream(
                    "GET", base + "/api/orders/events", headers=headers
                ) as stream:
                    stream.raise_for_status()
                    async for line in stream.aiter_lines():
                        if line.startswith("data: "):
                            value = json.loads(line[6:])
                            assert value["order_id"] == order_id
                            observed.append(value["status"])
                            if len(observed) > 1:
                                break
            assert observed[0] == "PLACED" and observed[1] == "ACCEPTED", observed
            cancelled = await call(mcp, "cancel_order", {"order_id": order_id})
            assert cancelled["status"] == "CANCELLED"
            async with http.stream(
                "GET", base + "/api/orders/events", headers=headers
            ) as stream:
                async for line in stream.aiter_lines():
                    if line.startswith("data: "):
                        value = json.loads(line[6:])
                        assert value["status"] == "CANCELLED"
                        break
            print(
                "PASS: SSE delivered PLACED → ACCEPTED, and reconnection returned CANCELLED."
            )


if __name__ == "__main__":
    asyncio.run(main())
