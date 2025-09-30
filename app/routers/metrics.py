"""
Metrics and monitoring router
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel

from ..database import get_db
from ..models import DetokenizeLog

router = APIRouter()

class MetricsResponse(BaseModel):
    total_requests: int
    approved_requests: int
    declined_requests: int
    success_rate: float
    top_decline_reasons: list

@router.get("/", response_model=MetricsResponse)
async def get_metrics(db: Session = Depends(get_db)):
    """
    Get basic metrics for dashboarding
    
    Returns counts of successful/failed detokenize attempts
    """
    # Get total requests
    total_requests = db.query(func.count(DetokenizeLog.id)).scalar() or 0
    
    # Get approved requests
    approved_requests = db.query(func.count(DetokenizeLog.id)).filter(
        DetokenizeLog.result == "APPROVED"
    ).scalar() or 0
    
    # Get declined requests
    declined_requests = total_requests - approved_requests
    
    # Calculate success rate
    success_rate = (approved_requests / total_requests * 100) if total_requests > 0 else 0.0
    
    # Get top decline reasons
    decline_reasons = db.query(
        DetokenizeLog.reason,
        func.count(DetokenizeLog.id).label('count')
    ).filter(
        DetokenizeLog.result == "DECLINED",
        DetokenizeLog.reason.isnot(None)
    ).group_by(DetokenizeLog.reason).order_by(func.count(DetokenizeLog.id).desc()).limit(5).all()
    
    top_decline_reasons = [
        {"reason": reason, "count": count}
        for reason, count in decline_reasons
    ]
    
    return MetricsResponse(
        total_requests=total_requests,
        approved_requests=approved_requests,
        declined_requests=declined_requests,
        success_rate=round(success_rate, 2),
        top_decline_reasons=top_decline_reasons
    )

