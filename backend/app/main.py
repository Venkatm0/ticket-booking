from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

registered_emails = []

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

@app.post("/api/auth/register", status_code=201)
def register(data: RegisterRequest):
    if data.email in registered_emails:
        raise HTTPException(status_code=409, detail="Email already registered")
    registered_emails.append(data.email)
    return {"email": data.email}