from app.db import SessionLocal
from app.commerce.seed import seed

if __name__ == "__main__":
    with SessionLocal() as db:
        print(seed(db))
