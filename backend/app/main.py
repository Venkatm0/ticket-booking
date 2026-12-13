import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

app = FastAPI()

users = {}
events = {}
SECRET_KEY = "dev-secret-change-me"
password_hash = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)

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

def create_admin(email: str, password: str):
    users[email] = {"name": "Admin", "password_hash": password_hash.hash(password), "role": "admin"}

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
    event_id = len(events) + 1
    events[event_id] = {"id": event_id, **data.model_dump()}
    return events[event_id]

@app.get("/api/events")
def list_events(user=Depends(current_user)):
    return list(events.values())