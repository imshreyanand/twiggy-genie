def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "database": "ready"}
    assert client.get("/openapi.json").status_code == 200
