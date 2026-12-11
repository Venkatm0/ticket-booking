from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

@app.post("/api/auth/register", status_code=201)
def register(data: RegisterRequest):
    return {"email": data.email}