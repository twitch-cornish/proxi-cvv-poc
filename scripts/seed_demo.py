#!/usr/bin/env python3
"""
Python script to seed demo data for Proxi CVV PoC
"""

import sys
import os

# Add the app directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.database import SessionLocal, engine
from app.models import User, Card
from app.auth import hash_password
from app.database import Base

def seed_demo_data():
    """Seed demo user and card data"""
    print("🌱 Seeding demo data for Proxi CVV PoC...")
    
    # Create tables if they don't exist
    Base.metadata.create_all(bind=engine)
    print("📊 Database tables created")
    
    db = SessionLocal()
    
    try:
        # Check if demo user exists
        demo_user = db.query(User).filter(User.email == 'demo@proxi.test').first()
        
        if not demo_user:
            # Create demo user
            demo_user = User(
                email='demo@proxi.test',
                password_hash=hash_password('demo')
            )
            db.add(demo_user)
            db.commit()
            print('✅ Demo user created: demo@proxi.test / demo')
        else:
            print('ℹ️  Demo user already exists')
        
        # Check if demo card exists
        demo_card = db.query(Card).filter(Card.token_pan == '4111111111111111').first()
        
        if not demo_card:
            # Create demo card
            demo_card = Card(
                user_id=demo_user.id,
                token_pan='4111111111111111',
                expiry_mm_yy='12/29',
                status='ACTIVE',
                scope='general'
            )
            db.add(demo_card)
            db.commit()
            print('✅ Demo card created: 4111111111111111')
        else:
            print('ℹ️  Demo card already exists')
        
        print('🎉 Demo data seeding complete!')
        
    except Exception as e:
        print(f'❌ Error seeding data: {e}')
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    seed_demo_data()

