import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.main import app
from backend.database import Base, get_db
from backend.models import User

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

@pytest.fixture(autouse=True)
def setup_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    app.dependency_overrides.clear()

client = TestClient(app)

def test_signup_and_login():
    # Test Signup
    response = client.post(
        "/api/auth/signup",
        json={
            "email": "test@example.com",
            "password": "password123",
            "city": "Bengaluru",
            "diet": "non-veg",
            "allergens": ["Peanut "],
            "default_budget": 500
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "token" in data
    assert data["user"]["email"] == "test@example.com"
    assert data["user"]["diet"] == "nonveg"  # Normalized
    assert data["user"]["allergens"] == ["peanut"] # Normalized
    
    token = data["token"]
    
    # Test Duplicate Signup
    response = client.post(
        "/api/auth/signup",
        json={"email": "test@example.com", "password": "password", "city": "Delhi"}
    )
    assert response.status_code == 400
    
    # Test Login
    response = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert "token" in response.json()
    
    # Test Login Fail
    response = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "wrongpassword"}
    )
    assert response.status_code == 401

def test_profile_management():
    # Signup
    signup_res = client.post(
        "/api/auth/signup",
        json={"email": "profile@example.com", "password": "password", "city": "Mumbai"}
    )
    token = signup_res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Get Profile
    response = client.get("/api/profile", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Mumbai"
    assert data["lat"] == 19.0590
    
    # Update Profile (City Change)
    response = client.put(
        "/api/profile",
        headers=headers,
        json={"city": "Delhi"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Delhi"
    assert data["lat"] == 28.6225 # Centroid updated
    
    # Update Profile (Custom Lat/Lng)
    response = client.put(
        "/api/profile",
        headers=headers,
        json={"lat": 10.0, "lng": 20.0}
    )
    assert response.status_code == 200
    assert response.json()["lat"] == 10.0

def test_eval_token_and_isolation():
    # User A
    res_a = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["dairy"], "city": "Bengaluru", "budget": 300}
    )
    assert res_a.status_code == 200
    token_a = res_a.json()["token"]
    
    # User B
    res_b = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["gluten"], "city": "Mumbai", "budget": 1000}
    )
    assert res_b.status_code == 200
    token_b = res_b.json()["token"]
    
    # Verify User A Profile
    profile_a = client.get("/api/profile", headers={"Authorization": f"Bearer {token_a}"}).json()
    assert profile_a["diet"] == "veg"
    assert profile_a["allergens"] == ["dairy"]
    assert profile_a["default_budget"] == 300
    
    # Verify User B Profile
    profile_b = client.get("/api/profile", headers={"Authorization": f"Bearer {token_b}"}).json()
    assert profile_b["diet"] == "jain"
    assert profile_b["allergens"] == ["gluten"]
    assert profile_b["default_budget"] == 1000
    
    # Token Isolation check
    assert token_a != token_b
    assert profile_a["id"] != profile_b["id"]

def test_unauthorized():
    response = client.get("/api/profile")
    assert response.status_code == 401
    
    response = client.get("/api/profile", headers={"Authorization": "Bearer invalidtoken"})
    assert response.status_code == 401
