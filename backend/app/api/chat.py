import asyncio
import json
from datetime import timedelta
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, func
from ..auth.service import profile_view
from ..commerce.orders import history
from ..commerce.preferences import preferences
from ..db import SessionLocal
from ..errors import DomainError
from ..models import Conversation, ChatMessage, now, utc, uid
from ..mcp.client import connect
from ..agent.hinglish import is_hinglish, local_reply
from ..agent.graph import graph, safe
from .accounts import DB, UserID, Token

router = APIRouter(prefix="/api")


class ChatInput(BaseModel):
    language: Literal["en", "hi"] | None = None
    conversation_id: str | None = None
    message: str = Field(default="", max_length=2500)
    action: Literal["review", "confirm", "decline", "add"] | None = None
    dish_id: str | None = None

    @model_validator(mode="after")
    def content(self):
        if not self.action and not self.message.strip():
            raise ValueError("Enter a message")
        if self.action == "add" and not self.dish_id:
            raise ValueError("Select a dish")
        return self


def find_conversation(db, user_id, conversation_id, lock=False):
    try:
        conversation_id = str(UUID(conversation_id))
    except (TypeError, ValueError):
        raise DomainError("NOT_FOUND", "Conversation not found.", 404) from None
    q = select(Conversation).where(
        Conversation.id == conversation_id, Conversation.user_id == user_id
    )
    c = db.scalar(q.with_for_update() if lock else q)
    if not c:
        raise DomainError("NOT_FOUND", "Conversation not found.", 404)
    return c


def conversation_view(c):
    pending = c.agent_state.get("pending")
    return {
        "id": c.id,
        "title": c.title,
        "updated_at": utc(c.updated_at).isoformat(),
        "preview": safe(pending) if pending else None,
    }


def create(db, user_id):
    c = Conversation(user_id=user_id, title="New conversation", agent_state={})
    db.add(c)
    db.commit()
    return c


@router.get("/conversations")
def conversations(db: DB, user_id: UserID):
    rows = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    ).all()
    return {"conversations": [conversation_view(c) for c in rows]}


@router.post("/conversations")
def new_conversation(db: DB, user_id: UserID):
    return conversation_view(create(db, user_id))


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, db: DB, user_id: UserID):
    c = find_conversation(db, user_id, conversation_id)
    msgs = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == c.id)
        .order_by(ChatMessage.sequence)
    ).all()
    return {
        **conversation_view(c),
        "messages": [
            {"role": m.role, "text": m.content, "event": m.structured_payload}
            for m in msgs
        ],
    }


@router.get("/preferences")
def preferred(db: DB, user_id: UserID):
    return preferences(db, user_id)


def append_message(db, c, role, content=None, event=None):
    sequence = (
        db.scalar(
            select(func.coalesce(func.max(ChatMessage.sequence), 0)).where(
                ChatMessage.conversation_id == c.id
            )
        )
        + 1
    )
    db.add(
        ChatMessage(
            conversation_id=c.id,
            sequence=sequence,
            role=role,
            content=content,
            structured_payload=event,
        )
    )
    db.flush()


def reserve_turn(user_id, body):
    with SessionLocal() as db:
        c = (
            find_conversation(db, user_id, body.conversation_id, True)
            if body.conversation_id
            else create(db, user_id)
        )
        if (
            c.active_turn
            and c.turn_started_at
            and utc(c.turn_started_at) > now() - timedelta(minutes=3)
        ):
            raise DomainError(
                "TURN_IN_PROGRESS", "Another message is still being processed.", 409
            )
        turn_id = uid()
        c.active_turn = turn_id
        c.turn_started_at = now()
        if c.title == "New conversation" and body.message.strip():
            c.title = body.message.strip()[:55]
        message = (
            body.message.strip()
            or {
                "review": "Review order",
                "confirm": "Confirm order",
                "decline": "Cancel review",
                "add": f"Add {body.dish_id}",
            }[body.action]
        )
        append_message(db, c, "user", message)
        data = (c.id, turn_id, dict(c.agent_state), message)
        db.commit()
        return data


def finish_turn(user_id, cid, turn_id, state, reply, events):
    with SessionLocal() as db:
        c = find_conversation(db, user_id, cid, True)
        if c.active_turn != turn_id:
            return
        c.agent_state = state
        c.state_revision += 1
        c.active_turn = None
        c.turn_started_at = None
        for event in events:
            append_message(db, c, "event", event=event)
        append_message(db, c, "assistant", reply)
        db.commit()


def event_line(kind, data):
    return (
        f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
    )


@router.post("/chat")
async def chat(body: ChatInput, request: Request, user_id: UserID, token: Token):
    cid, turn_id, context, message = reserve_turn(user_id, body)
    events = []
    queue = asyncio.Queue()

    async def emit(kind, data):
        event = {"type": kind, "data": data}
        if kind not in {"assistant_delta", "done", "conversation", "error"}:
            events.append(event)
        await queue.put((kind, data))

    async def producer():
        reply = "Something went wrong. Please try again."
        usage = {}
        count = 0
        try:
            await emit("conversation", {"conversation_id": cid})
            with SessionLocal() as db:
                profile = profile_view(db, user_id)
                orders = history(db, user_id)["orders"]
                preferred_dishes = preferences(db, user_id)["dishes"]
            if not profile["complete"]:
                raise DomainError(
                    "PROFILE_REQUIRED", "Complete your profile first.", 409
                )
            async with asyncio.timeout(90):
                async with connect(
                    token, transport=getattr(request.app.state, "mcp_transport", None)
                ) as session:
                    result = await graph.ainvoke(
                        {
                            "message": message,
                            "action": body.action,
                            "selected_dish_id": body.dish_id,
                            "context": context,
                            "profile": profile,
                            "session": session,
                            "emit": emit,
                            "tools": 0,
                            "order_candidates": orders,
                            "preference_dishes": preferred_dishes,
                        }
                    )
                reply = result["reply"]
                if body.language == "hi" or (
                    body.language is None and is_hinglish(message)
                ):
                    reply = local_reply(reply)
                context.update(result["context"])
                usage = result.get("usage", {})
                count = result.get("tools", 0)
        except DomainError as error:
            reply = error.message
            await emit("error", error.envelope()["error"])
        except asyncio.TimeoutError:
            reply = "Genie timed out. Your cart and orders can be refreshed before retrying."
            await emit("error", {"code": "TIMEOUT", "message": reply})
        except Exception:
            import logging

            logging.getLogger(__name__).exception("Agent turn failed")
            reply = "Genie could not complete that request. Please refresh your cart and try again."
            await emit("error", {"code": "AGENT_ERROR", "message": reply})
        finally:
            try:
                finish_turn(user_id, cid, turn_id, context, reply, events)
            except Exception:
                import logging

                logging.getLogger(__name__).exception("Conversation persistence failed")
                await emit(
                    "error",
                    {
                        "code": "PERSISTENCE_ERROR",
                        "message": "Conversation could not be saved.",
                    },
                )
            for i in range(0, len(reply), 24):
                await emit("assistant_delta", {"text": reply[i : i + 24]})
            await emit(
                "done", {"conversation_id": cid, "tool_calls": count, "usage": usage}
            )
            await queue.put(None)

    task = asyncio.create_task(producer())

    async def stream():
        while True:
            item = await queue.get()
            if item is None:
                break
            yield event_line(*item)
        await task

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
