"""Add private Live grants and the protected API usage ledger."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE workflow_runs DROP CONSTRAINT workflow_runs_mode_check,
            ADD CONSTRAINT workflow_runs_mode_check
                CHECK (mode IN ('simulation', 'live'))
    """)
    op.execute("""
        CREATE TABLE app_settings (
            singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
            live_enabled boolean NOT NULL DEFAULT false,
            monthly_budget_usd numeric NOT NULL DEFAULT 5.00
                CHECK (monthly_budget_usd BETWEEN 0 AND 1000000),
            grant_budget_usd numeric NOT NULL DEFAULT 0.25
                CHECK (grant_budget_usd BETWEEN 0 AND 1000000),
            grant_executions integer NOT NULL DEFAULT 5 CHECK (grant_executions > 0),
            grant_validity interval NOT NULL DEFAULT interval '24 hours'
                CHECK (grant_validity > interval '0 seconds')
        )
    """)
    op.execute("INSERT INTO app_settings DEFAULT VALUES")
    op.execute("""
        CREATE TABLE access_grants (
            id uuid PRIMARY KEY,
            session_id uuid NOT NULL REFERENCES visitor_sessions (id),
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz,
            budget_usd numeric NOT NULL CHECK (budget_usd BETWEEN 0 AND 1000000),
            max_executions integer NOT NULL CHECK (max_executions > 0),
            executions integer NOT NULL DEFAULT 0
                CHECK (executions BETWEEN 0 AND max_executions)
        )
    """)
    op.execute(
        "CREATE INDEX access_grants_session ON access_grants (session_id, expires_at)"
    )
    op.execute("""
        CREATE TABLE budget_reservations (
            run_id uuid PRIMARY KEY REFERENCES workflow_runs (id),
            grant_id uuid NOT NULL REFERENCES access_grants (id),
            month date NOT NULL,
            run_cap_usd numeric NOT NULL CHECK (run_cap_usd > 0),
            remaining_usd numeric NOT NULL CHECK (remaining_usd >= 0),
            call_limit integer NOT NULL CHECK (call_limit > 0)
        )
    """)
    op.execute("CREATE INDEX reservation_month ON budget_reservations (month)")
    op.execute("CREATE INDEX reservation_grant ON budget_reservations (grant_id)")
    op.execute("""
        CREATE TABLE llm_usage (
            id uuid PRIMARY KEY,
            run_id uuid NOT NULL REFERENCES budget_reservations (run_id),
            grant_id uuid NOT NULL REFERENCES access_grants (id),
            month date NOT NULL,
            model text NOT NULL,
            started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            reserved_usd numeric NOT NULL CHECK (reserved_usd > 0),
            accounted_usd numeric NOT NULL CHECK (accounted_usd >= 0),
            usage_state text NOT NULL DEFAULT 'pending'
                CHECK (usage_state IN ('pending', 'uncertain', 'provider_reported')),
            pricing jsonb NOT NULL,
            provider_usage jsonb
        )
    """)
    op.execute("CREATE INDEX llm_usage_month ON llm_usage (month)")
    op.execute("CREATE INDEX llm_usage_grant ON llm_usage (grant_id)")
    op.execute("CREATE INDEX llm_usage_run ON llm_usage (run_id)")


def downgrade() -> None:
    op.drop_table("llm_usage")
    op.drop_table("budget_reservations")
    op.drop_table("access_grants")
    op.drop_table("app_settings")
    op.execute("""
        ALTER TABLE workflow_runs DROP CONSTRAINT workflow_runs_mode_check,
            ADD CONSTRAINT workflow_runs_mode_check CHECK (mode = 'simulation')
    """)
