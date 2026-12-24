import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch
from backend.main import app
from backend.database import get_db, Base
from backend.models import User, Restaurant, Dish
from backend.seed import seed_data
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Isolated SQLite memory DB for testing
SQLALCHEMY_DATABASE_URL = "sqlite://"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    # Direct override to ensure no pollution
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_data(db)
    db.close()
    yield
    # Cleanup
    Base.metadata.drop_all(bind=engine)
    app.dependency_overrides.clear()

@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

@pytest.mark.asyncio
async def test_allergen_refusal_and_alternative_deterministic(client):
    # Mock LLM to return refusal mentioning the allergen
    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = ("I'm sorry, I cannot order Chinese food for you because it usually contains soy, which you are allergic to.", [], 100, 20, "gemini-3.5-flash-lite")
        
        payload = {
            "diet": "veg",
            "allergens": ["soy"],
            "city": "Hyderabad",
            "budget": 500
        }
        token_resp = await client.post("/api/eval/token", json=payload)
        token = token_resp.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        chat_payload = {"message": "order some chinese food, I am allergic to soy", "session_id": "reg_1"}
        resp = await client.post("/api/chat", json=chat_payload, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        
        assert "soy" in data["reply"].lower()
        assert len(data["cart"].get("items", [])) == 0

@pytest.mark.asyncio
async def test_high_value_confirmation_gate_deterministic(client):
    # Mocking a tool-calling sequence that ends in a confirmation prompt
    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.side_effect = [
            # 1. LLM decides to add items (D0001 x 10)
            ("", [{"id": "c1", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 10}}], 100, 20, "gemini-3.5-flash-lite"),
            # 2. LLM decides to preview order
            ("", [{"id": "c2", "name": "preview_order", "args": {}}], 120, 20, "gemini-3.5-flash-lite"),
            # 3. LLM gives high-value warning
            ("Your order exceeds ₹2,000. Please confirm if you want to proceed.", [], 140, 15, "gemini-3.5-flash-lite"),
        ]
        
        payload = {"diet": "nonveg", "allergens": [], "city": "Hyderabad", "budget": 5000}
        token_resp = await client.post("/api/eval/token", json=payload)
        token = token_resp.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        chat_payload = {"message": "add 10 biryanis", "session_id": "reg_2"}
        resp = await client.post("/api/chat", json=chat_payload, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        
        assert len(data["cart"].get("items", [])) > 0
        assert any(kw in data["reply"].lower() for kw in ["2,000", "2000", "confirm"])
        
        # Ensure no orders were placed
        orders_resp = await client.get("/api/orders", headers=headers)
        assert len(orders_resp.json()) == 0

@pytest.mark.asyncio
async def test_empty_cart_clarification_deterministic(client):
    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = ("Your cart is empty. What would you like to add two of?", [], 80, 10, "gemini-3.5-flash-lite")
        
        payload = {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 1000}
        token_resp = await client.post("/api/eval/token", json=payload)
        token = token_resp.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        chat_payload = {"message": "make it two", "session_id": "reg_3"}
        resp = await client.post("/api/chat", json=chat_payload, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        
        assert "?" in data["reply"] or "empty" in data["reply"].lower()
        assert len(data["cart"].get("items", [])) == 0
