"""
CVV generation and validation service
"""

import os
import hashlib
import hmac
import time
from datetime import datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy.orm import Session
from sqlalchemy import and_

from .models import Card, CVVWindow, DetokenizeLog

# CVV configuration
CVV_SECRET = os.getenv("CVV_SECRET", "demo-cvv-secret-change-in-production")
CVV_WINDOW_SECONDS = int(os.getenv("CVV_WINDOW_SECONDS", "60"))
CVV_LENGTH = 3

def generate_cvv(card_id: int, window_start: datetime) -> str:
    """
    Generate deterministic CVV for a card and time window
    
    Args:
        card_id: Card ID
        window_start: Start of the CVV window
        
    Returns:
        3-digit CVV string
    """
    # Create deterministic input for CVV generation
    # TODO: In production, use HSM or secure key derivation
    input_data = f"{card_id}:{window_start.timestamp()}:{CVV_SECRET}"
    
    # Generate hash
    hash_value = hashlib.sha256(input_data.encode()).hexdigest()
    
    # Extract CVV from hash (last 3 characters, convert to digits)
    cvv_str = ""
    for char in hash_value[-6:]:  # Take last 6 hex chars for more entropy
        if char.isdigit():
            cvv_str += char
        else:
            cvv_str += str(ord(char) % 10)
    
    # Ensure we have exactly 3 digits
    cvv = cvv_str[:CVV_LENGTH].zfill(CVV_LENGTH)
    return cvv

def hash_cvv(cvv: str, window_start: datetime) -> str:
    """Hash CVV for storage"""
    # TODO: Use HMAC with proper salt in production
    salt = f"{window_start.timestamp()}:{CVV_SECRET}"
    return hashlib.sha256(f"{cvv}:{salt}".encode()).hexdigest()

def verify_cvv_hash(cvv: str, stored_hash: str, window_start: datetime) -> bool:
    """Verify CVV against stored hash"""
    expected_hash = hash_cvv(cvv, window_start)
    return hmac.compare_digest(expected_hash, stored_hash)

def get_current_window() -> Tuple[datetime, datetime]:
    """Get current CVV window boundaries"""
    now = datetime.utcnow()
    window_start = now.replace(second=0, microsecond=0)
    
    # Align to window boundaries
    window_offset = (now.second % CVV_WINDOW_SECONDS)
    window_start = window_start.replace(second=now.second - window_offset)
    window_end = window_start + timedelta(seconds=CVV_WINDOW_SECONDS)
    
    return window_start, window_end

def get_or_create_cvv_window(db: Session, card_id: int) -> Tuple[str, datetime, datetime]:
    """
    Get or create CVV window for a card
    
    Returns:
        Tuple of (cvv, window_start, window_end)
    """
    window_start, window_end = get_current_window()
    
    # Check if window already exists
    existing_window = db.query(CVVWindow).filter(
        and_(
            CVVWindow.card_id == card_id,
            CVVWindow.window_start == window_start
        )
    ).first()
    
    if existing_window:
        # Generate the same CVV for this window
        cvv = generate_cvv(card_id, window_start)
        return cvv, window_start, window_end
    
    # Create new window
    cvv = generate_cvv(card_id, window_start)
    cvv_hash = hash_cvv(cvv, window_start)
    
    window = CVVWindow(
        card_id=card_id,
        window_start=window_start,
        window_end=window_end,
        cvv_value_hash=cvv_hash
    )
    
    db.add(window)
    db.commit()
    
    return cvv, window_start, window_end

def validate_cvv_for_detokenize(
    db: Session,
    token_pan: str,
    cvv: str,
    merchant_id: str,
    amount_cents: int,
    client_ip: Optional[str] = None
) -> dict:
    """
    Validate CVV for detokenize request
    
    Returns:
        Dict with approval status and details
    """
    start_time = time.time()
    
    # Find card
    card = db.query(Card).filter(Card.token_pan == token_pan).first()
    if not card:
        return {
            "approved": False,
            "reason": "CARD_NOT_FOUND",
            "auth_code": None
        }
    
    # Check card status
    if card.status != "ACTIVE":
        return {
            "approved": False,
            "reason": f"CARD_{card.status}",
            "auth_code": None
        }
    
    # Find valid CVV window (current and previous for tolerance)
    now = datetime.utcnow()
    tolerance = timedelta(seconds=CVV_WINDOW_SECONDS)  # Allow one window back
    
    valid_windows = db.query(CVVWindow).filter(
        and_(
            CVVWindow.card_id == card.id,
            CVVWindow.window_start >= now - tolerance,
            CVVWindow.window_end > now - tolerance
        )
    ).all()
    
    # Check CVV against valid windows
    cvv_valid = False
    used_window = None
    
    for window in valid_windows:
        if verify_cvv_hash(cvv, window.cvv_value_hash, window.window_start):
            cvv_valid = True
            used_window = window
            break
    
    if not cvv_valid:
        # Log failed attempt
        log_detokenize_attempt(
            db, token_pan, cvv[-4:], merchant_id, amount_cents,
            "DECLINED", "CVV_INVALID", client_ip, 
            int((time.time() - start_time) * 1000)
        )
        return {
            "approved": False,
            "reason": "CVV_INVALID",
            "auth_code": None
        }
    
    # Check for replay protection
    if used_window.use_count >= 1:  # Allow single use for PoC
        log_detokenize_attempt(
            db, token_pan, cvv[-4:], merchant_id, amount_cents,
            "DECLINED", "REPLAY_DETECTED", client_ip,
            int((time.time() - start_time) * 1000)
        )
        return {
            "approved": False,
            "reason": "REPLAY_DETECTED",
            "auth_code": None
        }
    
    # Mark as used
    used_window.use_count += 1
    used_window.used_flag = True
    db.commit()
    
    # Log successful attempt
    log_detokenize_attempt(
        db, token_pan, cvv[-4:], merchant_id, amount_cents,
        "APPROVED", None, client_ip,
        int((time.time() - start_time) * 1000),
        used_window.id
    )
    
    # Simulate processing delay
    time.sleep(0.05)  # 50ms delay
    
    return {
        "approved": True,
        "reason": None,
        "auth_code": "P-APPROVED"
    }

def log_detokenize_attempt(
    db: Session,
    token_pan: str,
    cvv_trunc: str,
    merchant_id: str,
    amount_cents: int,
    result: str,
    reason: Optional[str],
    client_ip: Optional[str],
    response_time_ms: int,
    cvv_window_id: Optional[int] = None
):
    """Log detokenize attempt for audit trail"""
    log_entry = DetokenizeLog(
        token_pan=token_pan,
        cvv_trunc=cvv_trunc,
        merchant_id=merchant_id,
        amount_cents=amount_cents,
        result=result,
        reason=reason,
        client_ip=client_ip,
        response_time_ms=response_time_ms,
        cvv_window_id=cvv_window_id
    )
    
    db.add(log_entry)
    db.commit()

