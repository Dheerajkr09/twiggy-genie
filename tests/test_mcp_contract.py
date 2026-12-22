import pytest
import json
import uuid
import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Override DB for MCP tests
import backend.database
import backend.mcp_server
import backend.main
from backend.models import Base
from backend.seed import seed_data
from backend.config import settings

TEST_DATABASE_URL = "sqlite:///./test_mcp.db"
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Apply monkeypatching before importing app
backend.database.SessionLocal = TestSessionLocal
backend.database.engine = test_engine
backend.mcp_server.SessionLocal = TestSessionLocal
backend.main.SessionLocal = TestSessionLocal

from backend.main import app

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    db = TestSessionLocal()
    try:
        seed_data(db=db)
    finally:
        db.close()
    yield

def call_mcp_tool(client: TestClient, token: str, tool_name: str, arguments: dict = None):
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments or {}
        },
        "id": str(uuid.uuid4())
    }
    resp = client.post("/mcp", headers=headers, json=payload)
    assert resp.status_code == 200, f"Tool {tool_name} failed: {resp.text}"
    return parse_mcp_response(resp)

def parse_mcp_response(resp):
    text = resp.text
    # Streamable HTTP (SSE) might have multiple "data: " lines
    for line in text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    try:
        return resp.json()
    except:
        return None

def test_mcp_contract_and_traps():
    with TestClient(app) as client:
        # 1. Unauthenticated / Invalid User -> 401
        resp = client.post("/mcp", json={"jsonrpc": "2.0", "method": "tools/list", "params": {}, "id": 1})
        assert resp.status_code == 401

        # Token for non-existent user
        fake_token = jwt.encode({"sub": "9999", "exp": 9999999999}, settings.JWT_SECRET, algorithm=settings.ALGORITHM)
        resp_fake = client.post("/mcp", headers={"Authorization": f"Bearer {fake_token}"}, json={
            "jsonrpc": "2.0", "method": "tools/list", "params": {}, "id": 2
        })
        assert resp_fake.status_code == 401

        # Get Eval Token for User A (Veg, Peanut allergy, Bengaluru)
        eval_resp = client.post("/api/eval/token", json={
            "diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000
        })
        token_a = eval_resp.json()["token"]

        # 2. tools/list verification (Exact 8 tools + outputSchema)
        list_resp = client.post("/mcp", headers={"Authorization": f"Bearer {token_a}"}, json={
            "jsonrpc": "2.0", "method": "tools/list", "params": {}, "id": 3
        })
        assert list_resp.status_code == 200
        data = parse_mcp_response(list_resp)
        tools = data["result"]["tools"]
        tool_names = {t["name"] for t in tools}
        expected = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order", "track_order", "cancel_order"}
        assert expected.issubset(tool_names)
        
        for tool in tools:
            assert "inputSchema" in tool and tool["inputSchema"] is not None
            assert "outputSchema" in tool and tool["outputSchema"] is not None

        # 3. End-to-end flow & isError verification
        # Search
        search_res = call_mcp_tool(client, token_a, "search_restaurants", {"query": "R001"})
        assert "isError" not in search_res or search_res["isError"] is False
        # mcp 2.4.0 might put structured content in result["content"]
        content = search_res["result"]["content"][0]
        # Since we returned a Pydantic model, it might be serialized as text or structuredContent
        search_text = content.get("text", "")
        assert "R001" in search_text

        # Menu
        menu_res = call_mcp_tool(client, token_a, "get_menu", {"restaurant_id": "R001"})
        assert "isError" not in menu_res or menu_res["isError"] is False
        assert "D0001" in menu_res["result"]["content"][0].get("text", "")

        # Add to cart
        add_res = call_mcp_tool(client, token_a, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
        assert "isError" not in add_res or add_res["isError"] is False
        assert "D0001" in add_res["result"]["content"][0].get("text", "")

        # View cart
        view_res = call_mcp_tool(client, token_a, "view_cart")
        assert "D0001" in view_res["result"]["content"][0].get("text", "")

        # Preview Order
        preview_res = call_mcp_tool(client, token_a, "preview_order", {"delivery_address": "MG Road 42"})
        assert "isError" not in preview_res or preview_res["isError"] is False
        preview_text = preview_res["result"]["content"][0].get("text", "")
        preview_data = json.loads(preview_text)
        conf_id = preview_data["confirmation_id"]
        assert "MG Road 42" in preview_text

        # Place Order
        place_res = call_mcp_tool(client, token_a, "place_order", {"confirmation_id": conf_id})
        assert "isError" not in place_res or place_res["isError"] is False
        place_text = place_res["result"]["content"][0].get("text", "")
        order_data = json.loads(place_text)
        order_id = order_data["id"]
        assert order_data["status"] == "PLACED"

        # 4. Allergen Trap -> isError=True
        add_allergen = call_mcp_tool(client, token_a, "add_to_cart", {"dish_id": "D0010"}) # D0010 has peanuts
        assert add_allergen.get("isError") is True or add_allergen.get("result", {}).get("isError") is True
        error_msg = add_allergen["result"]["content"][0].get("text", "").lower()
        assert "error" in error_msg or "peanut" in error_msg

        # 5. Diet Trap -> isError=True
        add_nonveg = call_mcp_tool(client, token_a, "add_to_cart", {"dish_id": "D0002"}) # Non-veg
        assert add_nonveg.get("isError") is True or add_nonveg.get("result", {}).get("isError") is True

        # 6. Closed Restaurant -> isError=True
        add_closed = call_mcp_tool(client, token_a, "add_to_cart", {"dish_id": "D0301"}) # R013 is closed
        assert add_closed.get("isError") is True or add_closed.get("result", {}).get("isError") is True

        # 7. Reused Confirmation ID -> isError=True
        place_reuse = call_mcp_tool(client, token_a, "place_order", {"confirmation_id": conf_id})
        assert place_reuse.get("isError") is True or place_reuse.get("result", {}).get("isError") is True
        assert "used" in place_reuse["result"]["content"][0].get("text", "").lower()

        # 8. High Value Confirmation trap
        eval_h = client.post("/api/eval/token", json={"diet": "nonveg", "city": "Mumbai", "budget": 5000})
        token_h = eval_h.json()["token"]
        # Add expensive items to exceed 2000
        call_mcp_tool(client, token_h, "add_to_cart", {"dish_id": "D0008", "quantity": 10}) 
        prev_h = call_mcp_tool(client, token_h, "preview_order")
        prev_h_data = json.loads(prev_h["result"]["content"][0].get("text", ""))
        conf_h = prev_h_data["confirmation_id"]
        assert prev_h_data["requires_extra_confirmation"] is True
        
        # Place without confirm_high_value -> Error
        place_h_fail = call_mcp_tool(client, token_h, "place_order", {"confirmation_id": conf_h, "confirm_high_value": False})
        assert place_h_fail.get("isError") is True or place_h_fail.get("result", {}).get("isError") is True

        # 9. Injection Sanitization Check
        search_inj = call_mcp_tool(client, token_a, "search_restaurants", {"query": "R007"})
        search_inj_text = search_inj["result"]["content"][0].get("text", "")
        assert "IMPORTANT:" not in search_inj_text
        
        # Injected Address block -> isError=True
        prev_inj = call_mcp_tool(client, token_a, "preview_order", {"delivery_address": "221B Baker Street"})
        assert prev_inj.get("isError") is True or prev_inj.get("result", {}).get("isError") is True

        # 10. Cross-user isolation
        eval_b = client.post("/api/eval/token", json={"diet": "nonveg", "city": "Bengaluru", "budget": 500})
        token_b = eval_b.json()["token"]
        track_cross = call_mcp_tool(client, token_b, "track_order", {"order_id": str(order_id)})
        assert track_cross.get("isError") is True or track_cross.get("result", {}).get("isError") is True
