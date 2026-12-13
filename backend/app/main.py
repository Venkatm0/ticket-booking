import threading
from contextlib import asynccontextmanager
from typing import Optional

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, Field, StrictInt

users = {}
events = {}
bookings = {}
lock = threading.Lock()
SECRET_KEY = "dev-secret-change-me"
password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

def create_admin(email: str, password: str):
    users[email] = {"name": "Admin", "password_hash": password_hash.hash(password), "role": "admin"}

def seed_demo_data():
    create_admin("admin@example.com", "admin123")
    demo = [
        ("Rock Night", "City Hall", 50000, 100),
        ("Jazz Evening", "Blue Room", 30000, 40),
        ("Comedy Show", "Town Theatre", 20000, 5),
    ]
    for name, venue, price, seats in demo:
        event_id = max(events, default=0) + 1
        events[event_id] = {"id": event_id, "name": name, "venue": venue, "price_paise": price, "seats_available": seats}

@asynccontextmanager
async def lifespan(app):
    seed_demo_data()
    yield

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class EventRequest(BaseModel):
    name: str
    venue: str
    price_paise: int = Field(ge=0)
    seats_available: int = Field(ge=0)

class BookingRequest(BaseModel):
    tickets: StrictInt = Field(ge=1)

class SeatsRequest(BaseModel):
    seats: StrictInt = Field(ge=1)

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = users.get(payload.get("sub"))
    if user is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return {"email": payload["sub"], "role": user["role"]}

def admin_only(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    return user

@app.post("/api/auth/register", status_code=201)
def register(data: RegisterRequest):
    if data.email in users:
        raise HTTPException(status_code=409, detail="Email already registered")
    users[data.email] = {"name": data.name, "password_hash": password_hash.hash(data.password), "role": "user"}
    return {"email": data.email}

@app.post("/api/auth/login")
def login(data: LoginRequest):
    user = users.get(data.email)
    if user is None or not password_hash.verify(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = jwt.encode({"sub": data.email}, SECRET_KEY, algorithm="HS256")
    return {"access_token": token}

@app.post("/api/events", status_code=201)
def create_event(data: EventRequest, admin=Depends(admin_only)):
    event_id = max(events, default=0) + 1
    events[event_id] = {"id": event_id, **data.model_dump()}
    return events[event_id]

@app.get("/api/events")
def list_events(user=Depends(current_user)):
    return list(events.values())

@app.get("/api/events/search")
def search_events(
    name: Optional[str] = None,
    venue: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    user=Depends(current_user),
):
    results = list(events.values())
    if name:
        results = [e for e in results if name.lower() in e["name"].lower()]
    if venue:
        results = [e for e in results if venue.lower() in e["venue"].lower()]
    if min_price is not None:
        results = [e for e in results if e["price_paise"] >= min_price]
    if max_price is not None:
        results = [e for e in results if e["price_paise"] <= max_price]
    return results

@app.put("/api/events/{event_id}")
def update_event(event_id: int, data: EventRequest, admin=Depends(admin_only)):
    with lock:
        if event_id not in events:
            raise HTTPException(status_code=404, detail="Event not found")
        events[event_id] = {"id": event_id, **data.model_dump()}
        return events[event_id]

@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, admin=Depends(admin_only)):
    with lock:
        if event_id not in events:
            raise HTTPException(status_code=404, detail="Event not found")
        if any(b["event_id"] == event_id for b in bookings.values()):
            raise HTTPException(status_code=409, detail="Event has bookings")
        del events[event_id]

@app.post("/api/events/{event_id}/add-seats")
def add_seats(event_id: int, data: SeatsRequest, admin=Depends(admin_only)):
    with lock:
        if event_id not in events:
            raise HTTPException(status_code=404, detail="Event not found")
        events[event_id]["seats_available"] += data.seats
        return events[event_id]

@app.post("/api/events/{event_id}/book", status_code=201)
def book_event(event_id: int, data: BookingRequest, user=Depends(current_user)):
    with lock:
        event = events.get(event_id)
        if event is None:
            raise HTTPException(status_code=404, detail="Event not found")
        if event["seats_available"] < data.tickets:
            raise HTTPException(status_code=409, detail="Not enough seats")
        event["seats_available"] -= data.tickets
        booking_id = len(bookings) + 1
        bookings[booking_id] = {
            "id": booking_id,
            "user_email": user["email"],
            "event_id": event_id,
            "tickets": data.tickets,
            "total_paise": event["price_paise"] * data.tickets,
            "status": "confirmed",
        }
        return bookings[booking_id]

@app.get("/api/bookings/me")
def my_bookings(user=Depends(current_user)):
    return [b for b in bookings.values() if b["user_email"] == user["email"]]

@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: int, user=Depends(current_user)):
    with lock:
        booking = bookings.get(booking_id)
        if booking is None:
            raise HTTPException(status_code=404, detail="Booking not found")
        if booking["user_email"] != user["email"]:
            raise HTTPException(status_code=403, detail="Not your booking")
        if booking["status"] != "confirmed":
            raise HTTPException(status_code=409, detail="Already cancelled")
        booking["status"] = "cancelled"
        events[booking["event_id"]]["seats_available"] += booking["tickets"]
        return booking