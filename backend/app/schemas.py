from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict
from .locations import CITY_CENTROIDS

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
Money = Decimal
CITIES = set(CITY_CENTROIDS)
ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "nuts": "tree_nut",
    "tree nuts": "tree_nut",
    "tree nut": "tree_nut",
    "tree-nut": "tree_nut",
    "eggs": "egg",
    "milk": "dairy",
}


def allergen_name(value: str) -> str:
    value = value.strip().lower()
    return ALLERGEN_ALIASES.get(value, value)


def canonical_city(value: str) -> str:
    match = next(
        (city for city in CITIES if city.lower() == value.strip().lower()), None
    )
    if not match:
        raise ValueError("Select a supported city")
    return match


def paise(amount: Decimal | int | float) -> int:
    value = Decimal(str(amount)) * 100
    if value != value.to_integral_value():
        raise ValueError("Money must have at most two decimal places")
    return int(value)


def rupees(amount: int) -> int | float:
    return amount // 100 if amount % 100 == 0 else amount / 100


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diet: Diet
    allergens: list[Allergen] = Field(default_factory=list)
    city: str
    budget: Decimal = Field(default=Decimal(500), gt=0, le=1000000, decimal_places=2)

    @field_validator("city")
    @classmethod
    def city_supported(cls, value):
        return canonical_city(value)

    @field_validator("allergens", mode="before")
    @classmethod
    def canonical_allergens(cls, values):
        return (
            sorted(set(allergen_name(v) for v in values))
            if isinstance(values, list) and all(isinstance(v, str) for v in values)
            else values
        )


class ProfileUpdate(ProfileInput):
    display_name: str | None = Field(default=None, max_length=100)
    address: str = Field(min_length=1, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    preference_memory_enabled: bool = True

    @model_validator(mode="after")
    def coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Provide both latitude and longitude")
        if not self.address.strip():
            raise ValueError("Enter a delivery address")
        return self


class CityChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: str
    profile_revision: int = Field(ge=0)
    clear_cart_revision: int | None = Field(default=None, ge=0)

    @field_validator("city")
    @classmethod
    def city_supported(cls, value):
        return canonical_city(value)


class SearchInput(BaseModel):
    query: str | None = Field(default=None, max_length=200)
    city: str | None = None
    cuisine: str | None = None
    diet: Diet | None = None
    veg_only: bool | None = None
    jain_friendly: bool | None = None
    exclude_allergens: list[Allergen] = Field(default_factory=list)
    min_spice_level: int | None = Field(default=None, ge=0, le=5)
    max_spice_level: int | None = Field(default=None, ge=0, le=5)
    min_price: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    max_price: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    max_eta_minutes: int | None = Field(default=None, ge=1)
    quantity: int = Field(default=1, ge=1, le=100)
    limit: int = Field(default=10, ge=1, le=25)

    @field_validator("city")
    @classmethod
    def city_supported(cls, value):
        return canonical_city(value) if value is not None else None

    @model_validator(mode="after")
    def validate_ranges(self):
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("Minimum price cannot exceed maximum price")
        if (
            self.min_spice_level is not None
            and self.max_spice_level is not None
            and self.min_spice_level > self.max_spice_level
        ):
            raise ValueError("Minimum spice must not exceed maximum")
        return self


class CartEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish_id: str | None = None
    quantity: int = Field(default=1, ge=1, le=100)
    operation: Literal["add", "set", "remove", "replace", "clear"] = "add"
    replace_dish_id: str | None = None
    max_total: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    diet: Diet | None = None
    exclude_allergens: list[Allergen] = Field(default_factory=list)
    max_eta_minutes: int | None = Field(default=None, ge=1)
    min_spice_level: int | None = Field(default=None, ge=0, le=5)
    max_spice_level: int | None = Field(default=None, ge=0, le=5)

    @model_validator(mode="after")
    def edit_shape(self):
        if self.operation != "clear" and not self.dish_id:
            raise ValueError("dish_id is required")
        if self.operation == "replace" and not self.replace_dish_id:
            raise ValueError("replace_dish_id is required")
        return self


class PreviewInput(BaseModel):
    max_total: Decimal | None = Field(default=None, gt=0, decimal_places=2)


class PlaceInput(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=200)
    high_value_confirmed: bool = False
