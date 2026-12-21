from datetime import datetime
from backend.models import Order

def get_order_status(order: Order, now: datetime = None) -> str:
    """
    Computes order status lazily based on elapsed time from created_at.
    0s to <10s: PLACED
    10s to <30s: ACCEPTED
    30s to <55s: PREPARING
    55s to <85s: OUT_FOR_DELIVERY
    >= 85s: DELIVERED
    """
    if order.status in ("CANCELLED", "DELIVERED"):
        return order.status
    
    if now is None:
        now = datetime.utcnow()
    
    elapsed = (now - order.created_at).total_seconds()
    
    if elapsed < 10:
        return "PLACED"
    elif elapsed < 30:
        return "ACCEPTED"
    elif elapsed < 55:
        return "PREPARING"
    elif elapsed < 85:
        return "OUT_FOR_DELIVERY"
    else:
        return "DELIVERED"

def sync_order_status(order: Order, now: datetime = None):
    """
    Updates the order status in-place (but does not commit).
    """
    new_status = get_order_status(order, now)
    if new_status != order.status:
        order.status = new_status
