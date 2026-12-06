"""Task lifecycle, optimistic rule edits and append-only audit history."""
import sqlalchemy as sa
from alembic import op

revision = "f1a4c6d8e901"
down_revision = "e3f50dc63b6d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tasks", sa.Column("status", sa.String(), nullable=False, server_default="todo"))
    op.add_column("tasks", sa.Column("updated_at", sa.String(), nullable=True))
    op.add_column("tasks", sa.Column("completed_at", sa.String(), nullable=True))
    op.add_column("tasks", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("instructions", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.create_table("instruction_edit_links", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.String(), nullable=False, index=True),
                    sa.Column("original_id", sa.Integer(), sa.ForeignKey("instructions.id"), nullable=False),
                    sa.Column("proposed_id", sa.Integer(), sa.ForeignKey("instructions.id"), nullable=False, unique=True),
                    sa.Column("expected_version", sa.Integer(), nullable=False))
    op.create_table("audit_events", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.String(), nullable=False, index=True),
                    sa.Column("entity_type", sa.String(), nullable=False),
                    sa.Column("entity_id", sa.Integer(), nullable=False),
                    sa.Column("event_type", sa.String(), nullable=False),
                    sa.Column("before_json", sa.JSON(), nullable=True), sa.Column("after_json", sa.JSON(), nullable=True),
                    sa.Column("changed_at", sa.String(), nullable=False),
                    sa.Column("previous_hash", sa.String(), nullable=False),
                    sa.Column("event_hash", sa.String(), nullable=False))
    if op.get_bind().dialect.name == "sqlite":
        for operation in ("UPDATE", "DELETE"):
            op.execute(f"CREATE TRIGGER audit_no_{operation.lower()} BEFORE {operation} ON audit_events "
                       "BEGIN SELECT RAISE(ABORT, 'Audit events are append-only'); END")


def downgrade():
    raise RuntimeError("Preserve the audit history; restore an authorized backup rather than dropping it")
