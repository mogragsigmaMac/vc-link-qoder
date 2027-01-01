"""Keep opt-in owner downloads separate from authentication and list queries."""

import sqlalchemy as sa
from alembic import op

revision = "0005_personal_key_files"
down_revision = "0004_key_recovery"


def upgrade() -> None:
    op.create_table(
        "personal_key_files",
        sa.Column(
            "key_id", sa.Uuid(), sa.ForeignKey("api_keys.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("value", sa.String(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("personal_key_files")
