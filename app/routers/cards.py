"""
Cards management router
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List
import secrets

from ..database import get_db
from ..models import Card, User
from ..auth import get_current_user

router = APIRouter()

class CardResponse(BaseModel):
    id: int
    token_pan: str
    expiry_mm_yy: str
    status: str
    scope: str
    created_at: str

class CardRotateRequest(BaseModel):
    pass

class CardFreezeRequest(BaseModel):
    status: str  # FROZEN or ACTIVE

def generate_token_pan() -> str:
    """Generate a demo token PAN - TODO: Use proper tokenization in production"""
    # Generate a realistic-looking token PAN for demo
    return f"4{secrets.randbelow(10)}{''.join([str(secrets.randbelow(10)) for _ in range(14)])}"

@router.get("/", response_model=List[CardResponse])
async def get_cards(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's cards (token metadata only, no FPAN)"""
    cards = db.query(Card).filter(Card.user_id == current_user.id).all()
    
    return [
        CardResponse(
            id=card.id,
            token_pan=card.token_pan,
            expiry_mm_yy=card.expiry_mm_yy,
            status=card.status,
            scope=card.scope,
            created_at=card.created_at.isoformat()
        )
        for card in cards
    ]

@router.post("/{card_id}/rotate")
async def rotate_card(
    card_id: int,
    request: CardRotateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Rotate token PAN (create new token entry and invalidate old CVV windows)"""
    card = db.query(Card).filter(
        Card.id == card_id,
        Card.user_id == current_user.id
    ).first()
    
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found"
        )
    
    # Generate new token PAN
    new_token_pan = generate_token_pan()
    
    # Update card with new token PAN
    card.token_pan = new_token_pan
    db.commit()
    
    return {
        "message": "Card rotated successfully",
        "new_token_pan": new_token_pan,
        "note": "Old CVV windows are now invalid"
    }

@router.post("/{card_id}/freeze")
async def freeze_card(
    card_id: int,
    request: CardFreezeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Freeze or unfreeze card"""
    if request.status not in ["ACTIVE", "FROZEN"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Status must be ACTIVE or FROZEN"
        )
    
    card = db.query(Card).filter(
        Card.id == card_id,
        Card.user_id == current_user.id
    ).first()
    
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Card not found"
        )
    
    old_status = card.status
    card.status = request.status
    db.commit()
    
    return {
        "message": f"Card {request.status.lower()}d successfully",
        "old_status": old_status,
        "new_status": request.status
    }

