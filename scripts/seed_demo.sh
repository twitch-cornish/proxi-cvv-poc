#!/bin/bash

# Seed demo data script for Proxi CVV PoC

echo "🌱 Seeding demo data for Proxi CVV PoC..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Run migrations
echo "📊 Running database migrations..."
docker compose exec web alembic upgrade head

# Create demo user and card (if not exists)
echo "👤 Creating demo user and card..."
docker compose exec web python -c "
from app.database import SessionLocal, engine
from app.models import User, Card
from app.auth import hash_password
import sqlite3

# Create tables if they don't exist
from app.database import Base
Base.metadata.create_all(bind=engine)

db = SessionLocal()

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

db.close()
print('🎉 Demo data seeding complete!')
"

echo ""
echo "🚀 Demo credentials:"
echo "   Email: demo@proxi.test"
echo "   Password: demo"
echo "   Card Token: 4111111111111111"
echo "   PIN: 1234"
echo ""
echo "📖 Next steps:"
echo "   1. Visit http://localhost:8000/docs for API documentation"
echo "   2. Use the login endpoint to get a JWT token"
echo "   3. Try the CVV request and detokenize endpoints"
echo ""

