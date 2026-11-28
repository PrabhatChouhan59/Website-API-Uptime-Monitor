"""Create monitor and check history tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-28
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "monitors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("check_interval_seconds", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("current_status", sa.String(length=10), nullable=False, server_default="UNKNOWN"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_response_time_ms", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("url", name="uq_monitors_url"),
    )
    op.create_index("ix_monitors_id", "monitors", ["id"])

    op.create_table(
        "monitor_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("monitor_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("response_time_ms", sa.Float(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["monitor_id"], ["monitors.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_monitor_checks_id", "monitor_checks", ["id"])
    op.create_index(
        "ix_monitor_checks_monitor_checked",
        "monitor_checks",
        ["monitor_id", "checked_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_monitor_checks_monitor_checked", table_name="monitor_checks")
    op.drop_index("ix_monitor_checks_id", table_name="monitor_checks")
    op.drop_table("monitor_checks")
    op.drop_index("ix_monitors_id", table_name="monitors")
    op.drop_table("monitors")
