from typing import Annotated
from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.orm import Session
from ..db import db_session
from ..errors import DomainError
from ..schemas import CityChange, ProfileInput, ProfileUpdate
from ..auth.service import (
    bearer_from_header,
    resolve_user,
    create_eval_user,
    profile_view,
    update_profile,
    switch_city,
)

router = APIRouter(prefix="/api")
_eval_windows = defaultdict(deque)
_eval_lock = Lock()


def token_dependency(authorization: Annotated[str | None, Header()] = None):
    return bearer_from_header(authorization)


def user_dependency(token: Annotated[str, Depends(token_dependency)]):
    return resolve_user(token)


DB = Annotated[Session, Depends(db_session)]
UserID = Annotated[str, Depends(user_dependency)]
Token = Annotated[str, Depends(token_dependency)]


@router.post("/eval/token")
def issue_token(body: ProfileInput, db: DB, request: Request):
    # Permit full organizer eval batches while bounding rapid unauthenticated provisioning.
    moment = monotonic()
    address = request.client.host if request.client else "unknown"
    with _eval_lock:
        window = _eval_windows[address]
        while window and moment - window[0] > 60:
            window.popleft()
        if len(window) >= 300:
            raise DomainError(
                "RATE_LIMIT", "Too many evaluator requests. Try again shortly.", 429
            )
        window.append(moment)
        if len(_eval_windows) > 1000:
            for key in list(_eval_windows):
                if not _eval_windows[key] or moment - _eval_windows[key][-1] > 60:
                    del _eval_windows[key]
    return {"token": create_eval_user(db, body)}


@router.get("/profile")
def profile(db: DB, user_id: UserID):
    return profile_view(db, user_id)


@router.put("/profile")
def change_profile(body: ProfileUpdate, db: DB, user_id: UserID):
    return update_profile(db, user_id, body)


@router.patch("/profile/city")
def change_delivery_city(body: CityChange, db: DB, user_id: UserID):
    return switch_city(db, user_id, body)
