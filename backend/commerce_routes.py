from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from backend.database import get_db
from backend.models import User
from backend.auth import get_current_user
from backend.schemas import (
    RestaurantOut, MenuOut, CartOut, CartItemIn, 
    OrderPreviewOut, OrderOut, OrderCreateIn, OrderCancelIn
)
import backend.commerce as commerce

router = APIRouter()

@router.get("/restaurants", response_model=List[RestaurantOut])
def list_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = Query(None, alias="max_eta_minutes"),
    query: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return commerce.search_restaurants(
        db, current_user, city, cuisine, veg_only, max_price, min_rating, max_eta, query
    )

@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut)
def get_restaurant_menu(
    restaurant_id: str,
    safe_only: bool = False,
    spice_max: Optional[int] = None,
    max_price: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        return commerce.get_menu(db, current_user, restaurant_id, safe_only, spice_max, max_price)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/cart", response_model=CartOut)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.view_cart(db, current_user)

@router.post("/cart/items")
def add_item_to_cart(
    item_in: CartItemIn, 
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    try:
        return commerce.add_to_cart(
            db, current_user, item_in.dish_id, item_in.quantity, 
            item_in.update_mode, item_in.replace_existing_restaurant
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/cart/items/{dish_id}")
def remove_item_from_cart(
    dish_id: str, 
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    try:
        return commerce.add_to_cart(db, current_user, dish_id, quantity=0, update_mode="set")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/orders/preview", response_model=OrderPreviewOut)
def preview_order(
    delivery_address: Optional[str] = None,
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    try:
        return commerce.preview_order(db, current_user, delivery_address)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/orders", response_model=OrderOut)
def place_order(
    order_in: OrderCreateIn,
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    try:
        return commerce.place_order(db, current_user, order_in.confirmation_id, order_in.confirm_high_value)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/orders", response_model=List[OrderOut])
def list_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce.list_orders(db, current_user)

@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return commerce.track_order(db, current_user, order_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    cancel_in: OrderCancelIn,
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db)
):
    try:
        return commerce.cancel_order(db, current_user, order_id, cancel_in.reason)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
