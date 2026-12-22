from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import List, Optional
from datetime import datetime

class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    city: str = "Bengaluru"
    address: str = "Default Address"
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: str = "nonveg"
    allergens: List[str] = Field(default_factory=list)
    default_budget: int = Field(default=2000, gt=0)

class UserCreate(UserBase):
    email: EmailStr
    password: str = Field(..., min_length=4, max_length=72)

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserUpdate(BaseModel):
    city: Optional[str] = None
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    default_budget: Optional[int] = Field(None, gt=0)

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
