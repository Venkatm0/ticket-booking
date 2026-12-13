import jwt
from fastapi.testclient import TestClient
from app.main import app, users, SECRET_KEY

client = TestClient(app)

def register(email, password="secret123"):
    return client.post("/api/auth/register", json={"name": "Test User", "email": email, "password": password})

def login(email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})

def test_register_creates_user():
    assert register("test@example.com").status_code == 201

def test_register_returns_user_without_password():
    response = register("pw@example.com")
    assert response.json()["email"] == "pw@example.com"
    assert "password" not in response.json()

def test_register_rejects_duplicate_email():
    register("dup@example.com")
    assert register("dup@example.com").status_code == 409

def test_register_stores_hashed_password():
    register("hash@example.com")
    assert users["hash@example.com"] != "secret123"

def test_login_returns_token():
    register("login@example.com")
    response = login("login@example.com", "secret123")
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_login_rejects_wrong_password():
    register("wrong@example.com")
    assert login("wrong@example.com", "wrongpass").status_code == 401

def test_login_token_contains_email():
    register("jwt@example.com")
    token = login("jwt@example.com", "secret123").json()["access_token"]
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    assert payload["sub"] == "jwt@example.com"