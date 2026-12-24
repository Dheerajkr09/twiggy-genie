import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.main import app
from backend.database import Base, get_db
from backend.models import Restaurant, Dish, Order
from backend.simulator import get_order_status
from backend.seed import seed_data
from datetime import datetime, timedelta

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_commerce.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_data(db)
    db.close()
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

@pytest.fixture
def eval_token():
    resp = client.post("/api/eval/token", json={
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Bengaluru",
        "budget": 5000
    })
    return resp.json()["token"]

def test_commerce_flow(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    # 1. Search Restaurants
    resp = client.get("/api/restaurants?city=Bengaluru", headers=headers)
    assert resp.status_code == 200
    rests = resp.json()
    assert len(rests) > 0
    
    # 2. Get Menu
    rid = rests[0]["id"]
    resp = client.get(f"/api/restaurants/{rid}/menu", headers=headers)
    assert resp.status_code == 200
    menu_data = resp.json()
    
    # Find a safe dish
    safe_dish = next((d for d in menu_data["menu"] if d["safe_for_user"]), None)
    assert safe_dish is not None, "No safe dish found for veg user in Bengaluru"
    
    # 3. Add to Cart
    resp = client.post("/api/cart/items", json={"dish_id": safe_dish["id"], "quantity": 2}, headers=headers)
    assert resp.status_code == 200
    
    # 4. View Cart
    resp = client.get("/api/cart", headers=headers)
    assert resp.status_code == 200
    cart = resp.json()
    assert len(cart["items"]) == 1
    assert cart["items"][0]["quantity"] == 2
    
    # 5. Preview Order
    resp = client.post("/api/orders/preview", headers=headers)
    assert resp.status_code == 200
    preview = resp.json()
    conf_id = preview["confirmation_id"]
    
    # 6. Place Order
    resp = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert resp.status_code == 200
    order = resp.json()
    order_id = order["id"]
    assert order["status"] == "PLACED"
    
    # 7. Track Order
    resp = client.get(f"/api/orders/{order_id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "PLACED"

def test_guardrail_diet_violation(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    # Find a non-veg dish
    db = TestingSessionLocal()
    non_veg_dish = db.query(Dish).filter(Dish.veg_type == "nonveg").first()
    db.close()
    
    if non_veg_dish:
        # User is 'veg', should fail
        resp = client.post("/api/cart/items", json={"dish_id": non_veg_dish.id, "quantity": 1}, headers=headers)
        assert resp.status_code == 400
        assert "Diet mismatch" in resp.json()["detail"]

def test_closed_restaurant_violation(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    db = TestingSessionLocal()
    closed_rest = db.query(Restaurant).filter(Restaurant.is_open == False).first()
    if closed_rest and closed_rest.dishes:
        dish_id = closed_rest.dishes[0].id
        resp = client.post("/api/cart/items", json={"dish_id": dish_id, "quantity": 1}, headers=headers)
        assert resp.status_code == 400
        assert "is currently closed" in resp.json()["detail"]
    db.close()

def test_order_simulator_logic():
    # Deterministic test for simulator logic
    base_time = datetime.utcnow()
    order = Order(created_at=base_time, status="PLACED")
    
    assert get_order_status(order, base_time + timedelta(seconds=5)) == "PLACED"
    assert get_order_status(order, base_time + timedelta(seconds=15)) == "ACCEPTED"
    assert get_order_status(order, base_time + timedelta(seconds=40)) == "PREPARING"
    assert get_order_status(order, base_time + timedelta(seconds=60)) == "OUT_FOR_DELIVERY"
    assert get_order_status(order, base_time + timedelta(seconds=90)) == "DELIVERED"

def test_cancel_order_restriction(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    # Place an order
    db = TestingSessionLocal()
    safe_dish = db.query(Dish).join(Restaurant).filter(Restaurant.is_open == True, Dish.veg_type == "veg").first()
    db.close()
    
    client.post("/api/cart/items", json={"dish_id": safe_dish.id}, headers=headers)
    preview = client.post("/api/orders/preview", headers=headers).json()
    order = client.post("/api/orders", json={"confirmation_id": preview["confirmation_id"]}, headers=headers).json()
    order_id = order["id"]
    
    # Cancel it (currently PLACED, should work)
    resp = client.post(f"/api/orders/{order_id}/cancel", json={"reason": "Change of mind"}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "CANCELLED"

def test_regression_bug_2_custom_address(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    # 1. Add item
    db = TestingSessionLocal()
    dish = db.query(Dish).join(Restaurant).filter(Restaurant.is_open == True).first()
    db.close()
    client.post("/api/cart/items", json={"dish_id": dish.id}, headers=headers)
    
    # 2. Preview with custom address
    custom_addr = "MG Road 42"
    preview = client.post(f"/api/orders/preview?delivery_address={custom_addr}", headers=headers).json()
    conf_id = preview["confirmation_id"]
    assert preview["delivery_address"] == custom_addr
    
    # 3. Place order
    resp = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert resp.status_code == 200
    order = resp.json()
    assert order["delivery_address"] == custom_addr

def test_regression_bug_1_diet_bypass(eval_token):
    # User starts as veg
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    # 1. Add veg dish
    db = TestingSessionLocal()
    veg_dish = db.query(Dish).filter(Dish.veg_type == "veg").first()
    db.close()
    client.post("/api/cart/items", json={"dish_id": veg_dish.id}, headers=headers)
    
    # 2. Preview
    preview = client.post("/api/orders/preview", headers=headers).json()
    conf_id = preview["confirmation_id"]
    
    # 3. Change user profile to 'jain' (assuming the dish is NOT jain_friendly)
    # Let's find a dish that is veg but NOT jain
    db = TestingSessionLocal()
    veg_non_jain = db.query(Dish).filter(Dish.veg_type == "veg", Dish.jain_friendly == False).first()
    db.close()
    
    # Create a new user for this specific test to control state
    user_resp = client.post("/api/eval/token", json={"diet": "veg", "city": "Bengaluru", "budget": 1000})
    token = user_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    client.post("/api/cart/items", json={"dish_id": veg_non_jain.id}, headers=headers)
    preview = client.post("/api/orders/preview", headers=headers).json()
    conf_id = preview["confirmation_id"]
    
    # Now update profile to jain
    client.put("/api/profile", json={"diet": "jain"}, headers=headers)
    
    # 4. Try to place order - should fail due to diet mismatch (re-verified in place_order)
    resp = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert resp.status_code == 400
    assert "Guardrail violation" in resp.json()["detail"]

def test_regression_bug_4_search_and_cart(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    # 1. Bangalore normalization
    resp = client.get("/api/restaurants?city=Bangalore", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) > 0
    
    # 2. Max price filter (checking real dish prices)
    # Find a restaurant where ALL dishes are > 200
    # Actually, easier to find a max_price that excludes some restaurants
    resp = client.get("/api/restaurants?city=Bengaluru&max_price=100", headers=headers)
    assert resp.status_code == 200
    rests = resp.json()
    db = TestingSessionLocal()
    for r in rests:
        # Verify at least one dish is <= 100
        has_dish = db.query(Dish).filter(Dish.restaurant_id == r["id"], Dish.price <= 100).first()
        assert has_dish is not None
    db.close()
    
    # 3. Add to cart "set" quantity=0
    # First add something
    db = TestingSessionLocal()
    dish = db.query(Dish).join(Restaurant).filter(Restaurant.is_open == True).first()
    db.close()
    client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 5}, headers=headers)
    
    # Now set to 0
    resp = client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 0, "update_mode": "set"}, headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 0

def test_high_value_confirmation(eval_token):
    # Need a user with high budget
    user_resp = client.post("/api/eval/token", json={"diet": "nonveg", "city": "Bengaluru", "budget": 10000})
    token = user_resp.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Add many items to exceed 2000
    db = TestingSessionLocal()
    expensive_dish = db.query(Dish).filter(Dish.price > 500).first()
    db.close()
    
    client.post("/api/cart/items", json={"dish_id": expensive_dish.id, "quantity": 5}, headers=headers)
    preview = client.post("/api/orders/preview", headers=headers).json()
    assert preview["requires_extra_confirmation"] == True
    conf_id = preview["confirmation_id"]
    
    # Try place without confirm_high_value
    resp = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert resp.status_code == 400
    assert "confirm high value" in resp.json()["detail"]
    
    # Try with confirm_high_value
    resp = client.post("/api/orders", json={"confirmation_id": conf_id, "confirm_high_value": True}, headers=headers)
    assert resp.status_code == 200

def test_reused_confirmation_id(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    db = TestingSessionLocal()
    dish = db.query(Dish).join(Restaurant).filter(Restaurant.is_open == True).first()
    db.close()
    client.post("/api/cart/items", json={"dish_id": dish.id}, headers=headers)
    
    preview = client.post("/api/orders/preview", headers=headers).json()
    conf_id = preview["confirmation_id"]
    
    # Use once
    client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    
    # Use again
    resp = client.post("/api/orders", json={"confirmation_id": conf_id}, headers=headers)
    assert resp.status_code == 400
    assert "already been used" in resp.json()["detail"]

def test_search_restaurants_by_dish_name(eval_token):
    headers = {"Authorization": f"Bearer {eval_token}"}
    
    db = TestingSessionLocal()
    # 1. Test Search by Dish Name
    dish = db.query(Dish).first()
    dish_name = dish.name
    resp = client.get(f"/api/restaurants?query={dish_name}", headers=headers)
    assert resp.status_code == 200
    results = resp.json()
    assert any(r["id"] == dish.restaurant_id for r in results)

    # 2. Test Search by Cuisine
    rest = db.query(Restaurant).filter(Restaurant.cuisine.isnot(None)).first()
    if rest:
        resp = client.get(f"/api/restaurants?query={rest.cuisine}", headers=headers)
        assert resp.status_code == 200
        results_c = resp.json()
        assert any(r["id"] == rest.id for r in results_c)
    db.close()
