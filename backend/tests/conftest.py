import os
import tempfile
from pathlib import Path
import pytest

# Always isolate tests from the configured application database.
_temp = tempfile.TemporaryDirectory(prefix="twiggy-test-")
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", f"sqlite:///{Path(_temp.name) / 'test.sqlite3'}"
)
os.environ["EVAL_TOKEN_SIGNING_SECRET"] = "twiggy-test-signing-secret-is-not-production"
# Keep local model credentials out of the offline regression suite.
os.environ["GOOGLE_API_KEY"] = ""
os.environ["DEMO_AGENT"] = "true"
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"
os.environ["SUPABASE_JWT_SECRET"] = "supabase-test-secret-32-chars-only"


@pytest.fixture(scope="session", autouse=True)
def test_schema():
    from app.db import Base, engine
    from app import models  # noqa: F401 — register database models

    from sqlalchemy import inspect

    if set(inspect(engine).get_table_names()) & set(Base.metadata.tables):
        raise RuntimeError(
            "Use a fresh, disposable TEST_DATABASE_URL; existing app tables were found."
        )
    if engine.dialect.name == "postgresql" and not (engine.url.database or "").endswith(
        "_test"
    ):
        raise RuntimeError("PostgreSQL test database name must end in _test.")
    Base.metadata.create_all(engine)
    from app.commerce.seed import seed
    from app.db import SessionLocal

    with SessionLocal() as db:
        seed(db)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        yield client


@pytest.fixture()
def fresh(client):
    def make(**kwargs):
        profile = {"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 500}
        profile.update(kwargs)
        response = client.post("/api/eval/token", json=profile)
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return make
