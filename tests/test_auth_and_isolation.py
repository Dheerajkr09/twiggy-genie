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
            "name": "Test User",
            "password": "StrongPass@123",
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
    assert data["user"]["name"] == "Test User"
    assert data["user"]["diet"] == "nonveg"  # Normalized
    assert data["user"]["allergens"] == ["peanut"] # Normalized
    
    token = data["token"]
    
    # Test Duplicate Signup (Mixed Case)
    response = client.post(
        "/api/auth/signup",
        json={"email": "TEST@example.com", "password": "StrongPass@123", "city": "Delhi"}
    )
    assert response.status_code == 400
    
    # Test Login
    response = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "StrongPass@123"}
    )
    assert response.status_code == 200
    assert "token" in response.json()
    
    # Test Login (Mixed Case Email)
    response = client.post(
        "/api/auth/login",
        json={"email": "TEST@EXAMPLE.com", "password": "StrongPass@123"}
    )
    assert response.status_code == 200

    # Test Login Fail
    response = client.post(
        "/api/auth/login",
        json={"email": "test@example.com", "password": "WrongPass@123"}
    )
    assert response.status_code == 401

def test_profile_management():
    # Signup
    signup_res = client.post(
        "/api/auth/signup",
        json={"email": "profile@example.com", "password": "StrongPass@123", "city": "Mumbai", "name": "Profile User"}
    )
    token = signup_res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Get Profile
    response = client.get("/api/profile", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Mumbai"
    assert data["name"] == "Profile User"
    assert data["lat"] == 19.0590
    
    # Update Profile (Name & City Change)
    response = client.put(
        "/api/profile",
        headers=headers,
        json={"city": "Delhi", "name": "Updated Name"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["city"] == "Delhi"
    assert data["name"] == "Updated Name"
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

def test_password_security():
    base_user = {
        "email": "security@example.com",
        "city": "Bengaluru",
        "name": "Security User"
    }
    
    # Too short
    res = client.post("/api/auth/signup", json={**base_user, "password": "Short1!"})
    assert res.status_code == 422
    
    # No uppercase
    res = client.post("/api/auth/signup", json={**base_user, "password": "lowercase1!"})
    assert res.status_code == 422
    
    # No lowercase
    res = client.post("/api/auth/signup", json={**base_user, "password": "UPPERCASE1!"})
    assert res.status_code == 422
    
    # No digit
    res = client.post("/api/auth/signup", json={**base_user, "password": "NoDigit@!"})
    assert res.status_code == 422
    
    # No special char
    res = client.post("/api/auth/signup", json={**base_user, "password": "NoSpecial1"})
    assert res.status_code == 422
    
    # Has space
    res = client.post("/api/auth/signup", json={**base_user, "password": "Has Space1!"})
    assert res.status_code == 422
    
    # Email in password
    res = client.post("/api/auth/signup", json={**base_user, "password": "security@123A!"})
    assert res.status_code == 422
    
    # Name in password
    res = client.post("/api/auth/signup", json={**base_user, "password": "SecurityUser1!"})
    assert res.status_code == 422

def test_name_validation():
    base_user = {
        "email": "name@example.com",
        "password": "StrongPass@123",
        "city": "Bengaluru"
    }
    
    # Invalid chars
    res = client.post("/api/auth/signup", json={**base_user, "name": "Name<script>"})
    assert res.status_code == 422
    
    # Numbers only
    res = client.post("/api/auth/signup", json={**base_user, "name": "12345"})
    assert res.status_code == 422
    
    # Too short
    res = client.post("/api/auth/signup", json={**base_user, "name": "A"})
    assert res.status_code == 422
    
    # Space-padded 1-char name
    res = client.post("/api/auth/signup", json={**base_user, "name": " A "})
    assert res.status_code == 422

def test_login_edge_cases():
    # Blank password
    res = client.post("/api/auth/login", json={"email": "test@example.com", "password": "   "})
    assert res.status_code == 422

def test_password_length_limit():
    base_user = {"email": "longpwd@example.com", "city": "Bengaluru", "name": "Long Pwd"}
    # 73 bytes password (using emoji which takes 4 bytes)
    # "A" * 69 + "🚀" = 69 + 4 = 73 bytes
    long_pwd = "A" * 69 + "🚀"
    res = client.post("/api/auth/signup", json={**base_user, "password": long_pwd})
    assert res.status_code == 422

def test_login_rate_limiting():
    email = "limit@example.com"
    # Signup first
    client.post("/api/auth/signup", json={
        "email": email, "password": "StrongPass@123", "city": "Bengaluru", "name": "Limit User"
    })
    
    # 5 failed attempts
    for _ in range(5):
        res = client.post("/api/auth/login", json={"email": email, "password": "WrongPass@123"})
        assert res.status_code == 401
    
    # 6th attempt should be rate limited
    res = client.post("/api/auth/login", json={"email": email, "password": "StrongPass@123"})
    assert res.status_code == 429
    assert "Too many failed login attempts" in res.json()["detail"]
