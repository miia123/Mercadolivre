from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from pymongo import MongoClient
from datetime import datetime, timedelta
import os
import jwt
import bcrypt
import uuid
from typing import Optional, List

# Environment variables
MONGO_URL = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
DB_NAME = os.environ.get('DB_NAME', 'test_database')
JWT_SECRET = "lobotec_secret_key_2025"
JWT_ALGORITHM = "HS256"

# MongoDB setup
client = MongoClient(MONGO_URL)
db = client[DB_NAME]
users_collection = db.users
appointments_collection = db.appointments

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Models
class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    name: str

class AppointmentCreate(BaseModel):
    client_name: str
    client_phone: str
    appointment_date: str  # YYYY-MM-DD format
    appointment_time: str  # HH:MM format
    payment_method: str  # "Dinheiro", "PIX", "Cartão"
    notes: Optional[str] = ""

class AppointmentResponse(BaseModel):
    id: str
    client_name: str
    client_phone: str
    appointment_date: str
    appointment_time: str
    payment_method: str
    notes: str
    created_at: str
    created_by: str

# Helper functions
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_jwt_token(user_id: str, email: str) -> str:
    payload = {
        "user_id": user_id,
        "email": email,
        "exp": datetime.utcnow() + timedelta(days=7)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token inválido")

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = verify_jwt_token(token)
    return payload

# Create default admin user on startup
@app.on_event("startup")
async def create_admin_user():
    admin_email = "admin@lobotec.com"
    existing_admin = users_collection.find_one({"email": admin_email})
    if not existing_admin:
        admin_user = {
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "password": hash_password("admin123"),
            "name": "Administrador",
            "role": "admin",
            "created_at": datetime.utcnow().isoformat()
        }
        users_collection.insert_one(admin_user)
        print(f"Admin user created: {admin_email} / admin123")

# Routes
@app.get("/")
async def root():
    return {"message": "Lobotec Manutenções API"}

@app.post("/api/auth/login")
async def login(user_data: UserLogin):
    user = users_collection.find_one({"email": user_data.email})
    if not user or not verify_password(user_data.password, user["password"]):
        raise HTTPException(status_code=401, detail="Email ou senha inválidos")
    
    token = create_jwt_token(user["id"], user["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"]
        }
    }

@app.post("/api/auth/register")
async def register(user_data: UserRegister):
    # Check if user already exists
    existing_user = users_collection.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email já está em uso")
    
    # Create new user
    user_id = str(uuid.uuid4())
    new_user = {
        "id": user_id,
        "email": user_data.email,
        "password": hash_password(user_data.password),
        "name": user_data.name,
        "role": "user",
        "created_at": datetime.utcnow().isoformat()
    }
    
    users_collection.insert_one(new_user)
    token = create_jwt_token(user_id, user_data.email)
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "email": user_data.email,
            "name": user_data.name
        }
    }

@app.get("/api/auth/me")
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    user = users_collection.find_one({"id": current_user["user_id"]})
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"]
    }

@app.post("/api/appointments")
async def create_appointment(appointment: AppointmentCreate, current_user: dict = Depends(get_current_user)):
    appointment_id = str(uuid.uuid4())
    new_appointment = {
        "id": appointment_id,
        "client_name": appointment.client_name,
        "client_phone": appointment.client_phone,
        "appointment_date": appointment.appointment_date,
        "appointment_time": appointment.appointment_time,
        "payment_method": appointment.payment_method,
        "notes": appointment.notes or "",
        "created_at": datetime.utcnow().isoformat(),
        "created_by": current_user["user_id"],
        "created_by_email": current_user["email"]
    }
    
    # Insert with MongoDB, then remove _id for clean response
    result = appointments_collection.insert_one(new_appointment)
    
    # Create clean response without MongoDB ObjectId
    response_appointment = {
        "id": appointment_id,
        "client_name": appointment.client_name,
        "client_phone": appointment.client_phone,
        "appointment_date": appointment.appointment_date,
        "appointment_time": appointment.appointment_time,
        "payment_method": appointment.payment_method,
        "notes": appointment.notes or "",
        "created_at": new_appointment["created_at"],
        "created_by": current_user["user_id"],
        "created_by_email": current_user["email"]
    }
    
    return {
        "id": appointment_id,
        "message": "Agendamento criado com sucesso",
        "appointment": response_appointment
    }

@app.get("/api/appointments")
async def get_appointments(current_user: dict = Depends(get_current_user)):
    appointments = list(appointments_collection.find({}, {"_id": 0}).sort("appointment_date", -1).limit(100))
    return {"appointments": appointments}

@app.delete("/api/appointments/{appointment_id}")
async def delete_appointment(appointment_id: str, current_user: dict = Depends(get_current_user)):
    result = appointments_collection.delete_one({"id": appointment_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Agendamento não encontrado")
    
    return {"message": "Agendamento excluído com sucesso"}

@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}