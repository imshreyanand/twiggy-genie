import math
from ..models import Dish, Profile, Restaurant
from ..errors import DomainError


def require_profile(profile: Profile):
    if not profile.diet or not profile.city or not profile.delivery_address:
        raise DomainError(
            "PROFILE_REQUIRED", "Complete your delivery and diet profile first.", 409
        )


def allows(dish: Dish, diet: str | None) -> bool:
    if diet == "jain":
        return dish.veg_type == "veg" and dish.jain_friendly
    if diet == "veg":
        return dish.veg_type == "veg"
    if diet == "eggetarian":
        return dish.veg_type in {"veg", "egg"}
    return True


def eligibility(dish, restaurant, profile, restrictions=None):
    constraints = restrictions or {}
    if not restaurant.is_open:
        return ("RESTAURANT_CLOSED", "This restaurant is closed.")
    if restaurant.city != profile.city:
        return ("CITY_MISMATCH", "This restaurant is outside your delivery city.")
    if (
        not allows(dish, profile.diet)
        or not allows(dish, constraints.get("diet"))
        or constraints.get("jain_friendly")
        and not dish.jain_friendly
    ):
        return ("DIET_CONFLICT", "This dish does not meet your dietary restrictions.")
    conflicts = sorted(
        set(dish.allergens)
        & (set(profile.allergens) | set(constraints.get("exclude_allergens", [])))
    )
    if conflicts:
        return ("ALLERGEN_CONFLICT", "This dish contains " + ", ".join(conflicts) + ".")
    if (
        constraints.get("min_spice_level") is not None
        and dish.spice_level < constraints["min_spice_level"]
    ):
        return ("SPICE_CONFLICT", "This dish is below your requested spice level.")
    if (
        constraints.get("max_spice_level") is not None
        and dish.spice_level > constraints["max_spice_level"]
    ):
        return ("SPICE_CONFLICT", "This dish is too spicy for your request.")
    if (
        constraints.get("max_eta_minutes") is not None
        and eta(restaurant, profile, dish.prep_minutes) > constraints["max_eta_minutes"]
    ):
        return ("ETA_CONFLICT", "This dish is outside your delivery time limit.")
    return None


def eta(restaurant: Restaurant, profile: Profile, prep: int) -> int:
    from ..locations import CITY_CENTROIDS

    lat, lng = (
        (profile.latitude, profile.longitude)
        if profile.latitude is not None
        else CITY_CENTROIDS[profile.city]
    )
    a, b, c, d = map(
        math.radians, [restaurant.latitude, restaurant.longitude, lat, lng]
    )
    h = (
        math.sin((c - a) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    )
    km = 6371 * 2 * math.asin(math.sqrt(min(1, h)))
    return prep + math.ceil(km / 22 * 60)
