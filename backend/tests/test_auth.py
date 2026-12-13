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

def make_event(seats=10, price=50000):
    create_admin("boss@example.com", "adminpass")
    response = client.post(
        "/api/events",
        json={**EVENT, "seats_available": seats, "price_paise": price},
        headers=auth_header("boss@example.com", "adminpass"),
    )
    return response.json()["id"]

def book(email, event_id, tickets):
    return client.post(f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=auth_header(email))

def seats_left(event_id):
    register("seats@example.com")
    events = client.get("/api/events", headers=auth_header("seats@example.com")).json()
    return next(e for e in events if e["id"] == event_id)["seats_available"]

def test_user_books_tickets():
    register("buyer1@example.com")
    event_id = make_event(seats=10, price=50000)
    response = book("buyer1@example.com", event_id, 2)
    assert response.status_code == 201
    assert response.json()["total_paise"] == 100000
    assert seats_left(event_id) == 8

def test_booking_requires_login():
    event_id = make_event()
    assert client.post(f"/api/events/{event_id}/book", json={"tickets": 1}).status_code == 401

def test_cannot_book_more_than_available():
    register("buyer2@example.com")
    event_id = make_event(seats=2)
    assert book("buyer2@example.com", event_id, 3).status_code == 409

def test_last_seat_cannot_be_booked_twice():
    register("buyer3@example.com")
    register("buyer4@example.com")
    event_id = make_event(seats=1)
    assert book("buyer3@example.com", event_id, 1).status_code == 201
    assert book("buyer4@example.com", event_id, 1).status_code == 409

def test_booking_rejects_zero_tickets():
    register("buyer5@example.com")
    event_id = make_event()
    assert book("buyer5@example.com", event_id, 0).status_code == 422

def test_booking_unknown_event_returns_404():
    register("buyer6@example.com")
    assert book("buyer6@example.com", 9999, 1).status_code == 404

def test_my_bookings_lists_own_bookings():
    register("buyer7@example.com")
    event_id = make_event()
    book("buyer7@example.com", event_id, 1)
    response = client.get("/api/bookings/me", headers=auth_header("buyer7@example.com"))
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "confirmed"

def test_cancel_returns_seats():
    register("buyer8@example.com")
    event_id = make_event(seats=10)
    booking_id = book("buyer8@example.com", event_id, 2).json()["id"]
    response = client.post(f"/api/bookings/{booking_id}/cancel", headers=auth_header("buyer8@example.com"))
    assert response.status_code == 200
    assert seats_left(event_id) == 10

def test_cannot_cancel_twice():
    register("buyer9@example.com")
    event_id = make_event()
    booking_id = book("buyer9@example.com", event_id, 1).json()["id"]
    client.post(f"/api/bookings/{booking_id}/cancel", headers=auth_header("buyer9@example.com"))
    response = client.post(f"/api/bookings/{booking_id}/cancel", headers=auth_header("buyer9@example.com"))
    assert response.status_code == 409

def test_cannot_cancel_someone_elses_booking():
    register("owner@example.com")
    register("intruder@example.com")
    event_id = make_event()
    booking_id = book("owner@example.com", event_id, 1).json()["id"]
    response = client.post(f"/api/bookings/{booking_id}/cancel", headers=auth_header("intruder@example.com"))
    assert response.status_code == 403

def admin_headers():
    create_admin("boss@example.com", "adminpass")
    return auth_header("boss@example.com", "adminpass")

def test_admin_updates_event():
    event_id = make_event()
    response = client.put(f"/api/events/{event_id}", json={**EVENT, "name": "Renamed Night"}, headers=admin_headers())
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed Night"

def test_user_cannot_update_event():
    register("upd@example.com")
    event_id = make_event()
    response = client.put(f"/api/events/{event_id}", json=EVENT, headers=auth_header("upd@example.com"))
    assert response.status_code == 403

def test_update_unknown_event_returns_404():
    assert client.put("/api/events/9999", json=EVENT, headers=admin_headers()).status_code == 404

def test_admin_deletes_event_without_bookings():
    event_id = make_event()
    assert client.delete(f"/api/events/{event_id}", headers=admin_headers()).status_code == 204
    ids = [e["id"] for e in client.get("/api/events", headers=admin_headers()).json()]
    assert event_id not in ids

def test_cannot_delete_event_with_bookings():
    register("del@example.com")
    event_id = make_event()
    book("del@example.com", event_id, 1)
    assert client.delete(f"/api/events/{event_id}", headers=admin_headers()).status_code == 409

def test_user_cannot_delete_event():
    register("del2@example.com")
    event_id = make_event()
    assert client.delete(f"/api/events/{event_id}", headers=auth_header("del2@example.com")).status_code == 403

def test_admin_adds_seats():
    event_id = make_event(seats=10)
    response = client.post(f"/api/events/{event_id}/add-seats", json={"seats": 5}, headers=admin_headers())
    assert response.status_code == 200
    assert response.json()["seats_available"] == 15

def test_add_seats_rejects_zero():
    event_id = make_event()
    assert client.post(f"/api/events/{event_id}/add-seats", json={"seats": 0}, headers=admin_headers()).status_code == 422

def search(email, **params):
    return client.get("/api/events/search", params=params, headers=auth_header(email))

def test_search_by_name_is_partial_and_case_insensitive():
    register("s1@example.com")
    client.post("/api/events", json={**EVENT, "name": "Zebra Jazz Festival"}, headers=admin_headers())
    names = [e["name"] for e in search("s1@example.com", name="jazz FEST").json()]
    assert "Zebra Jazz Festival" in names

def test_search_by_max_price():
    register("s2@example.com")
    client.post("/api/events", json={**EVENT, "name": "Cheap Show", "price_paise": 100}, headers=admin_headers())
    results = search("s2@example.com", max_price=500).json()
    assert any(e["name"] == "Cheap Show" for e in results)
    assert all(e["price_paise"] <= 500 for e in results)

def test_search_without_match_returns_empty_list():
    register("s3@example.com")
    assert search("s3@example.com", name="zzzznomatch").json() == []

def test_search_requires_login():
    assert client.get("/api/events/search").status_code == 401