"""Add read-only support fixtures and durable fictional approvals."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE orders
            ADD COLUMN age_days integer NOT NULL DEFAULT 7,
            ADD COLUMN total_cents integer NOT NULL DEFAULT 8990
    """)
    op.execute("""
        CREATE TABLE shipments (
            order_id text PRIMARY KEY REFERENCES orders,
            status text NOT NULL CHECK (
                status IN ('pending', 'in_transit', 'delivered', 'missing')
            )
        )
    """)
    op.execute("""
        CREATE TABLE payments (
            order_id text PRIMARY KEY REFERENCES orders,
            status text NOT NULL CHECK (status IN ('unpaid', 'paid', 'duplicate'))
        )
    """)
    op.execute("""
        INSERT INTO shipments VALUES
            ('ORD-1001', 'in_transit'), ('ORD-1002', 'pending'),
            ('ORD-1003', 'delivered')
    """)
    op.execute("""
        INSERT INTO payments VALUES
            ('ORD-1001', 'duplicate'), ('ORD-1002', 'unpaid'), ('ORD-1003', 'paid')
    """)
    op.execute("""
        ALTER TABLE workflow_runs DROP CONSTRAINT workflow_runs_status_check,
            ADD CHECK (status IN ('created', 'running', 'awaiting_approval',
                'completed', 'failed', 'cancelled', 'limit_reached')),
            ADD COLUMN pending_action jsonb,
            ADD COLUMN approval_decision text
                CHECK (approval_decision IN ('approve', 'reject')),
            ADD COLUMN active_duration_ms double precision NOT NULL DEFAULT 0
    """)
    op.execute("""
        CREATE TABLE simulated_actions (
            run_id uuid PRIMARY KEY REFERENCES workflow_runs ON DELETE CASCADE,
            action_id uuid NOT NULL UNIQUE,
            recorded_at timestamptz NOT NULL DEFAULT now(),
            action jsonb NOT NULL
        )
    """)


def downgrade() -> None:
    op.drop_table("simulated_actions")
    op.execute("""
        UPDATE workflow_runs SET status = 'failed', reason = 'backend_interrupted',
            finished_at = now() WHERE status = 'awaiting_approval'
    """)
    op.execute("""
        ALTER TABLE workflow_runs DROP CONSTRAINT workflow_runs_status_check,
            ADD CHECK (status IN ('created', 'running', 'completed',
                'failed', 'cancelled', 'limit_reached')),
            DROP COLUMN pending_action, DROP COLUMN approval_decision,
            DROP COLUMN active_duration_ms
    """)
    op.drop_table("payments")
    op.drop_table("shipments")
    op.execute("ALTER TABLE orders DROP COLUMN age_days, DROP COLUMN total_cents")
