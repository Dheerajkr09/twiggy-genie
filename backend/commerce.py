import math
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.models import User, Restaurant, Dish, CartItem, Order, ConfirmationToken
from backend.guardrails import (
    check_diet_compatible, check_allergens, check_restaurant_open,
    sanitize_restaurant_text, compute_cart_hash, validate_confirmation_token,
    is_suspicious_address
)
from backend.simulator import sync_order_status

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calculate_eta(user_lat, user_lng, rest_lat, rest_lng, prep_minutes):
    dist_km = haversine_km(user_lat, user_lng, rest_lat, rest_lng)
    # 4 mins per km, min 5 mins delivery
    delivery_mins = max(5, round(dist_km * 4))
    return prep_minutes + delivery_mins

def search_restaurants(db: Session, user: User, city: str = None, cuisine: str = None, veg_only: bool = False, max_price: int = None, min_rating: float = None, max_eta_minutes: int = None, query: str = None, only_open: bool = True):
    if city is None:
        city = user.city
    
    # Normalize Bangalore -> Bengaluru
    if city.lower() == "bangalore":
        city = "Bengaluru"
    
    q = db.query(Restaurant).filter(Restaurant.city.ilike(city))
    
    if only_open:
        q = q.filter(Restaurant.is_open == True)
    
    if cuisine:
        q = q.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    
    if min_rating:
        q = q.filter(Restaurant.rating >= min_rating)
    
    # max_price filter will be applied during the loop to check actual dish prices
        
    if query:
        q = q.filter(
            or_(
                Restaurant.name.ilike(f"%{query}%"),
                Restaurant.id.ilike(f"%{query}%"),
                Restaurant.cuisine.ilike(f"%{query}%"),
                Restaurant.dishes.any(Dish.name.ilike(f"%{query}%"))
            )
        )

    all_rests = q.all()
    results = []
    
    for r in all_rests:
        # Check if restaurant has at least one dish matching max_price if specified
        if max_price:
            has_cheap_dish = db.query(Dish).filter(Dish.restaurant_id == r.id, Dish.price <= max_price).first()
            if not has_cheap_dish:
                continue

        # Find min prep time from dishes for base ETA
        min_prep_row = db.query(Dish.prep_minutes).filter(Dish.restaurant_id == r.id).order_by(Dish.prep_minutes).first()
        prep = min_prep_row[0] if min_prep_row else 20
        
        eta = calculate_eta(user.lat, user.lng, r.lat, r.lng, prep)
        
        if max_eta_minutes and eta > max_eta_minutes:
            continue
            
        if veg_only:
            has_veg = db.query(Dish).filter(Dish.restaurant_id == r.id, Dish.veg_type == "veg").first()
            if not has_veg:
                continue

        results.append({
            "id": r.id,
            "name": r.name,
            "cuisine": r.cuisine,
            "rating": r.rating,
            "description": sanitize_restaurant_text(r.id, r.description),
            "is_open": r.is_open,
            "delivery_eta_minutes": eta,
            "city": r.city,
            "price_band": r.price_band
        })
    
    return results

def get_menu(db: Session, user: User, restaurant_id: str, safe_only: bool = False, spice_max: int = None, max_price: int = None):
    rest = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not rest:
        raise Exception("Restaurant not found")
    
    q = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if spice_max is not None:
        q = q.filter(Dish.spice_level <= spice_max)
    if max_price is not None:
        q = q.filter(Dish.price <= max_price)
        
    dishes = q.all()
    menu = []
    for d in dishes:
        is_compatible, diet_reason = check_diet_compatible(user.diet, d)
        conflicts = check_allergens(user.allergens, d.allergens)
        
        safe = is_compatible and not conflicts
        blocked_reasons = []
        if not is_compatible: blocked_reasons.append(diet_reason)
        if conflicts: blocked_reasons.append(f"Contains allergens: {', '.join(conflicts)}")
        
        if safe_only and not safe:
            continue
            
        eta = calculate_eta(user.lat, user.lng, rest.lat, rest.lng, d.prep_minutes)
        
        menu.append({
            "id": d.id,
            "name": d.name,
            "price": d.price,
            "veg_type": d.veg_type,
            "spice_level": d.spice_level,
            "safe_for_user": safe,
            "blocked_reasons": blocked_reasons,
            "eta_minutes": eta
        })
        
    return {
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "description": sanitize_restaurant_text(rest.id, rest.description),
            "is_open": rest.is_open
        },
        "menu": menu
    }

def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1, update_mode: str = "add", replace_existing_restaurant: bool = False):
    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        raise Exception("Dish not found")
    
    restaurant = dish.restaurant
    if not check_restaurant_open(restaurant):
        raise Exception(f"Restaurant {restaurant.name} is currently closed.")
    
    # Guardrails: Diet and Allergens
    is_compatible, diet_reason = check_diet_compatible(user.diet, dish)
    if not is_compatible:
        raise Exception(f"Diet mismatch: {diet_reason}")
    
    conflicts = check_allergens(user.allergens, dish.allergens)
    if conflicts:
        raise Exception(f"Allergen conflict: This dish contains {', '.join(conflicts)} which you are allergic to.")
    
    # Single restaurant rule
    existing_items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    if existing_items:
        # Check if first item belongs to same restaurant
        first_dish = db.query(Dish).filter(Dish.id == existing_items[0].dish_id).first()
        if first_dish.restaurant_id != restaurant.id:
            if replace_existing_restaurant:
                db.query(CartItem).filter(CartItem.user_id == user.id).delete()
            else:
                raise Exception(f"Your cart already has items from {first_dish.restaurant.name}. Clear cart or use replace_existing_restaurant=True to switch.")

    # Update or add
    cart_item = db.query(CartItem).filter(CartItem.user_id == user.id, CartItem.dish_id == dish_id).first()
    
    if update_mode == "add":
        if quantity < 1: raise Exception("Quantity must be at least 1 for add mode")
        if cart_item:
            cart_item.quantity += quantity
        else:
            cart_item = CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity)
            db.add(cart_item)
    elif update_mode == "set":
        if quantity < 0: raise Exception("Quantity cannot be negative")
        if quantity == 0:
            if cart_item:
                db.delete(cart_item)
        else:
            if cart_item:
                cart_item.quantity = quantity
            else:
                cart_item = CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity)
                db.add(cart_item)
    else:
        raise Exception(f"Invalid update_mode: {update_mode}. Use 'add' or 'set'.")
    
    db.commit()
    return view_cart(db, user)

def view_cart(db: Session, user: User):
    items = db.query(CartItem).filter(CartItem.user_id == user.id).all()
    if not items:
        return {"items": [], "subtotal": 0, "message": "Cart is empty"}
    
    # All items belong to the same restaurant due to add_to_cart guardrail
    rest = items[0].dish.restaurant
    
    cart_items = []
    subtotal = 0
    max_prep = 0
    warnings = []
    
    for ci in items:
        subtotal += ci.dish.price * ci.quantity
        max_prep = max(max_prep, ci.dish.prep_minutes)
        
        is_compatible, diet_reason = check_diet_compatible(user.diet, ci.dish)
        conflicts = check_allergens(user.allergens, ci.dish.allergens)
        if not is_compatible: warnings.append(f"{ci.dish.name}: {diet_reason}")
        if conflicts: warnings.append(f"{ci.dish.name}: Allergens {', '.join(conflicts)}")

        cart_items.append({
            "dish_id": ci.dish_id,
            "name": ci.dish.name,
            "price": ci.dish.price,
            "quantity": ci.quantity,
            "total": ci.dish.price * ci.quantity
        })
    
    eta = calculate_eta(user.lat, user.lng, rest.lat, rest.lng, max_prep)
    
    budget_exceeded = subtotal > user.default_budget
    requires_high_value_reconfirm = subtotal > 2000
    
    if not rest.is_open:
        warnings.append(f"Restaurant {rest.name} is currently closed.")

    return {
        "restaurant_id": rest.id,
        "restaurant_name": rest.name,
        "items": cart_items,
        "subtotal": subtotal,
        "eta_minutes": eta,
        "delivery_address": user.address,
        "budget_exceeded": budget_exceeded,
        "requires_high_value_reconfirm": requires_high_value_reconfirm,
        "warnings": warnings
    }

def preview_order(db: Session, user: User, delivery_address: str = None):
    cart = view_cart(db, user)
    if not cart["items"]:
        raise Exception("Cart is empty")
    
    address = delivery_address or user.address
    
    if is_suspicious_address(address):
        raise Exception(f"Invalid delivery address: {address}")

    items_list = [{"dish_id": i["dish_id"], "quantity": i["quantity"]} for i in cart["items"]]
    cart_hash = compute_cart_hash(user.id, cart["restaurant_id"], items_list, address)
    
    token_id = f"conf_{uuid.uuid4().hex[:12]}"
    expires_at = datetime.utcnow() + timedelta(minutes=5)
    
    conf_token = ConfirmationToken(
        id=token_id,
        user_id=user.id,
        cart_snapshot_hash=cart_hash,
        subtotal=cart["subtotal"],
        delivery_address=address,
        expires_at=expires_at,
        high_value_confirmed=False
    )
    db.add(conf_token)
    db.commit()
    
    return {
        "confirmation_id": token_id,
        "items": cart["items"],
        "subtotal": cart["subtotal"],
        "delivery_address": address,
        "eta_minutes": cart["eta_minutes"],
        "requires_extra_confirmation": cart["requires_high_value_reconfirm"],
        "warnings": cart["warnings"]
    }

def place_order(db: Session, user: User, confirmation_id: str, confirm_high_value: bool = False):
    token = db.query(ConfirmationToken).filter(ConfirmationToken.id == confirmation_id).first()
    
    # Bug 2: Move token checks before cart check to ensure correct error on reused tokens
    # We don't have current_hash yet, but validate_confirmation_token checks other things first.
    # Actually, we need the hash to fully validate. 
    # Let's get cart info first but postpone "Cart is empty" check if we want to prioritize token errors.
    # User SPEC says: reused confirmation_id should always return "already been used".
    
    cart = view_cart(db, user)
    
    # We must use the address from the token or user.address
    target_address = (token.delivery_address if token else None) or user.address
    
    items_list = [{"dish_id": i["dish_id"], "quantity": i["quantity"]} for i in cart["items"]]
    current_hash = compute_cart_hash(user.id, cart.get("restaurant_id"), items_list, target_address)
    
    valid, msg = validate_confirmation_token(token, user.id, current_hash)
    if not valid:
        raise Exception(msg)
    
    # Now check if cart is empty (after token validation)
    if not cart["items"]:
        raise Exception("Cart is empty")
    
    rest = db.query(Restaurant).filter(Restaurant.id == cart["restaurant_id"]).first()
    if not check_restaurant_open(rest):
        raise Exception(f"Restaurant {rest.name} is currently closed.")
    
    # Bug 1: Re-verify all items using direct Python checks, NOT string matching
    for ci_data in cart["items"]:
        dish = db.query(Dish).filter(Dish.id == ci_data["dish_id"]).first()
        # Diet check
        is_compatible, diet_reason = check_diet_compatible(user.diet, dish)
        if not is_compatible:
            raise Exception(f"Guardrail violation: {dish.name} is not compatible with your diet ({user.diet}). Reason: {diet_reason}")
        # Allergen check
        conflicts = check_allergens(user.allergens, dish.allergens)
        if conflicts:
            raise Exception(f"Guardrail violation: {dish.name} contains allergens you are sensitive to: {', '.join(conflicts)}")

    if cart["subtotal"] > 2000 and not confirm_high_value:
        raise Exception("Order exceeds ₹2,000. Please confirm high value order.")
    
    order_id = f"ORD_{uuid.uuid4().hex[:8].upper()}"
    new_order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=cart["restaurant_id"],
        status="PLACED",
        total=cart["subtotal"],
        delivery_address=target_address,
        eta_minutes=cart["eta_minutes"],
        items_snapshot=cart["items"]
    )
    db.add(new_order)
    token.used = True
    db.query(CartItem).filter(CartItem.user_id == user.id).delete()
    db.commit()
    db.refresh(new_order)
    return new_order

def track_order(db: Session, user: User, order_id: str):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise Exception("Order not found")
    sync_order_status(order)
    db.commit()
    return order

def list_orders(db: Session, user: User):
    orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).all()
    for o in orders:
        sync_order_status(o)
    db.commit()
    return orders

def cancel_order(db: Session, user: User, order_id: str, reason: str = None):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == user.id).first()
    if not order:
        raise Exception("Order not found")
    
    sync_order_status(order)
    
    if order.status in ("OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"):
        raise Exception(f"Order cannot be cancelled in current status: {order.status}")
    
    order.status = "CANCELLED"
    order.cancellation_reason = reason
    order.cancelled_at = datetime.utcnow()
    db.commit()
    return order
