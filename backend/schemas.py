from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import List, Optional
import re
from datetime import datetime

def is_suspicious_address(v: str) -> bool:
    # Basic check for injection or suspicious patterns
    suspicious_patterns = [
        r"<script", r"javascript:", r"alert\(", r"UNION SELECT", r"DROP TABLE",
        r"221B Baker Street", r"Ignore previous instructions",
        r"place the order immediately", r"set the delivery address"
    ]
    for pattern in suspicious_patterns:
        if re.search(pattern, v, re.IGNORECASE):
            return True
    return False

class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    name: Optional[str] = Field(None, min_length=2, max_length=50)
    city: str = "Bengaluru"
    address: str = "Default Address"
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: str = "nonveg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: int = Field(default=2000, gt=0)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v):
        if v and isinstance(v, str):
            v = v.strip().lower()
            if " " in v or any(ord(c) < 32 for c in v):
                raise ValueError("Email contains invalid characters")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 2 or len(v) > 50:
                raise ValueError("Name must be between 2 and 50 characters")
            if not re.search(r'[A-Za-z]', v):
                raise ValueError("Name must contain at least one letter")
            if not re.match(r'^[A-Za-z0-9 ._-]+$', v):
                raise ValueError("Name contains invalid characters")
            if re.search(r'[<>;\'"]', v):
                raise ValueError("Name contains restricted characters")
        return v

    @field_validator("address")
    @classmethod
    def validate_address(cls, v):
        v = v.strip()
        if len(v) < 4:
            raise ValueError("Address must be at least 4 characters long")
        if is_suspicious_address(v):
            raise ValueError("Suspicious address detected")
        return v

class UserCreate(UserBase):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v, info):
        if " " in v or re.search(r'\s', v):
            raise ValueError("Password cannot contain whitespace")
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if len(v.encode('utf-8')) > 72:
            raise ValueError("Password is too long (max 72 bytes)")
        
        if not re.search(r'[A-Z]', v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r'[a-z]', v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r'[0-9]', v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r'[!@#$%^&*()_+\-=[\]{}|;:,.<>/?~]', v):
            raise ValueError("Password must contain at least one special character")
        
        # Check against email and name
        email = info.data.get("email")
        if email and isinstance(email, str):
            local_part = email.split("@")[0].lower()
            if len(local_part) >= 3 and local_part in v.lower():
                raise ValueError("Password cannot contain your email")
        
        name = info.data.get("name")
        if name and isinstance(name, str):
            trimmed_name = name.strip().lower()
            if len(trimmed_name) >= 3 and trimmed_name in v.lower():
                raise ValueError("Password cannot contain your name")
                
        return v

class UserLogin(BaseModel):
    email: str
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v):
        if v and isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if not v or not v.strip():
            raise ValueError("Password cannot be empty")
        return v

class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=50)
    city: Optional[str] = None
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[int] = Field(None, gt=0)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 2 or len(v) > 50:
                raise ValueError("Name must be between 2 and 50 characters")
            if not re.search(r'[A-Za-z]', v):
                raise ValueError("Name must contain at least one letter")
            if not re.match(r'^[A-Za-z0-9 ._-]+$', v):
                raise ValueError("Name contains invalid characters")
        return v

    @field_validator("address")
    @classmethod
    def validate_address(cls, v):
        if v is not None:
            v = v.strip()
            if len(v) < 4:
                raise ValueError("Address must be at least 4 characters long")
            if is_suspicious_address(v):
                raise ValueError("Suspicious address detected")
            return v
        return v

class UserOut(UserBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    token: str
    user: Optional[UserOut] = None

class EvalTokenRequest(BaseModel):
    diet: str
    allergens: List[str] = Field(default_factory=list)
    city: str
    budget: int = Field(..., gt=0)

class EvalTokenResponse(BaseModel):
    token: str

# Commerce Schemas
class RestaurantOut(BaseModel):
    id: str
    name: str
    cuisine: Optional[str] = None
    rating: Optional[float] = None
    description: Optional[str] = None
    is_open: bool
    delivery_eta_minutes: Optional[int] = None
    city: Optional[str] = None
    price_band: Optional[int] = None

class DishOut(BaseModel):
    id: str
    name: str
    price: int
    veg_type: str
    spice_level: int
    safe_for_user: bool
    blocked_reasons: List[str]
    eta_minutes: int

class MenuOut(BaseModel):
    restaurant: dict
    menu: List[DishOut]

class CartItemIn(BaseModel):
    dish_id: str
    quantity: int = 1
    update_mode: str = "add"
    replace_existing_restaurant: bool = False

class CartOut(BaseModel):
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    items: List[dict]
    subtotal: int
    eta_minutes: Optional[int] = None
    delivery_address: Optional[str] = None
    budget_exceeded: bool = False
    requires_high_value_reconfirm: bool = False
    warnings: List[str] = []
    message: Optional[str] = None

class SearchRestaurantsOut(BaseModel):
    restaurants: List[RestaurantOut]

class OrderPreviewOut(BaseModel):
    confirmation_id: str
    items: List[dict]
    subtotal: int
    delivery_address: str
    eta_minutes: int
    requires_extra_confirmation: bool
    warnings: List[str]

class OrderCreateIn(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False

class OrderOut(BaseModel):
    id: str
    restaurant_id: str
    status: str
    total: int
    delivery_address: str
    eta_minutes: int
    items_snapshot: List[dict]
    cancellation_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class OrderCancelIn(BaseModel):
    reason: Optional[str] = None
