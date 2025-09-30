"""
CVV generation and validation tests
"""

import pytest
import time
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db, Base
from app.auth import hash_password, create_access_token
from app.models import User, Card
from app.cvv_service import generate_cvv, get_or_create_cvv_window, validate_cvv_for_detokenize

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_cvv.db"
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

def test_cvv_generation_deterministic():
    """Test that CVV generation is deterministic for same inputs"""
    window_start = datetime(2025, 1, 1, 12, 0, 0)
    
    cvv1 = generate_cvv(1, window_start)
    cvv2 = generate_cvv(1, window_start)
    
    assert cvv1 == cvv2
    assert len(cvv1) == 3
    assert cvv1.isdigit()

def test_cvv_generation_different_for_different_cards():
    """Test that different cards get different CVVs"""
    window_start = datetime(2025, 1, 1, 12, 0, 0)
    
    cvv1 = generate_cvv(1, window_start)
    cvv2 = generate_cvv(2, window_start)
    
    assert cvv1 != cvv2

def test_cvv_request_success(client, demo_user, demo_card):
    """Test successful CVV request"""
    # Get token
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    # Request CVV
    response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": demo_card.id, "pin": "1234"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "cvv" in data
    assert "expires_at" in data
    assert "window_seconds" in data
    assert len(data["cvv"]) == 3
    assert data["cvv"].isdigit()

def test_cvv_request_invalid_pin(client, demo_user, demo_card):
    """Test CVV request with invalid PIN"""
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": demo_card.id, "pin": "9999"}
    )
    
    assert response.status_code == 401
    assert "Invalid PIN" in response.json()["detail"]

def test_cvv_request_frozen_card(client, demo_user):
    """Test CVV request for frozen card"""
    db = TestingSessionLocal()
    frozen_card = Card(
        user_id=demo_user.id,
        token_pan="4000000000000000",
        expiry_mm_yy="12/29",
        status="FROZEN",
        scope="general"
    )
    db.add(frozen_card)
    db.commit()
    db.refresh(frozen_card)
    
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": frozen_card.id, "pin": "1234"}
    )
    
    assert response.status_code == 400
    assert "frozen" in response.json()["detail"].lower()
    
    db.delete(frozen_card)
    db.commit()
    db.close()

def test_detokenize_approved(client, demo_user, demo_card):
    """Test successful detokenize"""
    # Get CVV first
    db = TestingSessionLocal()
    cvv, _, _ = get_or_create_cvv_window(db, demo_card.id)
    db.close()
    
    response = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["approved"] is True
    assert data["auth_code"] == "P-APPROVED"
    assert data["reason"] is None

def test_detokenize_replay_protection(client, demo_user, demo_card):
    """Test replay protection"""
    # Get CVV first
    db = TestingSessionLocal()
    cvv, _, _ = get_or_create_cvv_window(db, demo_card.id)
    db.close()
    
    # First request should succeed
    response1 = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    assert response1.status_code == 200
    assert response1.json()["approved"] is True
    
    # Second request with same CVV should fail
    response2 = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-2",
        "amount_cents": 5678
    })
    assert response2.status_code == 200
    assert response2.json()["approved"] is False
    assert response2.json()["reason"] == "REPLAY_DETECTED"

def test_detokenize_invalid_cvv(client, demo_user, demo_card):
    """Test detokenize with invalid CVV"""
    response = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": "999",
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["approved"] is False
    assert data["reason"] == "CVV_INVALID"

def test_detokenize_card_not_found(client):
    """Test detokenize with non-existent card"""
    response = client.post("/detokenize", json={
        "token_pan": "9999999999999999",
        "expiry_mm_yy": "12/29",
        "cvv": "123",
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    
    assert response.status_code == 200
    data = response.json()
    assert data["approved"] is False
    assert data["reason"] == "CARD_NOT_FOUND"

