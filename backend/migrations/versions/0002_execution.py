"""Add sessions, Simulation runs, events and fictional order fixtures."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE visitor_sessions (
            id uuid PRIMARY KEY,
            token_hash text NOT NULL UNIQUE,
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE workflow_runs (
            id uuid PRIMARY KEY,
            session_id uuid NOT NULL REFERENCES visitor_sessions (id),
            network_key text NOT NULL,
            workflow_id text NOT NULL,
            mode text NOT NULL CHECK (mode = 'simulation'),
            locale text NOT NULL CHECK (locale IN ('en', 'it', 'pt-BR')),
            status text NOT NULL CHECK (
                status IN ('created', 'running', 'completed', 'failed',
                           'cancelled', 'limit_reached')
            ),
            input jsonb NOT NULL,
            result jsonb,
            reason text,
            created_at timestamptz NOT NULL DEFAULT now(),
            started_at timestamptz,
            finished_at timestamptz,
            cancel_requested boolean NOT NULL DEFAULT false,
            event_sequence integer NOT NULL DEFAULT 0
        )
    """)
    op.execute(
        "CREATE INDEX runs_session_recent ON workflow_runs "
        "(session_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX runs_network_recent ON workflow_runs "
        "(network_key, created_at DESC)"
    )
    op.execute("""
        CREATE INDEX runs_active ON workflow_runs (session_id)
        WHERE status IN ('created', 'running')
    """)
    op.execute("""
        CREATE TABLE execution_events (
            run_id uuid NOT NULL REFERENCES workflow_runs (id) ON DELETE CASCADE,
            sequence integer NOT NULL,
            event jsonb NOT NULL,
            PRIMARY KEY (run_id, sequence)
        )
    """)
    op.execute("""
        CREATE TABLE orders (
            order_id text PRIMARY KEY,
            status text NOT NULL
                CHECK (status IN ('processing', 'shipped', 'delivered'))
        )
    """)
    op.execute("""
        INSERT INTO orders (order_id, status)
        VALUES ('ORD-1001', 'shipped'), ('ORD-1002', 'processing'),
               ('ORD-1003', 'delivered')
    """)


def downgrade() -> None:
    op.drop_table("orders")
    op.drop_table("execution_events")
    op.drop_table("workflow_runs")
    op.drop_table("visitor_sessions")
