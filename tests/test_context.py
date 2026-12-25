import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from backend.main import app
from backend.database import Base, get_db
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models import User
from backend.auth import create_access_token
from datetime import datetime
from backend.context_helper import _WEATHER_CACHE

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_context.db"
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
    user = User(email="context@test.com", city="Bengaluru", lat=12.97, lng=77.59, diet="veg")
    db.add(user)
    db.commit()
    db.close()
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

@pytest.fixture
def auth_headers():
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "context@test.com").first()
    token = create_access_token(data={"sub": str(user.id)})
    db.close()
    return {"Authorization": f"Bearer {token}"}

@pytest.mark.asyncio
@patch("backend.context_helper.httpx.AsyncClient.get")
async def test_get_suggestions_context(mock_get, auth_headers):
    # Mock Weather API response
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "current_weather": {
            "temperature": 25.5,
            "weathercode": 0 # Clear
        }
    }
    mock_get.return_value = mock_resp

    # Use a fixed time for testing
    with patch("backend.context_helper.get_ist_now") as mock_time:
        mock_time.return_value = datetime(2023, 1, 1, 13, 0) # Lunch time
        
        resp = client.get("/api/suggestions/context", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["city"] == "Bengaluru"
        assert data["time_slot"] == "Lunch"
        assert data["weather"] == "Clear"
        assert "lunch" in data["suggested_prompt"].lower()
        assert "vegetarian" in data["suggested_prompt"].lower()

@pytest.mark.asyncio
@patch("backend.context_helper.httpx.AsyncClient.get")
async def test_weather_timeout_fallback(mock_get, auth_headers):
    # Clear cache to avoid persistence from previous test
    _WEATHER_CACHE.clear()
    # Mock timeout
    mock_get.side_effect = Exception("Timeout")

    with patch("backend.context_helper.get_ist_now") as mock_time:
        mock_time.return_value = datetime(2023, 1, 1, 20, 0) # Dinner time
        
        resp = client.get("/api/suggestions/context", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["weather"] == "Clear" # Default fallback
        assert data["temperature_c"] is None
        assert "dinner" in data["suggested_prompt"].lower()

@pytest.mark.asyncio
@patch("backend.context_helper.httpx.AsyncClient.get")
async def test_profile_city_and_budget_updates_context(mock_get, auth_headers):
    _WEATHER_CACHE.clear()
    # Update profile city to Hyderabad and budget to 350
    upd = client.put("/api/profile", json={"city": "Hyderabad", "default_budget": 350}, headers=auth_headers)
    assert upd.status_code == 200
    profile = upd.json()
    assert profile["city"] == "Hyderabad"
    assert profile["default_budget"] == 350
    assert round(profile["lat"], 4) == 17.3892
    assert round(profile["lng"], 4) == 78.4804

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "current_weather": {
            "temperature": 28.4,
            "weathercode": 0
        }
    }
    mock_get.return_value = mock_resp

    with patch("backend.context_helper.get_ist_now") as mock_time:
        mock_time.return_value = datetime(2023, 1, 1, 13, 0) # Lunch time
        resp = client.get("/api/suggestions/context", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["city"] == "Hyderabad"
        assert data["weather"] == "Clear"
        assert data["temperature_c"] == 28.4
        assert data["default_budget"] == 350
        assert "350" in data["suggested_prompt"]
