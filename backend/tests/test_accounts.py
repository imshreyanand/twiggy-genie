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


def test_asymmetric_supabase_session_and_invalid_claims(client, monkeypatch):
    """Exercise the hosted project's ES256/JWKS path with an isolated key pair."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from jose import jwk
    from app.auth import service

    private = ec.generate_private_key(ec.SECP256R1())
    public = jwk.construct(private.public_key(), "ES256").to_dict()
    public["kid"] = "active-key"
    monkeypatch.setattr(service, "jwks", lambda url: {"keys": [public]})
    claims = {
        "sub": str(uuid4()),
        "iss": "https://test-project.supabase.co/auth/v1",
        "aud": "authenticated",
        "exp": now() + timedelta(minutes=5),
    }

    def fetch(payload, kid="active-key"):
        signed = jwt.encode(payload, private, algorithm="ES256", headers={"kid": kid})
        return client.get("/api/profile", headers={"Authorization": "Bearer " + signed})

    first = fetch(claims)
    assert first.status_code == 200
    assert first.json()["user_type"] == "normal"
    assert fetch(claims).json()["user_id"] == first.json()["user_id"]
    assert (
        fetch({**claims, "sub": str(uuid4())}).json()["user_id"]
        != first.json()["user_id"]
    )
    assert fetch(claims, kid="unrecognized").status_code == 401
    assert fetch({**claims, "exp": now() - timedelta(minutes=1)}).status_code == 401
    assert (
        fetch(
            {**claims, "iss": "https://other-project.supabase.co/auth/v1"}
        ).status_code
        == 401
    )
    assert fetch({**claims, "aud": "another-app"}).status_code == 401
    assert fetch({k: v for k, v in claims.items() if k != "aud"}).status_code == 401
