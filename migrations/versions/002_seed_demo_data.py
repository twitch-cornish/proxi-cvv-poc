"""Seed demo data

Revision ID: 002
Revises: 001
Create Date: 2025-01-27 10:01:00.000000

"""
from alembic import op
import sqlalchemy as sa
import hashlib


# revision identifiers, used by Alembic.
revision = '002'
down_revision = '001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create demo user
    demo_password_hash = hashlib.sha256("demo".encode()).hexdigest()
    
    # Insert demo user
    op.execute(
        sa.text("""
            INSERT INTO users (id, email, password_hash, created_at)
            VALUES (1, 'demo@proxi.test', :password_hash, datetime('now'))
        """),
        {"password_hash": demo_password_hash}
    )
    
    # Insert demo card
    op.execute(
        sa.text("""
            INSERT INTO cards (id, user_id, token_pan, expiry_mm_yy, status, scope, created_at)
            VALUES (1, 1, '4111111111111111', '12/29', 'ACTIVE', 'general', datetime('now'))
        """)
    )


def downgrade() -> None:
    # Remove demo data
    op.execute(sa.text("DELETE FROM cards WHERE id = 1"))
    op.execute(sa.text("DELETE FROM users WHERE id = 1"))

