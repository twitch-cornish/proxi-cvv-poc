"""
CVV generation router
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ..database import get_db
from ..models import Card, User
from ..auth import get_current_user
from ..cvv_service import get_or_create_cvv_window

router = APIRouter()
logger = logging.getLogger(__name__)

class CVVRequest(BaseModel):
    card_id: int
    pin: str  # Simple PIN for PoC

class CVVResponse(BaseModel):
    cvv: str
    expires_at: str
    window_seconds: int

# In-memory rate limiting for PoC - TODO: Use Redis in production
request_counts = {}
PIN_STORAGE = {"1234": True}  # Demo PIN storage

@router.post("/request", response_model=CVVResponse)
async def request_cvv(
    request: CVVRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Request current dynamic CVV for a card
    
    Rate limited to 3 requests per minute per card for PoC
    """
    import time
    from datetime import datetime
    
    # Rate limiting check
    current_time = time.time()
    rate_key = f"{current_user.id}:{request.card_id}"
    
    if rate_key in request_counts:
        requests, last_reset = request_counts[rate_key]
        if current_time - last_reset < 60:  # 1 minute window
            if requests >= 3:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded: 3 requests per minute per card"
                )
            request_counts[rate_key] = (requests + 1, last_reset)
        else:
            request_counts[rate_key] = (1, current_time)
    else:
        request_counts[rate_key] = (1, current_time)
    
    # Validate PIN (demo implementation)
    if request.pin not in PIN_STORAGE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid PIN"
        )
    
    # Verify card ownership
    card = db.query(Card).filter(
        Card.id == request.card_id,
        Card.user_id == current_user.id
    ).first()
    
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found"
        )
    
    if card.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Card is {card.status.lower()}"
        )
    
    try:
        # Generate or get existing CVV for current window
        cvv, window_start, window_end = get_or_create_cvv_window(db, card.id)
        
        logger.info(f"CVV generated for card {card.id}, user {current_user.id}")
        # Note: Not logging the actual CVV value for security
        
        return CVVResponse(
            cvv=cvv,
            expires_at=window_end.isoformat() + "Z",
            window_seconds=60  # CVV_WINDOW_SECONDS
        )
        
    except Exception as e:
        logger.error(f"Error generating CVV: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate CVV"
        )

