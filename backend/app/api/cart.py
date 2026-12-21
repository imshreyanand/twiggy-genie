from fastapi import APIRouter
from .accounts import DB, UserID
from ..schemas import CartEdit
from ..commerce.cart import cart_view, edit_cart

router = APIRouter(prefix="/api")


@router.get("/cart")
def view(db: DB, user_id: UserID):
    return cart_view(db, user_id)


@router.post("/cart/items")
def edit(body: CartEdit, db: DB, user_id: UserID):
    return edit_cart(db, user_id, body)
