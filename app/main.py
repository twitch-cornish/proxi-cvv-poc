"""
Proxi Dynamic CVV PoC Backend

This is a proof-of-concept backend demonstrating Proxi's dynamic in-app CVV model.
NOT PCI COMPLIANT - for demonstration purposes only.
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .database import get_db, engine
from .models import Base
from .auth import verify_token
from .routers import auth, cards, cvv, detokenize, metrics

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Create tables on startup
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("Starting Proxi CVV PoC Backend")
    
    # Create database tables
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created")
    
    yield
    
    logger.info("Shutting down Proxi CVV PoC Backend")

# Initialize FastAPI app
app = FastAPI(
    title="Proxi Dynamic CVV PoC",
    description="Proof-of-concept backend for dynamic in-app CVV model",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for webapp integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security scheme
security = HTTPBearer()

# Include routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(cards.router, prefix="/cards", tags=["Cards"])
app.include_router(cvv.router, prefix="/cvv", tags=["CVV"])
app.include_router(detokenize.router, prefix="/detokenize", tags=["Detokenize"])
app.include_router(metrics.router, prefix="/metrics", tags=["Metrics"])

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "Proxi Dynamic CVV PoC",
        "status": "healthy",
        "version": "1.0.0",
        "warning": "This is a PoC and NOT PCI compliant"
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "database": "connected",
        "environment": os.getenv("ENVIRONMENT", "development")
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
