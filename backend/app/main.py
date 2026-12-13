import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import AwareDatetime, BaseModel, Field, StrictInt
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine, get_db
from app.models import Booking, Event, User, utc_now

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me-in-production-0123456789")
TOKEN_LIFETIME = timedelta(hours=12)
Category = Literal["concert", "conference", "sports", "theatre"]

password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)


# ---------- request shapes ----------

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class EventRequest(BaseModel):
    code: str = Field(min_length=1)
    name: str
    venue: str
    category: Category
    starts_at: AwareDatetime
    price_paise: StrictInt = Field(ge=0)
    seats_available: StrictInt = Field(ge=0)


class BookingRequest(BaseModel):
    tickets: StrictInt = Field(ge=1)


class SeatsRequest(BaseModel):
    seats: StrictInt = Field(ge=1)


# ---------- helpers ----------

def to_naive_utc(value: datetime) -> datetime:
    """Convert any datetime to naive UTC (naive input is assumed to be UTC)."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def as_utc_text(value: datetime) -> str:
    return value.replace(tzinfo=timezone.utc).isoformat()


def event_out(event: Event) -> dict:
    return {
        "id": event.id,
        "code": event.code,
        "name": event.name,
        "venue": event.venue,
        "category": event.category,
        "starts_at": as_utc_text(event.starts_at),
        "price_paise": event.price_paise,
        "seats_available": event.seats_available,
    }


def booking_out(booking: Booking, event: Event) -> dict:
    return {
        "id": booking.id,
        "event_id": booking.event_id,
        "event_name": event.name,
        "tickets": booking.tickets,
        "total_paise": booking.total_paise,
        "booked_at": as_utc_text(booking.booked_at),
        "status": booking.status,
        "can_cancel": booking.status == "confirmed" and event.starts_at > utc_now(),
    }


def create_admin(email: str, password: str) -> None:
    """Create an admin account if it does not exist yet (stands in for a seed script)."""
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(name="Admin", email=email, password_hash=password_hash.hash(password), role="admin"))
            db.commit()


def seed_demo_data() -> None:
    create_admin("admin@example.com", "admin123")
    with SessionLocal() as db:
        if db.scalar(select(Event.id).limit(1)) is not None:
            return
        now = utc_now()
        demo = [
            ("ROCK1", "Rock Night", "City Hall", "concert", 7, 50000, 100),
            ("JAZZ1", "Jazz Evening", "Blue Room", "concert", 14, 30000, 40),
            ("COMEDY1", "Comedy Show", "Town Theatre", "theatre", 3, 20000, 5),
            ("TECH1", "Tech Summit", "Expo Centre", "conference", 30, 150000, 200),
        ]
        for code, name, venue, category, days, price, seats in demo:
            db.add(Event(code=code, name=name, venue=venue, category=category,
                         starts_at=now + timedelta(days=days), price_paise=price, seats_available=seats))
        db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    seed_demo_data()
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- authentication ----------

def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.scalar(select(User).where(User.email == payload.get("sub")))
    if user is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return user


def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    return user


@app.post("/api/auth/register", status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    user = User(name=data.name, email=data.email, password_hash=password_hash.hash(data.password), role="user")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")
    return {"email": user.email}


@app.post("/api/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not password_hash.verify(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    claims = {"sub": user.email, "exp": datetime.now(timezone.utc) + TOKEN_LIFETIME}
    return {"access_token": jwt.encode(claims, SECRET_KEY, algorithm="HS256")}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "role": user.role}


# ---------- events ----------

def save_event(db: Session, event: Event, data: EventRequest) -> dict:
    """Copy request data onto an event and save it, rejecting a duplicate code."""
    clash = db.scalar(select(Event.id).where(Event.code == data.code, Event.id != (event.id or 0)))
    if clash is not None:
        raise HTTPException(status_code=409, detail="Event code already exists")
    event.code = data.code
    event.name = data.name
    event.venue = data.venue
    event.category = data.category
    event.starts_at = to_naive_utc(data.starts_at)
    event.price_paise = data.price_paise
    event.seats_available = data.seats_available
    db.add(event)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Event code already exists")
    return event_out(event)


@app.post("/api/events", status_code=201)
def create_event(data: EventRequest, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    return save_event(db, Event(), data)


@app.get("/api/events")
def list_events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Event).where(Event.starts_at > utc_now()).order_by(Event.starts_at)
    return [event_out(e) for e in db.scalars(query)]


@app.get("/api/events/search")
def search_events(
    name: Optional[str] = None,
    venue: Optional[str] = None,
    category: Optional[Category] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price is above max_price")
    if date_from is not None and date_to is not None and to_naive_utc(date_from) > to_naive_utc(date_to):
        raise HTTPException(status_code=422, detail="date_from is after date_to")

    query = select(Event).where(Event.starts_at > utc_now()).order_by(Event.starts_at)
    if name:
        query = query.where(Event.name.ilike(f"%{name}%"))
    if venue:
        query = query.where(Event.venue.ilike(f"%{venue}%"))
    if category:
        query = query.where(Event.category == category)
    if date_from is not None:
        query = query.where(Event.starts_at >= to_naive_utc(date_from))
    if date_to is not None:
        query = query.where(Event.starts_at <= to_naive_utc(date_to))
    if min_price is not None:
        query = query.where(Event.price_paise >= min_price)
    if max_price is not None:
        query = query.where(Event.price_paise <= max_price)
    return [event_out(e) for e in db.scalars(query)]


@app.put("/api/events/{event_id}")
def update_event(event_id: int, data: EventRequest, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return save_event(db, event, data)


@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    if db.scalar(select(Booking.id).where(Booking.event_id == event_id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="Event has bookings")
    db.delete(event)
    db.commit()


@app.post("/api/events/{event_id}/add-seats")
def add_seats(event_id: int, data: SeatsRequest, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    result = db.execute(
        update(Event).where(Event.id == event_id).values(seats_available=Event.seats_available + data.seats)
    )
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=404, detail="Event not found")
    db.commit()
    return event_out(db.get(Event, event_id))


# ---------- bookings ----------

@app.post("/api/events/{event_id}/book", status_code=201)
def book_event(event_id: int, data: BookingRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")

    # One atomic statement: take the seats only if enough are left and the event has not started.
    # Two people racing for the last seat cannot both succeed.
    taken = db.execute(
        update(Event)
        .where(Event.id == event_id, Event.seats_available >= data.tickets, Event.starts_at > utc_now())
        .values(seats_available=Event.seats_available - data.tickets)
    )
    if taken.rowcount == 0:
        db.rollback()
        db.refresh(event)
        if event.starts_at <= utc_now():
            raise HTTPException(status_code=409, detail="Event has already started")
        raise HTTPException(status_code=409, detail="Not enough seats available")

    booking = Booking(
        user_id=user.id,
        event_id=event_id,
        tickets=data.tickets,
        total_paise=event.price_paise * data.tickets,  # price at the time of booking
    )
    db.add(booking)
    db.commit()
    return booking_out(booking, event)


@app.get("/api/bookings/me")
def my_bookings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = (
        select(Booking, Event)
        .join(Event, Event.id == Booking.event_id)
        .where(Booking.user_id == user.id)
        .order_by(Booking.id)
    )
    return [booking_out(booking, event) for booking, event in db.execute(query)]


@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not your booking")
    event = db.get(Event, booking.event_id)
    if event.starts_at <= utc_now():
        raise HTTPException(status_code=409, detail="Event has already started")

    # Only a still-confirmed booking can be cancelled, so two requests cannot return the seats twice.
    changed = db.execute(
        update(Booking).where(Booking.id == booking_id, Booking.status == "confirmed").values(status="cancelled")
    )
    if changed.rowcount == 0:
        db.rollback()
        raise HTTPException(status_code=409, detail="Booking is already cancelled")
    db.execute(update(Event).where(Event.id == event.id).values(seats_available=Event.seats_available + booking.tickets))
    db.commit()
    db.refresh(booking)
    db.refresh(event)
    return booking_out(booking, event)