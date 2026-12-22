from sqlalchemy import Column, String, Integer, Float, Boolean, ForeignKey, DateTime, JSON, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from backend.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=True)
    hashed_password = Column(String, nullable=True)
    name = Column(String, nullable=True)
    
    # Profile fields
    city = Column(String, default="Bengaluru")
    address = Column(String, default="Default Address")
    lat = Column(Float, default=12.9680)
    lng = Column(Float, default=77.5871)
    diet = Column(String, default="nonveg") # veg, jain, eggetarian, nonveg
    allergens = Column(JSON, default=list, nullable=False) # list of strings
    default_budget = Column(Integer, default=2000)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user")
    confirmation_tokens = relationship("ConfirmationToken", back_populates="user")

class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True, index=True) # R001, R002...
    name = Column(String, index=True)
    city = Column(String, index=True)
    cuisine = Column(String)
    description = Column(Text)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean)
    price_band = Column(Integer)
    
    dishes = relationship("Dish", back_populates="restaurant")

class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True, index=True) # D0001, D0002...
    restaurant_id = Column(String, ForeignKey("restaurants.id"))
    name = Column(String, index=True)
    veg_type = Column(String) # veg, egg, nonveg
    jain_friendly = Column(Boolean)
    spice_level = Column(Integer)
    allergens = Column(JSON) # list of strings
    price = Column(Integer)
    prep_minutes = Column(Integer)
    rating = Column(Float)
    
    restaurant = relationship("Restaurant", back_populates="dishes")

class CartItem(Base):
    __tablename__ = "cart_items"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    dish_id = Column(String, ForeignKey("dishes.id"), nullable=False)
    quantity = Column(Integer, default=1)
    
    __table_args__ = (UniqueConstraint("user_id", "dish_id", name="uq_user_dish"),)

    user = relationship("User", back_populates="cart_items")
    dish = relationship("Dish")

class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True, index=True) # UUID or string ID
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False)
    status = Column(String) # PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED, CANCELLED
    total = Column(Integer)
    delivery_address = Column(String)
    eta_minutes = Column(Integer)
    items_snapshot = Column(JSON) # Snapshot of dishes ordered
    
    cancellation_reason = Column(Text, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="orders")
    restaurant = relationship("Restaurant")

class ConfirmationToken(Base):
    __tablename__ = "confirmation_tokens"
    id = Column(String, primary_key=True, index=True) # conf_<token>
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    cart_snapshot_hash = Column(String)
    subtotal = Column(Integer)
    delivery_address = Column(String, nullable=True)
    expires_at = Column(DateTime)
    used = Column(Boolean, default=False)
    high_value_confirmed = Column(Boolean, default=False)
    
    user = relationship("User", back_populates="confirmation_tokens")

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    session_id = Column(String, index=True, nullable=False)
    role = Column(String, nullable=False) # system, user, assistant, tool
    content = Column(Text, nullable=True)
    tool_calls_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")
