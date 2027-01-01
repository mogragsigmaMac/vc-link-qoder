"""Add optional encrypted copies for newly issued API keys."""

import sqlalchemy as sa
from alembic import op

revision = "0004_key_recovery"
down_revision = "0003_phase2_qa_loop"


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("encrypted_key", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("api_keys", "encrypted_key")
