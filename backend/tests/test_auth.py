from fastapi.testclient import TestClient
from app.main import app

def test_register_creates_user():
    response = TestClient(app).post("/api/auth/register", json={"name": "Test User", "email": "test@example.com", "password": "secret123"})
    assert response.status_code == 201