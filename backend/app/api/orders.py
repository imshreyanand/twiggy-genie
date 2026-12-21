import asyncio
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from .accounts import DB, UserID
from ..db import SessionLocal
from ..commerce.orders import history, track, cancel
from .chat import event_line

router = APIRouter(prefix="/api")


@router.get("/orders")
def orders(db: DB, user_id: UserID):
    return history(db, user_id)


@router.get("/orders/events")
async def orders_events(request: Request, user_id: UserID):
    def snapshot():
        with SessionLocal() as db:
            return history(db, user_id)["orders"]

    async def stream():
        seen = {}
        while not await request.is_disconnected():
            orders = await asyncio.to_thread(snapshot)
            for order in orders:
                if seen.get(order["order_id"]) != order["status"]:
                    seen[order["order_id"]] = order["status"]
                    yield event_line("order_status", order)
            yield ": keep-alive\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/orders/{order_id}")
def order(order_id: str, db: DB, user_id: UserID):
    return track(db, user_id, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, db: DB, user_id: UserID):
    return cancel(db, user_id, order_id)
