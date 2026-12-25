import contextvars
import inspect
from typing import Literal, Optional, Tuple
try:
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    HAS_MCP_V2 = True
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer
    from mcp.server.fastmcp.exceptions import ToolError
    HAS_MCP_V2 = False
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.orm import Session
from backend.database import SessionLocal
from backend.models import User
from backend.commerce import (
    search_restaurants as commerce_search,
    get_menu as commerce_get_menu,
    add_to_cart as commerce_add_to_cart,
    view_cart as commerce_view_cart,
    preview_order as commerce_preview_order,
    place_order as commerce_place_order,
    track_order as commerce_track_order,
    cancel_order as commerce_cancel_order,
)
from backend.schemas import (
    SearchRestaurantsOut, MenuOut, CartOut, OrderPreviewOut, OrderOut
)

# ContextVars for per-request user isolation & optional in-process DB sharing (used by GenieAgent)
current_user_id: contextvars.ContextVar[int] = contextvars.ContextVar("current_user_id")
active_db_session: contextvars.ContextVar[Optional[Session]] = contextvars.ContextVar("active_db_session", default=None)

_TRANSPORT_SECURITY = TransportSecuritySettings(enable_dns_rebinding_protection=False)
_server_kwargs = {}
_init_params = inspect.signature(MCPServer.__init__).parameters
if "stateless_http" in _init_params:
    _server_kwargs["stateless_http"] = True
if "streamable_http_path" in _init_params:
    _server_kwargs["streamable_http_path"] = "/mcp"
if "transport_security" in _init_params:
    _server_kwargs["transport_security"] = _TRANSPORT_SECURITY

mcp_server = MCPServer("twiggy_genie", **_server_kwargs)


def get_db_user() -> Tuple[Session, User, bool]:
    """Resolve authenticated user and DB session; returns (db, user, owns_session)."""
    user_id = current_user_id.get()
    shared_db = active_db_session.get()
    if shared_db is not None:
        user = shared_db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ToolError("User not found")
        return shared_db, user, False

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ToolError("User not found")
        return db, user, True
    except Exception as e:
        db.close()
        if isinstance(e, ToolError):
            raise
        raise ToolError(f"Database error: {str(e)}")


@mcp_server.tool()
async def search_restaurants(
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    veg_only: bool = False,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    query: Optional[str] = None,
    only_open: bool = True
) -> SearchRestaurantsOut:
    """Search for restaurants with various filters."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_search(
            db, user, cuisine=cuisine, city=city, veg_only=veg_only,
            max_price=max_price, min_rating=min_rating,
            max_eta_minutes=max_eta_minutes, query=query, only_open=only_open
        )
        return SearchRestaurantsOut(restaurants=results)
    except Exception as e:
        raise ToolError(f"Error searching restaurants: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def get_menu(
    restaurant_id: str,
    safe_only: bool = False,
    spice_max: Optional[int] = None,
    max_price: Optional[int] = None
) -> MenuOut:
    """Get the menu of a specific restaurant."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_get_menu(
            db, user, restaurant_id, safe_only=safe_only,
            spice_max=spice_max, max_price=max_price
        )
        return MenuOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error getting menu: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    update_mode: Literal["add", "set"] = "add",
    replace_existing_restaurant: bool = False
) -> CartOut:
    """Add or update an item in the cart."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_add_to_cart(
            db, user, dish_id, quantity=quantity,
            update_mode=update_mode,
            replace_existing_restaurant=replace_existing_restaurant
        )
        return CartOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error adding to cart: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def view_cart() -> CartOut:
    """View the current cart."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_view_cart(db, user)
        return CartOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error viewing cart: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def preview_order(delivery_address: Optional[str] = None) -> OrderPreviewOut:
    """Preview the order before placing it."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_preview_order(db, user, delivery_address=delivery_address)
        return OrderPreviewOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error previewing order: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def place_order(confirmation_id: str, confirm_high_value: bool = False) -> OrderOut:
    """Place the order using a confirmation ID."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_place_order(
            db, user, confirmation_id, confirm_high_value=confirm_high_value
        )
        return OrderOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error placing order: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def track_order(order_id: str) -> OrderOut:
    """Track the status of an order."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_track_order(db, user, order_id)
        return OrderOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error tracking order: {str(e)}")
    finally:
        if owns_db:
            db.close()


@mcp_server.tool()
async def cancel_order(order_id: str, reason: Optional[str] = None) -> OrderOut:
    """Cancel an order."""
    db, user, owns_db = get_db_user()
    try:
        results = commerce_cancel_order(db, user, order_id, reason=reason)
        return OrderOut.model_validate(results)
    except Exception as e:
        raise ToolError(f"Error cancelling order: {str(e)}")
    finally:
        if owns_db:
            db.close()
