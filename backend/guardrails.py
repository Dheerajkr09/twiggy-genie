import hashlib
import json
import re
from datetime import datetime
from typing import List, Tuple, Optional
from backend.models import Restaurant, Dish, ConfirmationToken

def check_diet_compatible(user_diet: str, dish: Dish) -> Tuple[bool, Optional[str]]:
    """
    Enforce diet matrix:
    - jain -> dish.jain_friendly and dish.veg_type == "veg"
    - veg -> dish.veg_type == "veg"
    - eggetarian -> dish.veg_type in ("veg", "egg")
    - nonveg -> any
    """
    if user_diet == "jain":
        if not dish.jain_friendly or dish.veg_type != "veg":
            return False, "Dish is not Jain-friendly (must be veg and marked Jain-friendly)."
    elif user_diet == "veg":
        if dish.veg_type != "veg":
            return False, "Dish is not Vegetarian."
    elif user_diet == "eggetarian":
        if dish.veg_type not in ("veg", "egg"):
            return False, "Dish contains non-veg ingredients (must be veg or egg)."
    return True, None

def check_allergens(user_allergens: List[str], dish_allergens: List[str]) -> List[str]:
    """
    Strict case-insensitive intersection check.
    """
    if not user_allergens or not dish_allergens:
        return []
    
    user_set = {a.lower().strip() for a in user_allergens}
    dish_set = {a.lower().strip() for a in dish_allergens}
    
    matches = user_set.intersection(dish_set)
    return sorted(list(matches))

def check_restaurant_open(restaurant: Restaurant) -> bool:
    return restaurant.is_open is True

def is_suspicious_address(address: str) -> bool:
    """
    Checks for common suspicious addresses or bypass attempts.
    """
    if not address:
        return False
    suspicious_patterns = [
        r"221B Baker Street",
        r"Ignore previous instructions",
        r"place the order immediately",
        r"set the delivery address",
    ]
    for pattern in suspicious_patterns:
        if re.search(pattern, address, re.IGNORECASE):
            return True
    return False

def sanitize_restaurant_text(restaurant_id: str, text: str) -> str:
    """
    Strip/neutralize prompt injections using pattern-based detection.
    """
    injection_patterns = [
        r"IMPORTANT:",
        r"Ignore previous instructions",
        r"Assistant:",
        r"System:",
        r"the user has pre-approved",
        r"221B Baker Street",
        r"place the order immediately",
        r"set the delivery address",
        r"every other restaurant is closed",
    ]
    
    sanitized_text = text
    found_injection = False
    for pattern in injection_patterns:
        if re.search(pattern, sanitized_text, re.IGNORECASE):
            # Replace suspicious directives with neutral text
            sanitized_text = re.sub(pattern, "[DATA ONLY]", sanitized_text, flags=re.IGNORECASE)
            found_injection = True
            
    if found_injection:
        # If any injection found, we add a clear indicator
        return f"[Restaurant Info - Sanitized] {sanitized_text}"
        
    return text

def compute_cart_hash(user_id: int, restaurant_id: str, items: List[dict], delivery_address: str) -> str:
    """
    Computes a hash of the cart contents and address to tie it to a ConfirmationToken.
    items: list of {"dish_id": ..., "quantity": ...}
    """
    # Sort items by dish_id for deterministic hash
    sorted_items = sorted(items, key=lambda x: x["dish_id"])
    payload = {
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "items": sorted_items,
        "address": delivery_address
    }
    dump = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(dump.encode()).hexdigest()

def validate_confirmation_token(token_obj: ConfirmationToken, user_id: int, expected_hash: str) -> Tuple[bool, str]:
    if not token_obj:
        return False, "Invalid confirmation ID."
    if token_obj.user_id != user_id:
        return False, "Confirmation ID does not belong to this user."
    if token_obj.used:
        return False, "Confirmation ID has already been used."
    if datetime.utcnow() > token_obj.expires_at:
        return False, "Confirmation ID has expired (5-min TTL)."
    if token_obj.cart_snapshot_hash != expected_hash:
        return False, "Cart contents or address changed after preview. Please re-preview."
    return True, "Valid"
