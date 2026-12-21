import json
from pathlib import Path
from sqlalchemy import select, func
from ..config import ROOT
from ..models import Restaurant, Dish
from ..schemas import paise


def seed(db, directory: Path = ROOT / "data"):
    restaurants = json.loads((directory / "restaurants.json").read_text())
    dishes = json.loads((directory / "dishes.json").read_text())
    if (
        len(restaurants) != 120
        or len(dishes) != 3000
        or len({r["id"] for r in restaurants}) != 120
        or len({d["id"] for d in dishes}) != 3000
    ):
        raise ValueError("Dataset counts or IDs are invalid")
    for row in restaurants:
        value = {**row, "latitude": row["lat"], "longitude": row["lng"]}
        value.pop("lat")
        value.pop("lng")
        db.merge(Restaurant(**value))
    db.flush()
    for row in dishes:
        value = {**row, "price_paise": paise(row["price"])}
        value.pop("price")
        db.merge(Dish(**value))
    db.commit()
    return {
        "restaurants": db.scalar(select(func.count()).select_from(Restaurant)),
        "dishes": db.scalar(select(func.count()).select_from(Dish)),
    }
