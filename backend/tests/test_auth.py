import itertools
from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import SECRET_KEY, app, create_admin
from app.models import User

client = TestClient(app)
_codes = itertools.count(1)


# ---------- helpers ----------

def future(days=7):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def past(days=1):
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def event_payload(**overrides):
    payload = {
        "code": f"EVT{next(_codes)}",
        "name": "Rock Night",
        "venue": "City Hall",
        "category": "concert",
        "starts_at": future(),
        "price_paise": 50000,
        "seats_available": 100,
    }
    payload.update(overrides)
    return payload


def register(email, password="secret123", **extra):
    return client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": password, **extra},
    )


def login(email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def auth_header(email, password="secret123"):
    token = login(email, password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def admin_headers():
    create_admin("admin@example.com", "adminpass")
    return auth_header("admin@example.com", "adminpass")


def user_headers(email="buyer@example.com"):
    register(email)
    return auth_header(email)


def make_event(**overrides):
    response = client.post("/api/events", json=event_payload(**overrides), headers=admin_headers())
    assert response.status_code == 201, response.text
    return response.json()


def book(email, event_id, tickets):
    return client.post(
        f"/api/events/{event_id}/book", json={"tickets": tickets}, headers=auth_header(email)
    )


def seats_left(event_id):
    events = client.get("/api/events", headers=admin_headers()).json()
    return next(e for e in events if e["id"] == event_id)["seats_available"]


def search(**params):
    return client.get("/api/events/search", params=params, headers=user_headers())


# ---------- register and login ----------

def test_register_creates_user():
    assert register("test@example.com").status_code == 201


def test_register_returns_email_without_password():
    body = register("pw@example.com").json()
    assert body["email"] == "pw@example.com"
    assert "password" not in body


def test_register_rejects_duplicate_email():
    register("dup@example.com")
    assert register("dup@example.com").status_code == 409


def test_register_stores_hashed_password():
    register("hash@example.com")
    with SessionLocal() as db:
        user = db.query(User).filter_by(email="hash@example.com").one()
    assert user.password_hash != "secret123"


def test_login_returns_token():
    register("login@example.com")
    response = login("login@example.com", "secret123")
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_rejects_wrong_password():
    register("wrong@example.com")
    assert login("wrong@example.com", "wrongpass").status_code == 401


def test_login_rejects_unknown_email():
    assert login("nobody@example.com", "secret123").status_code == 401


def test_login_token_contains_email():
    register("jwt@example.com")
    token = login("jwt@example.com", "secret123").json()["access_token"]
    assert jwt.decode(token, SECRET_KEY, algorithms=["HS256"])["sub"] == "jwt@example.com"


def test_me_returns_email_and_role():
    response = client.get("/api/auth/me", headers=admin_headers())
    assert response.json() == {"email": "admin@example.com", "role": "admin"}


def test_me_requires_login():
    assert client.get("/api/auth/me").status_code == 401


# ---------- roles and creating events ----------

def test_create_event_requires_login():
    assert client.post("/api/events", json=event_payload()).status_code == 401


def test_user_cannot_create_event():
    response = client.post("/api/events", json=event_payload(), headers=user_headers())
    assert response.status_code == 403


def test_register_ignores_role_field():
    register("sneaky@example.com", role="admin")
    response = client.post(
        "/api/events", json=event_payload(), headers=auth_header("sneaky@example.com")
    )
    assert response.status_code == 403


def test_admin_creates_event_with_all_fields():
    event = make_event(code="ROCK1", category="concert")
    assert event["code"] == "ROCK1"
    assert event["category"] == "concert"
    assert "id" in event and "starts_at" in event


def test_event_code_must_be_unique():
    make_event(code="DUP1")
    response = client.post("/api/events", json=event_payload(code="DUP1"), headers=admin_headers())
    assert response.status_code == 409


def test_update_cannot_reuse_another_events_code():
    make_event(code="A1")
    second = make_event(code="B1")
    response = client.put(
        f"/api/events/{second['id']}", json=event_payload(code="A1"), headers=admin_headers()
    )
    assert response.status_code == 409


def test_update_can_keep_own_code():
    event = make_event(code="KEEP1")
    response = client.put(
        f"/api/events/{event['id']}",
        json=event_payload(code="KEEP1", name="Renamed Night"),
        headers=admin_headers(),
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed Night"


def test_event_rejects_datetime_without_timezone():
    response = client.post(
        "/api/events", json=event_payload(starts_at="2030-01-01T10:00:00"), headers=admin_headers()
    )
    assert response.status_code == 422


def test_event_rejects_unknown_category():
    response = client.post(
        "/api/events", json=event_payload(category="circus"), headers=admin_headers()
    )
    assert response.status_code == 422


# ---------- list and search ----------

def test_list_requires_login():
    assert client.get("/api/events").status_code == 401


def test_list_shows_only_upcoming_events():
    make_event(name="Future Fest")
    make_event(name="Old Gig", starts_at=past())
    names = [e["name"] for e in client.get("/api/events", headers=user_headers()).json()]
    assert "Future Fest" in names
    assert "Old Gig" not in names


def test_search_by_name_is_partial_and_case_insensitive():
    make_event(name="Zebra Jazz Festival")
    names = [e["name"] for e in search(name="jazz FEST").json()]
    assert names == ["Zebra Jazz Festival"]


def test_search_by_venue():
    make_event(name="A", venue="Blue Room")
    make_event(name="B", venue="Town Hall")
    assert [e["name"] for e in search(venue="blue").json()] == ["A"]


def test_search_by_category():
    make_event(name="Match", category="sports")
    make_event(name="Gig", category="concert")
    assert [e["name"] for e in search(category="sports").json()] == ["Match"]


def test_search_by_price_range():
    make_event(name="Cheap", price_paise=100)
    make_event(name="Pricey", price_paise=900000)
    assert [e["name"] for e in search(min_price=50, max_price=500).json()] == ["Cheap"]


def test_search_by_date_range():
    make_event(name="Soon", starts_at=future(5))
    make_event(name="Later", starts_at=future(30))
    results = search(date_from=future(2), date_to=future(10)).json()
    assert [e["name"] for e in results] == ["Soon"]


def test_search_rejects_reversed_price_range():
    assert search(min_price=900, max_price=100).status_code == 422


def test_search_rejects_reversed_date_range():
    assert search(date_from=future(10), date_to=future(2)).status_code == 422


def test_search_without_match_returns_empty_list():
    assert search(name="zzzznomatch").json() == []


def test_search_requires_login():
    assert client.get("/api/events/search").status_code == 401


# ---------- update, delete, add seats ----------

def test_user_cannot_update_event():
    event = make_event()
    response = client.put(
        f"/api/events/{event['id']}", json=event_payload(), headers=user_headers()
    )
    assert response.status_code == 403


def test_update_unknown_event_returns_404():
    response = client.put("/api/events/9999", json=event_payload(), headers=admin_headers())
    assert response.status_code == 404


def test_admin_deletes_event_without_bookings():
    event = make_event()
    assert client.delete(f"/api/events/{event['id']}", headers=admin_headers()).status_code == 204
    ids = [e["id"] for e in client.get("/api/events", headers=admin_headers()).json()]
    assert event["id"] not in ids


def test_cannot_delete_event_with_bookings():
    register("del@example.com")
    event = make_event()
    book("del@example.com", event["id"], 1)
    assert client.delete(f"/api/events/{event['id']}", headers=admin_headers()).status_code == 409


def test_user_cannot_delete_event():
    event = make_event()
    assert client.delete(f"/api/events/{event['id']}", headers=user_headers()).status_code == 403


def test_admin_adds_seats():
    event = make_event(seats_available=10)
    response = client.post(
        f"/api/events/{event['id']}/add-seats", json={"seats": 5}, headers=admin_headers()
    )
    assert response.status_code == 200
    assert response.json()["seats_available"] == 15


def test_add_seats_rejects_zero():
    event = make_event()
    response = client.post(
        f"/api/events/{event['id']}/add-seats", json={"seats": 0}, headers=admin_headers()
    )
    assert response.status_code == 422


def test_user_cannot_add_seats():
    event = make_event()
    response = client.post(
        f"/api/events/{event['id']}/add-seats", json={"seats": 5}, headers=user_headers()
    )
    assert response.status_code == 403


# ---------- booking ----------

def test_user_books_tickets():
    register("buyer1@example.com")
    event = make_event(seats_available=10, price_paise=50000)
    response = book("buyer1@example.com", event["id"], 2)
    assert response.status_code == 201
    assert response.json()["total_paise"] == 100000
    assert seats_left(event["id"]) == 8


def test_booking_requires_login():
    event = make_event()
    assert client.post(f"/api/events/{event['id']}/book", json={"tickets": 1}).status_code == 401


def test_cannot_book_more_than_available():
    register("buyer2@example.com")
    event = make_event(seats_available=2)
    assert book("buyer2@example.com", event["id"], 3).status_code == 409


def test_failed_booking_does_not_change_seats():
    register("buyer2b@example.com")
    event = make_event(seats_available=2)
    book("buyer2b@example.com", event["id"], 3)
    assert seats_left(event["id"]) == 2


def test_last_seat_cannot_be_booked_twice():
    register("buyer3@example.com")
    register("buyer4@example.com")
    event = make_event(seats_available=1)
    assert book("buyer3@example.com", event["id"], 1).status_code == 201
    assert book("buyer4@example.com", event["id"], 1).status_code == 409


def test_booking_rejects_zero_tickets():
    register("buyer5@example.com")
    event = make_event()
    assert book("buyer5@example.com", event["id"], 0).status_code == 422


def test_booking_rejects_text_and_decimal_ticket_counts():
    register("buyer5b@example.com")
    event = make_event()
    assert book("buyer5b@example.com", event["id"], "2").status_code == 422
    assert book("buyer5b@example.com", event["id"], 2.0).status_code == 422


def test_booking_unknown_event_returns_404():
    register("buyer6@example.com")
    assert book("buyer6@example.com", 9999, 1).status_code == 404


def test_cannot_book_event_that_already_started():
    register("buyer6b@example.com")
    event = make_event(starts_at=past())
    assert book("buyer6b@example.com", event["id"], 1).status_code == 409


# ---------- my bookings ----------

def test_my_bookings_lists_only_own_bookings():
    register("buyer7@example.com")
    register("other7@example.com")
    event = make_event()
    book("buyer7@example.com", event["id"], 1)
    book("other7@example.com", event["id"], 1)
    response = client.get("/api/bookings/me", headers=auth_header("buyer7@example.com"))
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "confirmed"


def test_booking_keeps_price_paid_even_if_event_price_changes():
    register("buyer7b@example.com")
    event = make_event(price_paise=50000)
    book("buyer7b@example.com", event["id"], 2)
    client.put(
        f"/api/events/{event['id']}",
        json=event_payload(code=event["code"], price_paise=99999),
        headers=admin_headers(),
    )
    booking = client.get("/api/bookings/me", headers=auth_header("buyer7b@example.com")).json()[0]
    assert booking["total_paise"] == 100000
    assert "booked_at" in booking


# ---------- cancellation ----------

def test_cancel_returns_seats():
    register("buyer8@example.com")
    event = make_event(seats_available=10)
    booking_id = book("buyer8@example.com", event["id"], 2).json()["id"]
    response = client.post(
        f"/api/bookings/{booking_id}/cancel", headers=auth_header("buyer8@example.com")
    )
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert seats_left(event["id"]) == 10


def test_cannot_cancel_twice():
    register("buyer9@example.com")
    event = make_event()
    booking_id = book("buyer9@example.com", event["id"], 1).json()["id"]
    headers = auth_header("buyer9@example.com")
    client.post(f"/api/bookings/{booking_id}/cancel", headers=headers)
    assert client.post(f"/api/bookings/{booking_id}/cancel", headers=headers).status_code == 409


def test_cannot_cancel_someone_elses_booking():
    register("owner@example.com")
    register("intruder@example.com")
    event = make_event()
    booking_id = book("owner@example.com", event["id"], 1).json()["id"]
    response = client.post(
        f"/api/bookings/{booking_id}/cancel", headers=auth_header("intruder@example.com")
    )
    assert response.status_code == 403


def test_cancel_unknown_booking_returns_404():
    response = client.post("/api/bookings/9999/cancel", headers=user_headers())
    assert response.status_code == 404


def test_cannot_cancel_after_event_started():
    register("late@example.com")
    event = make_event()
    booking_id = book("late@example.com", event["id"], 1).json()["id"]
    client.put(
        f"/api/events/{event['id']}",
        json=event_payload(code=event["code"], starts_at=past()),
        headers=admin_headers(),
    )
    response = client.post(
        f"/api/bookings/{booking_id}/cancel", headers=auth_header("late@example.com")
    )
    assert response.status_code == 409