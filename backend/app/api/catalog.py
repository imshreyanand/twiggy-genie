from fastapi import APIRouter
from typing import Annotated
from fastapi import Query
from .accounts import DB, UserID
from ..schemas import SearchInput
from ..commerce.catalog import search, menu

router = APIRouter(prefix="/api")


@router.get("/restaurants")
def restaurants(filters: Annotated[SearchInput, Query()], db: DB, user_id: UserID):
    return search(db, user_id, filters)


@router.get("/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str, db: DB, user_id: UserID, include_ineligible: bool = True
):
    return menu(db, user_id, restaurant_id, include_ineligible)
