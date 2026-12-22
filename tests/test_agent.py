import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import sessionmaker

from backend.auth import create_access_token
from backend.database import Base, get_db
from backend.main import app
from backend.models import ChatMessage, Dish, Order, Restaurant, User

SQLALCHEMY_DATABASE_URL = "sqlite://"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    u1 = User(
        email="agent@test.com",
        city="Bengaluru",
        address="Indiranagar 100ft Rd",
        diet="veg",
        allergens=["peanut"],
        default_budget=1000,
    )
    u2 = User(
        email="other@test.com",
        city="Mumbai",
        address="Bandra West",
        diet="nonveg",
        allergens=[],
        default_budget=5000,
    )
    r1 = Restaurant(
        id="R001",
        name="Chaat Hub 1",
        city="Bengaluru",
        cuisine="South Indian",
        description="South Indian favourites in Bengaluru, cooked fresh.",
        lat=12.97,
        lng=77.59,
        rating=4.7,
        open_hours="10:00-23:00",
        is_open=True,
        price_band=2,
    )
    d1 = Dish(
        id="D0001",
        restaurant_id="R001",
        name="Mysore Masala Dosa",
        veg_type="veg",
        jain_friendly=False,
        spice_level=4,
        allergens=[],
        price=343,
        prep_minutes=10,
        rating=4.1,
    )
    d2 = Dish(
        id="D0008",
        restaurant_id="R001",
        name="Paneer Royal Platter",
        veg_type="veg",
        jain_friendly=True,
        spice_level=2,
        allergens=["dairy"],
        price=550,
        prep_minutes=15,
        rating=4.6,
    )
    db.add_all([u1, u2, r1, d1, d2])
    db.commit()
    db.close()
    yield
    app.dependency_overrides.clear()


client = TestClient(app)


def auth_headers(email="agent@test.com"):
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == email).first()
    db.close()
    token = create_access_token(data={"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_agent_clarifying_question():
    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = ("What cuisine or spice level would you like tonight?", [], 120, 14, "gemini-3.5-flash-lite")
        resp = client.post("/api/chat", json={"message": "something nice"}, headers=auth_headers())
        assert resp.status_code == 200
        data = resp.json()
        assert "cuisine" in data["reply"].lower()
        assert data["tool_calls"] == []
        assert data["cart"]["items"] == []
        assert data["usage"]["input_tokens"] == 120


def test_agent_multi_turn_edits_and_confirmation_gate():
    headers = auth_headers()
    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        # Turn 1: user asks for dosa -> add_to_cart D0001 -> preview_order -> ask for "yes"
        mock_llm.side_effect = [
            ("", [{"id": "c1", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 1}}], 100, 20, "gemini-3.5-flash-lite"),
            ("", [{"id": "c2", "name": "preview_order", "args": {}}], 120, 15, "gemini-3.5-flash-lite"),
            ("Cart preview: 1x Mysore Masala Dosa (₹343). Say yes to place your order.", [], 140, 18, "gemini-3.5-flash-lite"),
            # Turn 2: user says "make it two" -> update_mode=set, quantity=2 -> preview_order
            ("", [{"id": "c3", "name": "add_to_cart", "args": {"dish_id": "D0001", "quantity": 2, "update_mode": "set"}}], 150, 20, "gemini-3.5-flash-lite"),
            ("", [{"id": "c4", "name": "preview_order", "args": {}}], 170, 15, "gemini-3.5-flash-lite"),
            ("Updated to 2x Mysore Masala Dosa (₹686). Confirm with yes to place?", [], 190, 18, "gemini-3.5-flash-lite"),
        ]

        r1 = client.post("/api/chat", json={"message": "order Mysore Masala Dosa from R001"}, headers=headers)
        assert r1.status_code == 200
        d1 = r1.json()
        sid = d1["session_id"]
        assert len(d1["cart"]["items"]) == 1
        assert d1["cart"]["items"][0]["quantity"] == 1
        # Confirm place_order was NOT called before user said yes
        assert all(tc["name"] != "place_order" for tc in d1["tool_calls"])

        r2 = client.post("/api/chat", json={"message": "make it two", "session_id": sid}, headers=headers)
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["cart"]["items"][0]["quantity"] == 2
        assert d2["cart"]["subtotal"] == 686

        # Turn 3: user confirms "yes" -> place_order using confirmation_id from history
        # Extract the latest confirmation_id created by Turn 2 preview_order
        prev = client.post("/api/orders/preview", headers=headers).json()
        mock_llm.side_effect = [
            ("", [{"id": "c5", "name": "place_order", "args": {"confirmation_id": prev["confirmation_id"]}}], 200, 15, "gemini-3.5-flash-lite"),
            ("Order placed! Your Mysore Masala Dosa x2 is on the way.", [], 220, 18, "gemini-3.5-flash-lite"),
        ]
        r3 = client.post("/api/chat", json={"message": "yes", "session_id": sid}, headers=headers)
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["cart"]["items"] == []
        orders = client.get("/api/orders", headers=headers).json()
        assert len(orders) == 1
        assert orders[0]["total"] == 686


def test_chat_stream_sse_events_and_high_value_gate():
    headers = auth_headers("other@test.com")
    # Build > ₹2,000 cart via agent SSE stream and confirm place_order without confirm_high_value fails inside MCP
    client.post("/api/cart/items", json={"dish_id": "D0008", "quantity": 5}, headers=headers)  # ₹2,750
    prev = client.post("/api/orders/preview", headers=headers).json()
    assert prev["requires_extra_confirmation"] is True
    conf_id = prev["confirmation_id"]

    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.side_effect = [
            # Attempt without confirm_high_value -> MCP ToolError (is_error=True)
            ("", [{"id": "c1", "name": "place_order", "args": {"confirmation_id": conf_id, "confirm_high_value": False}}], 100, 20, "gemini-3.5-flash-lite"),
            # Second attempt with confirm_high_value=True succeeds
            ("", [{"id": "c2", "name": "place_order", "args": {"confirmation_id": conf_id, "confirm_high_value": True}}], 120, 20, "gemini-3.5-flash-lite"),
            ("High-value order placed!", [], 140, 10, "gemini-3.5-flash-lite"),
        ]
        with client.stream("POST", "/api/chat/stream", json={"message": "yes confirm high value"}, headers=headers) as resp:
            assert resp.status_code == 200
            raw_sse = "".join(resp.iter_text())

    assert "event: tool_start" in raw_sse
    assert "event: tool_result" in raw_sse
    assert '"is_error": true' in raw_sse  # First high-value call without confirm blocked cleanly
    assert "event: cart_updated" in raw_sse
    assert "event: order_status" in raw_sse
    assert "event: token" in raw_sse
    assert "event: done" in raw_sse


def test_groq_fallback_when_gemini_errors():
    headers = auth_headers()
    with patch("backend.agent.genie_agent._call_gemini_step", side_effect=RuntimeError("Gemini 429")), \
         patch("backend.agent.genie_agent._call_groq_step", new_callable=AsyncMock) as mock_groq:
        mock_groq.return_value = ("What spice level do you prefer?", [], 80, 12, "openai/gpt-oss-120b")
        r = client.post("/api/chat", json={"message": "order dinner"}, headers=headers)
        assert r.status_code == 200
        assert r.json()["usage"]["provider"] == "groq"
        assert r.json()["usage"]["model"] == "openai/gpt-oss-120b"


def test_chat_history_and_order_stream_isolation():
    db = TestingSessionLocal()
    u1 = db.query(User).filter(User.email == "agent@test.com").first()
    u2 = db.query(User).filter(User.email == "other@test.com").first()

    db.add(ChatMessage(user_id=u1.id, session_id="s_priv", role="user", content="Secret order"))
    order = Order(
        id="ORD_STREAM1",
        user_id=u1.id,
        restaurant_id="R001",
        status="PLACED",
        total=343,
        delivery_address="Indiranagar",
        eta_minutes=15,
        items_snapshot=[{"dish_id": "D0001", "name": "Mysore Masala Dosa", "quantity": 1, "price": 343}],
    )
    db.add(order)
    db.commit()
    uid1, uid2 = u1.id, u2.id
    db.close()

    t1 = create_access_token(data={"sub": str(uid1)})
    t2 = create_access_token(data={"sub": str(uid2)})

    # History isolation
    assert client.get("/api/chat/history?session_id=s_priv", headers={"Authorization": f"Bearer {t2}"}).json() == []
    assert len(client.get("/api/chat/history?session_id=s_priv", headers={"Authorization": f"Bearer {t1}"}).json()) == 1

    # G3 Order SSE stream auth (query param token) + user isolation
    r_ok = client.get(f"/api/orders/ORD_STREAM1/stream?token={t1}&once=true")
    assert r_ok.status_code == 200
    assert "event: order_status" in r_ok.text
    assert "ORD_STREAM1" in r_ok.text

    r_other = client.get(f"/api/orders/ORD_STREAM1/stream?token={t2}&once=true")
    assert r_other.status_code == 404


def test_preference_memory_injection():
    db = TestingSessionLocal()
    u1 = db.query(User).filter(User.email == "agent@test.com").first()
    db.add(
        Order(
            id="ORD_PAST1",
            user_id=u1.id,
            restaurant_id="R001",
            status="DELIVERED",
            total=343,
            delivery_address="Indiranagar",
            eta_minutes=15,
            items_snapshot=[{"dish_id": "D0001", "name": "Mysore Masala Dosa", "quantity": 1}],
        )
    )
    db.commit()

    with patch("backend.agent.genie_agent._call_gemini_step", new_callable=AsyncMock) as mock_llm:
        mock_llm.return_value = ("Your usual is Mysore Masala Dosa from Chaat Hub 1!", [], 90, 12, "gemini-3.5-flash-lite")
        r = client.post("/api/chat", json={"message": "order my usual"}, headers=auth_headers())
        assert r.status_code == 200
        # Verify system_text passed to Gemini actually included preference memory
        passed_system = mock_llm.call_args[0][1]
        assert "Chaat Hub 1: Mysore Masala Dosa (x1)" in passed_system
    db.close()
