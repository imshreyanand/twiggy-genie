"""Structured outputs advertised through the MCP SDK's JSON Schema."""

from typing_extensions import TypedDict, NotRequired
from typing import Any


class Error(TypedDict):
    code: str
    message: str
    details: NotRequired[dict[str, Any] | None]


class Result(TypedDict):
    ok: bool
    error: NotRequired[Error | None]


class DishResult(TypedDict):
    id: str
    dish_id: str
    restaurant_id: str
    restaurant_name: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float | int
    prep_minutes: int
    rating: float
    eta_minutes: int
    eligible: bool
    reason: str | None


class RestaurantResult(TypedDict):
    id: str
    restaurant_id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    open_hours: str
    price_band: int
    dishes: NotRequired[list[DishResult] | None]
    matching_dishes: NotRequired[int | None]
    eta_minutes: NotRequired[int | None]


class SearchResult(Result):
    restaurants: NotRequired[list[RestaurantResult] | None]


class MenuResult(Result):
    restaurant: NotRequired[RestaurantResult | None]
    dishes: NotRequired[list[DishResult] | None]


class CartLine(TypedDict):
    dish_id: str
    name: str
    restaurant_id: str
    quantity: int
    unit_price: int | float
    subtotal: int | float
    veg_type: str
    allergens: list[str]
    jain_friendly: bool
    spice_level: int
    eligible: bool
    reason: str | None


class CartResult(Result):
    cart_id: NotRequired[str | None]
    revision: NotRequired[int | None]
    restaurant_id: NotRequired[str | None]
    restaurant_name: NotRequired[str | None]
    items: NotRequired[list[CartLine] | None]
    total: NotRequired[int | float | None]
    total_paise: NotRequired[int | None]
    currency: NotRequired[str | None]
    eta_minutes: NotRequired[int | None]
    eta_is_approximate: NotRequired[bool | None]
    warnings: NotRequired[list[str] | None]
    constraints: NotRequired[dict[str, Any] | None]
    eligible: NotRequired[bool | None]


class PreviewResult(CartResult):
    confirmation_id: NotRequired[str | None]
    expires_at: NotRequired[str | None]
    requires_high_value_confirmation: NotRequired[bool | None]
    profile_revision: NotRequired[int | None]
    address: NotRequired[str | None]
    city: NotRequired[str | None]
    latitude: NotRequired[float | None]
    longitude: NotRequired[float | None]


class OrderLine(TypedDict):
    dish_id: str
    name: str
    quantity: int
    unit_price: float | int
    veg_type: str
    allergens: list[str]
    jain_friendly: bool


class StatusEvent(TypedDict):
    id: int
    status: str
    occurred_at: str


class OrderResult(Result):
    order_id: NotRequired[str | None]
    id: NotRequired[str | None]
    restaurant_id: NotRequired[str | None]
    restaurant_name: NotRequired[str | None]
    status: NotRequired[str | None]
    total: NotRequired[int | float | None]
    currency: NotRequired[str | None]
    eta_minutes: NotRequired[int | None]
    eta_is_approximate: NotRequired[bool | None]
    address: NotRequired[str | None]
    placed_at: NotRequired[str | None]
    cancelled_at: NotRequired[str | None]
    items: NotRequired[list[OrderLine] | None]
    timeline: NotRequired[list[StatusEvent] | None]
