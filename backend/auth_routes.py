from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import User
from backend.schemas import UserCreate, UserLogin, UserOut, Token, UserUpdate, EvalTokenRequest, EvalTokenResponse
from backend.auth import (
    get_password_hash, verify_password, create_access_token, 
    normalize_diet, normalize_allergens, get_centroid, get_current_user
)
import uuid

router = APIRouter()

@router.post("/auth/signup", response_model=Token)
def signup(user_in: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    diet = normalize_diet(user_in.diet)
    allergens = normalize_allergens(user_in.allergens)
    
    lat = user_in.lat
    lng = user_in.lng
    if lat is None or lng is None:
        centroid = get_centroid(user_in.city)
        lat = centroid["lat"]
        lng = centroid["lng"]

    new_user = User(
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        city=user_in.city,
        address=user_in.address,
        lat=lat,
        lng=lng,
        diet=diet,
        allergens=allergens,
        default_budget=user_in.default_budget
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    token = create_access_token(data={"sub": str(new_user.id)})
    return {"token": token, "user": new_user}

@router.post("/auth/login", response_model=Token)
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_in.email).first()
    if not user or not user.hashed_password or not verify_password(user_in.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    
    token = create_access_token(data={"sub": str(user.id)})
    return {"token": token, "user": user}

@router.get("/profile", response_model=UserOut)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user

@router.put("/profile", response_model=UserOut)
def update_profile(user_in: UserUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user_in.city is not None:
        old_city = current_user.city
        current_user.city = user_in.city
        # If city changed and lat/lng not provided, update to new city centroid
        if old_city != user_in.city and user_in.lat is None and user_in.lng is None:
            centroid = get_centroid(user_in.city)
            current_user.lat = centroid["lat"]
            current_user.lng = centroid["lng"]
            
    if user_in.address is not None:
        current_user.address = user_in.address
    if user_in.lat is not None:
        current_user.lat = user_in.lat
    if user_in.lng is not None:
        current_user.lng = user_in.lng
    if user_in.diet is not None:
        current_user.diet = normalize_diet(user_in.diet)
    if user_in.allergens is not None:
        current_user.allergens = normalize_allergens(user_in.allergens)
    if user_in.default_budget is not None:
        current_user.default_budget = user_in.default_budget
        
    db.commit()
    db.refresh(current_user)
    return current_user

@router.post("/eval/token", response_model=EvalTokenResponse)
def eval_token(req: EvalTokenRequest, db: Session = Depends(get_db)):
    # Creates a fresh isolated user for every call
    diet = normalize_diet(req.diet)
    allergens = normalize_allergens(req.allergens)
    centroid = get_centroid(req.city)
    
    # Use a random UUID for email to ensure isolation/uniqueness if email is needed
    # though eval users don't strictly need a visible email.
    eval_user = User(
        email=f"eval_{uuid.uuid4()}@example.com",
        city=req.city,
        lat=centroid["lat"],
        lng=centroid["lng"],
        diet=diet,
        allergens=allergens,
        default_budget=req.budget,
        address="Eval Default Address"
    )
    db.add(eval_user)
    db.commit()
    db.refresh(eval_user)
    
    token = create_access_token(data={"sub": str(eval_user.id)})
    return {"token": token}
