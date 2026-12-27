from datetime import timedelta
from functools import lru_cache
from time import monotonic
from uuid import UUID
import httpx
from jose import jwt, JWTError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..config import settings
from ..db import SessionLocal
from ..errors import DomainError
from ..locations import CITY_CENTROIDS
from ..models import User, Profile, Cart, CartItem, now
from ..schemas import CityChange, ProfileInput, ProfileUpdate, paise, rupees

EVAL_ISSUER = "twiggy-genie-eval"
EVAL_AUDIENCE = "twiggy-mcp"


def unauthorized():
    return DomainError("UNAUTHENTICATED", "A valid bearer token is required.", 401)


def require_secret() -> str:
    secret = settings().eval_token_signing_secret
    if len(secret) < 32 or secret.startswith("replace-with"):
        raise DomainError(
            "NOT_CONFIGURED",
            "Set EVAL_TOKEN_SIGNING_SECRET to a random value (32+ characters).",
            503,
        )
    return secret


@lru_cache(maxsize=4)
def _cached_jwks(url: str, window: int):
    response = httpx.get(url + "/auth/v1/.well-known/jwks.json", timeout=8)
    response.raise_for_status()
    return response.json()


def jwks(url: str):
    # Refresh periodically so rotated-out signing keys expire from the cache.
    return _cached_jwks(url, int(monotonic() // 600))


def signing_key(url: str, header: dict):
    kid = header.get("kid")
    if not kid:
        raise unauthorized()
    for _ in range(2):
        for key in jwks(url).get("keys", []):
            if key.get("kid") == kid and key.get("alg", header["alg"]) == header["alg"]:
                return key
        _cached_jwks.cache_clear()
    raise unauthorized()


def token_claims(token: str) -> tuple[str, str]:
    cfg = settings()
    try:
        unverified = jwt.get_unverified_claims(token)
        if unverified.get("iss") == EVAL_ISSUER:
            claims = jwt.decode(
                token,
                require_secret(),
                algorithms=["HS256"],
                audience=EVAL_AUDIENCE,
                issuer=EVAL_ISSUER,
                options={"require_exp": True, "require_sub": True},
            )
            return "evaluator", str(UUID(claims["sub"]))
        if not cfg.supabase_url:
            raise unauthorized()
        issuer = cfg.supabase_url.rstrip("/") + "/auth/v1"
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
        if algorithm == "HS256" and cfg.supabase_jwt_secret:
            key = cfg.supabase_jwt_secret
        elif algorithm in {"RS256", "ES256"}:
            key = signing_key(cfg.supabase_url.rstrip("/"), header)
        else:
            raise unauthorized()
        claims = jwt.decode(
            token,
            key,
            algorithms=[algorithm],
            issuer=issuer,
            audience=cfg.supabase_audience,
            options={"require_exp": True, "require_sub": True, "require_aud": True},
        )
        return "normal", str(UUID(claims["sub"]))
    except DomainError:
        raise
    except (JWTError, ValueError, KeyError, TypeError, httpx.HTTPError):
        raise unauthorized() from None


def bearer_from_header(value: str | None) -> str:
    if not value or not value.lower().startswith("bearer ") or not value[7:].strip():
        raise unauthorized()
    return value[7:].strip()


def create_eval_user(db: Session, profile: ProfileInput) -> str:
    secret = require_secret()
    user = User(user_type="evaluator")
    db.add(user)
    db.flush()
    lat, lng = CITY_CENTROIDS[profile.city]
    db.add_all(
        [
            Profile(
                user_id=user.id,
                diet=profile.diet,
                allergens=profile.allergens,
                city=profile.city,
                delivery_address=f"City centre, {profile.city}",
                latitude=lat,
                longitude=lng,
                location_source="city_centroid",
                default_budget_paise=paise(profile.budget),
            ),
            Cart(user_id=user.id),
        ]
    )
    db.commit()
    return jwt.encode(
        {
            "iss": EVAL_ISSUER,
            "aud": EVAL_AUDIENCE,
            "sub": user.id,
            "iat": now(),
            "exp": now() + timedelta(seconds=settings().eval_token_ttl_seconds),
        },
        secret,
        algorithm="HS256",
    )


def resolve_user(token: str) -> str:
    kind, subject = token_claims(token)
    with SessionLocal() as db:
        if kind == "evaluator":
            user = db.get(User, subject)
            if not user or user.user_type != "evaluator":
                raise unauthorized()
            return user.id
        user = db.scalar(select(User).where(User.auth_subject == subject))
        if user:
            return user.id
        try:
            user = User(auth_subject=subject, user_type="normal")
            db.add(user)
            db.flush()
            db.add_all([Profile(user_id=user.id), Cart(user_id=user.id)])
            db.commit()
            return user.id
        except IntegrityError:
            db.rollback()
            user = db.scalar(select(User).where(User.auth_subject == subject))
            if not user:
                raise
            return user.id


def get_profile(db: Session, user_id: str, lock=False) -> Profile:
    statement = select(Profile).where(Profile.user_id == user_id)
    profile = db.scalar(statement.with_for_update() if lock else statement)
    if not profile:
        raise unauthorized()
    return profile


def profile_view(db: Session, user_id: str) -> dict:
    profile = get_profile(db, user_id)
    user = db.get(User, user_id)
    return {
        "user_id": user_id,
        "display_name": user.display_name,
        "city": profile.city,
        "address": profile.delivery_address,
        "diet": profile.diet,
        "allergens": profile.allergens,
        "budget": rupees(profile.default_budget_paise),
        "latitude": profile.latitude,
        "longitude": profile.longitude,
        "location_source": profile.location_source,
        "preference_memory_enabled": profile.preference_memory_enabled,
        "profile_revision": profile.profile_revision,
        "complete": bool(profile.city and profile.delivery_address and profile.diet),
        "user_type": user.user_type,
    }


def update_profile(db: Session, user_id: str, data: ProfileUpdate):
    profile = get_profile(db, user_id, lock=True)
    # Lock cart after profile consistently with checkout and cart operations.
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
    lat, lng = (
        (data.latitude, data.longitude)
        if data.latitude is not None
        else CITY_CENTROIDS[data.city]
    )
    source = "provided" if data.latitude is not None else "city_centroid"
    updates = {
        "city": data.city,
        "delivery_address": data.address.strip(),
        "diet": data.diet,
        "allergens": data.allergens,
        "default_budget_paise": paise(data.budget),
        "latitude": lat,
        "longitude": lng,
        "location_source": source,
    }
    if any(getattr(profile, k) != v for k, v in updates.items()):
        # Changes in saved restrictions can alter the menu visible to link holders.
        if any(
            getattr(profile, key) != updates[key]
            for key in ("city", "diet", "allergens")
        ):
            if cart:
                cart.invite_digest = cart.invite_expires = None
        profile.profile_revision += 1
    for name, value in updates.items():
        setattr(profile, name, value)
    profile.preference_memory_enabled = data.preference_memory_enabled
    db.get(User, user_id).display_name = data.display_name
    db.commit()
    return profile_view(db, user_id)

def switch_city(db: Session, user_id: str, data: CityChange):
    """Change the destination and invalidate the old cart in one transaction."""
    profile = get_profile(db, user_id, lock=True)
    if profile.city == data.city:
        return profile_view(db, user_id)
    if profile.profile_revision != data.profile_revision:
        raise DomainError("PROFILE_CHANGED", "Your profile changed. Refresh before switching cities.", 409)
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id).with_for_update())
    if cart and cart.restaurant_id:
        if data.clear_cart_revision != cart.revision:
            raise DomainError("CART_CHANGED", "Review the latest cart before switching cities.", 409)
        for item in db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all():
            db.delete(item)
        cart.restaurant_id = None
        cart.request_constraints = {}
        cart.invite_digest = None
        cart.invite_expires = None
        cart.revision += 1
    profile.city = data.city
    profile.delivery_address = f"City centre, {data.city}"
    profile.latitude, profile.longitude = CITY_CENTROIDS[data.city]
    profile.location_source = "city_centroid"
    profile.profile_revision += 1
    db.commit()
    return profile_view(db, user_id)
