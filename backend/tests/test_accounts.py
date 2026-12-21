from uuid import uuid4
from datetime import timedelta
from jose import jwt
from app.models import now


def test_fresh_and_isolated_profiles(client, fresh):
    a, b = fresh(allergens=["peanut"]), fresh(city="Delhi", diet="jain")
    p = client.get("/api/profile", headers=a).json()
    q = client.get("/api/profile", headers=b).json()
    assert (
        p["user_id"] != q["user_id"]
        and p["allergens"] == ["peanut"]
        and q["city"] == "Delhi"
    )
    assert client.get("/api/profile").status_code == 401
    assert (
        client.get(
            "/api/profile", headers={"Authorization": "Bearer invalid"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/eval/token", json={"city": "London", "diet": "veg", "budget": 500}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/eval/token", json={"city": "Pune", "diet": "veg", "budget": 0}
        ).status_code
        == 422
    )


def test_normal_signed_user_and_update(client):
    subject = str(uuid4())
    token = jwt.encode(
        {
            "sub": subject,
            "iss": "https://test-project.supabase.co/auth/v1",
            "aud": "authenticated",
            "exp": now() + timedelta(minutes=5),
        },
        "supabase-test-secret-32-chars-only",
        algorithm="HS256",
    )
    auth = {"Authorization": "Bearer " + token}
    assert not client.get("/api/profile", headers=auth).json()["complete"]
    listing = client.post(
        "/mcp",
        headers={**auth, "Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert listing.status_code == 200 and len(listing.json()["result"]["tools"]) == 8
    data = {
        "city": "Mumbai",
        "diet": "eggetarian",
        "allergens": ["egg"],
        "budget": 400,
        "address": "Test road",
    }
    p = client.put("/api/profile", headers=auth, json=data)
    assert p.status_code == 200, p.text
    assert p.json()["complete"] and p.json()["diet"] == "eggetarian"
    assert client.get("/api/profile", headers=auth).json()["budget"] == 400
    assert (
        client.put(
            "/api/profile", headers=auth, json={**data, "latitude": 80}
        ).status_code
        == 422
    )
