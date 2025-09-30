"""
Card management tests
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db, Base
from app.auth import hash_password
from app.models import User, Card

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_cards.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    client = TestClient(app)
    yield client
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="module")
def demo_user():
    db = TestingSessionLocal()
    user = User(
        email="demo@proxi.test",
        password_hash=hash_password("demo")
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    db.delete(user)
    db.commit()
    db.close()

@pytest.fixture(scope="module")
def demo_card(demo_user):
    db = TestingSessionLocal()
    card = Card(
        user_id=demo_user.id,
        token_pan="4111111111111111",
        expiry_mm_yy="12/29",
        status="ACTIVE",
        scope="general"
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    yield card
    db.delete(card)
    db.commit()
    db.close()

def test_get_cards(client, demo_user, demo_card):
    """Test getting user's cards"""
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    response = client.get("/cards", headers={"Authorization": f"Bearer {token}"})
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == demo_card.id
    assert data[0]["token_pan"] == "4111111111111111"
    assert data[0]["status"] == "ACTIVE"

def test_rotate_card(client, demo_user, demo_card):
    """Test card rotation"""
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    response = client.post(f"/cards/{demo_card.id}/rotate", 
        headers={"Authorization": f"Bearer {token}"},
        json={}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "new_token_pan" in data
    assert data["new_token_pan"] != "4111111111111111"
    assert len(data["new_token_pan"]) == 16

def test_freeze_card(client, demo_user, demo_card):
    """Test card freeze/unfreeze"""
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    # Freeze card
    response = client.post(f"/cards/{demo_card.id}/freeze", 
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "FROZEN"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["old_status"] == "ACTIVE"
    assert data["new_status"] == "FROZEN"
    
    # Unfreeze card
    response = client.post(f"/cards/{demo_card.id}/freeze", 
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "ACTIVE"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["old_status"] == "FROZEN"
    assert data["new_status"] == "ACTIVE"

def test_freeze_card_invalid_status(client, demo_user, demo_card):
    """Test freeze card with invalid status"""
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    response = client.post(f"/cards/{demo_card.id}/freeze", 
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "INVALID"}
    )
    
    assert response.status_code == 400
    assert "must be ACTIVE or FROZEN" in response.json()["detail"]

def test_unauthorized_access(client):
    """Test accessing protected endpoints without token"""
    response = client.get("/cards")
    assert response.status_code == 401

