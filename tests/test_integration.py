"""
Integration tests for complete CVV flow
"""

import pytest
import time
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db, Base
from app.auth import hash_password
from app.models import User, Card

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_integration.db"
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

def test_complete_cvv_flow(client, demo_user, demo_card):
    """Test complete CVV flow: login -> request CVV -> detokenize -> expire"""
    # Step 1: Login
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    
    # Step 2: Get cards
    cards_response = client.get("/cards", headers={"Authorization": f"Bearer {token}"})
    assert cards_response.status_code == 200
    cards = cards_response.json()
    assert len(cards) > 0
    
    # Step 3: Request CVV
    cvv_response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": demo_card.id, "pin": "1234"}
    )
    assert cvv_response.status_code == 200
    cvv_data = cvv_response.json()
    cvv = cvv_data["cvv"]
    expires_at = cvv_data["expires_at"]
    
    # Step 4: Test detokenize (should be approved)
    detokenize_response = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    assert detokenize_response.status_code == 200
    detokenize_data = detokenize_response.json()
    assert detokenize_data["approved"] is True
    assert detokenize_data["auth_code"] == "P-APPROVED"
    
    # Step 5: Test replay protection (should be declined)
    replay_response = client.post("/detokenize", json={
        "token_pan": "4111111111111111",
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-2",
        "amount_cents": 5678
    })
    assert replay_response.status_code == 200
    replay_data = replay_response.json()
    assert replay_data["approved"] is False
    assert replay_data["reason"] == "REPLAY_DETECTED"
    
    # Step 6: Check metrics
    metrics_response = client.get("/metrics")
    assert metrics_response.status_code == 200
    metrics_data = metrics_response.json()
    assert metrics_data["total_requests"] >= 2
    assert metrics_data["approved_requests"] >= 1
    assert metrics_data["declined_requests"] >= 1

def test_card_rotation_flow(client, demo_user, demo_card):
    """Test card rotation and its effect on CVV"""
    # Login
    login_response = client.post("/auth/login", json={
        "email": "demo@proxi.test",
        "password": "demo"
    })
    token = login_response.json()["access_token"]
    
    # Get original token PAN
    cards_response = client.get("/cards", headers={"Authorization": f"Bearer {token}"})
    original_token_pan = cards_response.json()[0]["token_pan"]
    
    # Request CVV for original card
    cvv_response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": demo_card.id, "pin": "1234"}
    )
    cvv = cvv_response.json()["cvv"]
    
    # Test detokenize with original CVV (should work)
    detokenize_response = client.post("/detokenize", json={
        "token_pan": original_token_pan,
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-1",
        "amount_cents": 1234
    })
    assert detokenize_response.status_code == 200
    assert detokenize_response.json()["approved"] is True
    
    # Rotate card
    rotate_response = client.post(f"/cards/{demo_card.id}/rotate", 
        headers={"Authorization": f"Bearer {token}"},
        json={}
    )
    assert rotate_response.status_code == 200
    new_token_pan = rotate_response.json()["new_token_pan"]
    assert new_token_pan != original_token_pan
    
    # Try detokenize with old token PAN (should fail)
    old_detokenize_response = client.post("/detokenize", json={
        "token_pan": original_token_pan,
        "expiry_mm_yy": "12/29",
        "cvv": cvv,
        "merchant_id": "M-TEST-2",
        "amount_cents": 5678
    })
    assert old_detokenize_response.status_code == 200
    assert old_detokenize_response.json()["approved"] is False
    assert old_detokenize_response.json()["reason"] == "CARD_NOT_FOUND"
    
    # Request new CVV for rotated card
    new_cvv_response = client.post("/cvv/request", 
        headers={"Authorization": f"Bearer {token}"},
        json={"card_id": demo_card.id, "pin": "1234"}
    )
    assert new_cvv_response.status_code == 200
    new_cvv = new_cvv_response.json()["cvv"]
    
    # Test detokenize with new token PAN and new CVV (should work)
    new_detokenize_response = client.post("/detokenize", json={
        "token_pan": new_token_pan,
        "expiry_mm_yy": "12/29",
        "cvv": new_cvv,
        "merchant_id": "M-TEST-3",
        "amount_cents": 9999
    })
    assert new_detokenize_response.status_code == 200
    assert new_detokenize_response.json()["approved"] is True

