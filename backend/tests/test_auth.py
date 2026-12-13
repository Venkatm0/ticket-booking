import jwt
from fastapi.testclient import TestClient
from app.main import app, users, SECRET_KEY, create_admin

client = TestClient(app)

def register(email, password="secret123", **extra):
    return client.post("/api/auth/register", json={"name": "Test User", "email": email, "password": password, **extra})

def login(email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})

def auth_header(email, password="secret123"):
    token = login(email, password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

EVENT = {"name": "Rock Night", "venue": "City Hall", "price_paise": 50000, "seats_available": 100}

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
    assert users["hash@example.com"]["password_hash"] != "secret123"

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

def test_create_event_requires_login():
    assert client.post("/api/events", json=EVENT).status_code == 401

def test_user_cannot_create_event():
    register("normal@example.com")
    response = client.post("/api/events", json=EVENT, headers=auth_header("normal@example.com"))
    assert response.status_code == 403

def test_register_ignores_role_field():
    register("sneaky@example.com", role="admin")
    response = client.post("/api/events", json=EVENT, headers=auth_header("sneaky@example.com"))
    assert response.status_code == 403

def test_admin_creates_event():
    create_admin("admin@example.com", "adminpass")
    response = client.post("/api/events", json=EVENT, headers=auth_header("admin@example.com", "adminpass"))
    assert response.status_code == 201
    assert response.json()["name"] == "Rock Night"
    assert "id" in response.json()

def test_logged_in_user_lists_events():
    create_admin("admin2@example.com", "adminpass")
    client.post("/api/events", json=EVENT, headers=auth_header("admin2@example.com", "adminpass"))
    register("viewer@example.com")
    response = client.get("/api/events", headers=auth_header("viewer@example.com"))
    assert response.status_code == 200
    assert any(e["name"] == "Rock Night" for e in response.json())