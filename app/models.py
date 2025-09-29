"""
Database models for the Proxi CVV PoC
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base

class User(Base):
    """User model for authentication"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)  # TODO: Use proper hashing in production
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    cards = relationship("Card", back_populates="user")

class Card(Base):
    """Card model representing tokenized PANs"""
    __tablename__ = "cards"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    token_pan = Column(String, unique=True, index=True, nullable=False)
    expiry_mm_yy = Column(String, nullable=False)  # Format: "MM/YY"
    status = Column(String, nullable=False, default="ACTIVE")  # ACTIVE/FROZEN/REVOKED
    scope = Column(String, nullable=False, default="general")  # general/merchant_locked/one_time
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="cards")
    cvv_windows = relationship("CVVWindow", back_populates="card")

class CVVWindow(Base):
    """CVV window model for time-based CVV generation"""
    __tablename__ = "cvv_windows"
    
    id = Column(Integer, primary_key=True, index=True)
    card_id = Column(Integer, ForeignKey("cards.id"), nullable=False)
    window_start = Column(DateTime(timezone=True), nullable=False)
    window_end = Column(DateTime(timezone=True), nullable=False)
    cvv_value_hash = Column(String, nullable=False)  # Hashed CVV for security
    used_flag = Column(Boolean, default=False)
    use_count = Column(Integer, default=0)  # Track usage for replay protection
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    card = relationship("Card", back_populates="cvv_windows")

class DetokenizeLog(Base):
    """Log of detokenize attempts for audit trail"""
    __tablename__ = "detokenize_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    token_pan = Column(String, nullable=False)
    cvv_trunc = Column(String, nullable=False)  # Last 4 digits for logging
    merchant_id = Column(String, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    result = Column(String, nullable=False)  # APPROVED/DECLINED
    reason = Column(String, nullable=True)  # Reason for decline
    client_ip = Column(String, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    # Additional fields for audit
    response_time_ms = Column(Integer, nullable=True)
    cvv_window_id = Column(Integer, ForeignKey("cvv_windows.id"), nullable=True)
