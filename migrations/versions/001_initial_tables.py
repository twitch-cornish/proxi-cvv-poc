"""Initial tables

Revision ID: 001
Revises: 
Create Date: 2025-01-27 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create users table
    op.create_table('users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('password_hash', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_id'), 'users', ['id'], unique=False)
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    
    # Create cards table
    op.create_table('cards',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('token_pan', sa.String(), nullable=False),
        sa.Column('expiry_mm_yy', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('scope', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cards_id'), 'cards', ['id'], unique=False)
    op.create_index(op.f('ix_cards_token_pan'), 'cards', ['token_pan'], unique=True)
    
    # Create cvv_windows table
    op.create_table('cvv_windows',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('card_id', sa.Integer(), nullable=False),
        sa.Column('window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('window_end', sa.DateTime(timezone=True), nullable=False),
        sa.Column('cvv_value_hash', sa.String(), nullable=False),
        sa.Column('used_flag', sa.Boolean(), nullable=True),
        sa.Column('use_count', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['card_id'], ['cards.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cvv_windows_id'), 'cvv_windows', ['id'], unique=False)
    
    # Create detokenize_logs table
    op.create_table('detokenize_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('token_pan', sa.String(), nullable=False),
        sa.Column('cvv_trunc', sa.String(), nullable=False),
        sa.Column('merchant_id', sa.String(), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('result', sa.String(), nullable=False),
        sa.Column('reason', sa.String(), nullable=True),
        sa.Column('client_ip', sa.String(), nullable=True),
        sa.Column('timestamp', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.Column('response_time_ms', sa.Integer(), nullable=True),
        sa.Column('cvv_window_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['cvv_window_id'], ['cvv_windows.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_detokenize_logs_id'), 'detokenize_logs', ['id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_detokenize_logs_id'), table_name='detokenize_logs')
    op.drop_table('detokenize_logs')
    op.drop_index(op.f('ix_cvv_windows_id'), table_name='cvv_windows')
    op.drop_table('cvv_windows')
    op.drop_index(op.f('ix_cards_token_pan'), table_name='cards')
    op.drop_index(op.f('ix_cards_id'), table_name='cards')
    op.drop_table('cards')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_index(op.f('ix_users_id'), table_name='users')
    op.drop_table('users')

