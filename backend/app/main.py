import jwt
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pwdlib import PasswordHash

app = FastAPI()

users = {}
SECRET_KEY = "dev-secret-change-me"
password_hash = PasswordHash.recommended()

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

@app.post("/api/auth/register", status_code=201)
def register(data: RegisterRequest):
    if data.email in users:
        raise HTTPException(status_code=409, detail="Email already registered")
    users[data.email] = password_hash.hash(data.password)
    return {"email": data.email}

@app.post("/api/auth/login")
def login(data: LoginRequest):
    if data.email not in users or not password_hash.verify(data.password, users[data.email]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = jwt.encode({"sub": data.email}, SECRET_KEY, algorithm="HS256")
    return {"access_token": token}