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
    # Session poolers can be a region away. Load each table once instead of
    # issuing a round trip for every restaurant and dish on each cold start.
    def upsert(model, rows):
        saved = {entity.id: entity for entity in db.scalars(select(model))}
        for values in rows:
            existing = saved.get(values["id"])
            if existing is None:
                db.add(model(**values))
            else:
                for name, value in values.items():
                    if getattr(existing, name) != value:
                        setattr(existing, name, value)

    restaurant_rows = []
    for row in restaurants:
        value = {**row, "latitude": row["lat"], "longitude": row["lng"]}
        value.pop("lat")
        value.pop("lng")
        restaurant_rows.append(value)
    upsert(Restaurant, restaurant_rows)
    db.flush()
    dish_rows = []
    for row in dishes:
        value = {**row, "price_paise": paise(row["price"])}
        value.pop("price")
        dish_rows.append(value)
    upsert(Dish, dish_rows)
    db.commit()
    return {
        "restaurants": db.scalar(select(func.count()).select_from(Restaurant)),
        "dishes": db.scalar(select(func.count()).select_from(Dish)),
    }
