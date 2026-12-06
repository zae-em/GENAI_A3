"""Explicit external actions and calendar proposals."""
import sqlalchemy as sa
from alembic import op

revision = "f2a4c6d8e902"
down_revision = "f1a4c6d8e901"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("calendar_proposals", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.String(), nullable=False, index=True),
                    sa.Column("summary", sa.String(), nullable=False), sa.Column("description", sa.Text(), nullable=False),
                    sa.Column("start_at", sa.String(), nullable=False), sa.Column("end_at", sa.String(), nullable=False),
                    sa.Column("status", sa.String(), nullable=False, server_default="pending"),
                    sa.Column("created_at", sa.String(), nullable=False),
                    sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.create_table("external_actions", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.String(), nullable=False, index=True),
                    sa.Column("kind", sa.String(), nullable=False), sa.Column("source_id", sa.Integer(), nullable=False),
                    sa.Column("request_hash", sa.String(), nullable=False),
                    sa.Column("provider_reference", sa.String(), nullable=False),
                    sa.Column("status", sa.String(), nullable=False), sa.Column("result_json", sa.JSON(), nullable=False),
                    sa.Column("created_at", sa.String(), nullable=False), sa.Column("updated_at", sa.String(), nullable=False),
                    sa.Column("latency_ms", sa.Float(), nullable=False),
                    sa.UniqueConstraint("user_id", "kind", "source_id"))


def downgrade():
    raise RuntimeError("Preserve external-action receipts; use an authorized backup for rollback")
