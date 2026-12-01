"""Allow visitor run data to expire independently of financial accounting."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "budget_reservations_run_id_fkey", "budget_reservations", type_="foreignkey"
    )
    op.execute("""
        CREATE INDEX runs_retention ON workflow_runs
            ((COALESCE(finished_at, created_at)))
        WHERE status IN ('completed', 'failed', 'cancelled', 'limit_reached',
                         'awaiting_approval')
    """)
    op.create_index("sessions_retention", "visitor_sessions", ["expires_at"])


def downgrade() -> None:
    # PostgreSQL refuses this downgrade if an independently retained ledger
    # already references a purged run. Never delete ledger rows to allow it.
    op.create_foreign_key(
        "budget_reservations_run_id_fkey",
        "budget_reservations",
        "workflow_runs",
        ["run_id"],
        ["id"],
    )
    op.drop_index("sessions_retention", table_name="visitor_sessions")
    op.drop_index("runs_retention", table_name="workflow_runs")
