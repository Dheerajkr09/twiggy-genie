import bcrypt
import jwt
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import Depends, HTTPException, status, Query, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User
from backend.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

CITY_CENTROIDS = {
    "bengaluru": {"lat": 12.9680, "lng": 77.5871},
    "bangalore": {"lat": 12.9680, "lng": 77.5871},
    "chennai": {"lat": 13.0689, "lng": 80.2747},
    "delhi": {"lat": 28.6225, "lng": 77.2146},
    "hyderabad": {"lat": 17.3892, "lng": 78.4804},
    "mumbai": {"lat": 19.0590, "lng": 72.8782},
    "pune": {"lat": 18.5116, "lng": 73.8745}
}

def get_centroid(city: str):
    return CITY_CENTROIDS.get(city.lower(), CITY_CENTROIDS["bengaluru"])

VALID_DIETS = ["veg", "jain", "eggetarian", "nonveg"]

def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.ALGORITHM)
    return encoded_jwt

def normalize_diet(diet: str) -> str:
    d = diet.lower().replace("-", "")
    if d not in VALID_DIETS:
        raise HTTPException(status_code=422, detail=f"Invalid diet: {diet}. Must be one of {VALID_DIETS}")
    return d

def normalize_allergens(allergens: List[str]) -> List[str]:
    return [a.lower().strip() for a in allergens]

async def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    # 1. Try header
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    
    # 2. Try query param
    if not token:
        token = request.query_params.get("token")
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not token:
        raise credentials_exception
    
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        parsed_uid = int(user_id)
    except (jwt.PyJWTError, ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == parsed_uid).first()
    if user is None:
        raise credentials_exception
    return user
