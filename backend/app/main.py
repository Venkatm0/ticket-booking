from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

users = {}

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
    users[data.email] = data.password
    return {"email": data.email}

@app.post("/api/auth/login")
def login(data: LoginRequest):
    if data.email not in users or users[data.email] != data.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"access_token": "placeholder"}