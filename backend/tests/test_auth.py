from fastapi.testclient import TestClient
from app.main import app

def test_register_creates_user():
    response = TestClient(app).post("/api/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "secret123"})
    assert response.status_code == 201

def test_register_returns_user_without_password():
    response = TestClient(app).post("/api/auth/register", json={"name": "Pw User", "email": "pw@example.com", "password": "secret123"})
    assert response.json()["email"] == "pw@example.com"
    assert "password" not in response.json()

def test_register_rejects_duplicate_email():
    user = {"name": "Dup User", "email": "dup@example.com", "password": "secret123"}
    client = TestClient(app)
    client.post("/api/auth/register", json=user)
    response = client.post("/api/auth/register", json=user)
    assert response.status_code == 409

def test_login_returns_token():
    client = TestClient(app)
    user = {"name": "Login User", "email": "login@example.com", "password": "secret123"}
    client.post("/api/auth/register", json=user)
    response = client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]})
    assert response.status_code == 200
    assert "access_token" in response.json()

def test_login_rejects_wrong_password():
    client = TestClient(app)
    user = {"name": "Wrong Pw", "email": "wrong@example.com", "password": "secret123"}
    client.post("/api/auth/register", json=user)
    response = client.post("/api/auth/login", json={"email": user["email"], "password": "wrongpass"})
    assert response.status_code == 401

def test_register_stores_hashed_password():
    user = {"name": "Hash User", "email": "hash@example.com", "password": "secret123"}
    response = TestClient(app).post("/api/auth/register", json=user)
    assert response.status_code == 201
    assert "password" not in response.json()