"""
Detokenize router - processor-style endpoint
"""

import logging
from fastapi import APIRouter, Request, HTTPException, status, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel

from ..database import get_db
from ..cvv_service import validate_cvv_for_detokenize
from ..auth import get_api_key_dependency

router = APIRouter()
logger = logging.getLogger(__name__)

class DetokenizeRequest(BaseModel):
    token_pan: str
    expiry_mm_yy: str
    cvv: str
    merchant_id: str
    amount_cents: int

class DetokenizeResponse(BaseModel):
    approved: bool
    auth_code: str = None
    reason: str = None

@router.post("/", response_model=DetokenizeResponse)
async def detokenize(
    request: DetokenizeRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key_dependency())
):
    """
    Mock processor endpoint for detokenize validation
    
    This simulates what a real payment processor would do:
    1. Validate the token PAN exists and is active
    2. Check the CVV is valid for the current time window
    3. Implement replay protection
    4. Return approval/decline decision
    
    Requires API key authentication via X-API-Key header
    """
    # Get client IP for logging
    client_ip = http_request.client.host if http_request.client else None
    
    logger.info(f"Detokenize request: {request.merchant_id}, amount: {request.amount_cents} cents")
    
    try:
        # Validate CVV and process request
        result = validate_cvv_for_detokenize(
            db=db,
            token_pan=request.token_pan,
            cvv=request.cvv,
            merchant_id=request.merchant_id,
            amount_cents=request.amount_cents,
            client_ip=client_ip
        )
        
        # Log the result
        if result["approved"]:
            logger.info(f"Transaction approved: {request.merchant_id}, {request.amount_cents} cents")
        else:
            logger.info(f"Transaction declined: {result['reason']}")
        
        return DetokenizeResponse(
            approved=result["approved"],
            auth_code=result.get("auth_code"),
            reason=result.get("reason")
        )
        
    except Exception as e:
        logger.error(f"Error processing detokenize request: {str(e)}")
        
        # Return decline for any processing errors
        return DetokenizeResponse(
            approved=False,
            reason="PROCESSING_ERROR"
        )

