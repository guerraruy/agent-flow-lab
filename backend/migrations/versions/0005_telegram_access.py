"""Persist session-bound Live access requests and Telegram command receipts."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE access_requests (
            id uuid PRIMARY KEY,
            session_id uuid NOT NULL REFERENCES visitor_sessions (id),
            network_key text NOT NULL,
            full_name text NOT NULL CHECK (char_length(full_name) BETWEEN 1 AND 100),
            company text NOT NULL CHECK (char_length(company) BETWEEN 1 AND 100),
            linkedin text CHECK (char_length(linkedin) <= 240),
            created_at timestamptz NOT NULL DEFAULT now(),
            review_until timestamptz NOT NULL,
            decision text NOT NULL DEFAULT 'pending'
                CHECK (decision IN ('pending', 'approved', 'rejected', 'expired')),
            grant_id uuid UNIQUE REFERENCES access_grants (id),
            CHECK ((decision = 'approved') = (grant_id IS NOT NULL)),
            notification text NOT NULL DEFAULT 'sending'
                CHECK (notification IN ('sending', 'sent', 'unconfirmed')),
            notified_at timestamptz NOT NULL DEFAULT now(),
            notification_attempts integer NOT NULL DEFAULT 1
                CHECK (notification_attempts BETWEEN 1 AND 2)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX access_requests_one_pending
        ON access_requests (session_id) WHERE decision = 'pending'
    """)
    op.execute("""
        CREATE INDEX access_requests_session_time
        ON access_requests (session_id, created_at DESC)
    """)
    op.execute("CREATE INDEX access_requests_time ON access_requests (created_at)")
    op.execute("""
        CREATE TABLE telegram_command_receipts (
            update_id bigint PRIMARY KEY,
            received_at timestamptz NOT NULL DEFAULT now(),
            reply text NOT NULL
        )
    """)


def downgrade() -> None:
    op.drop_table("telegram_command_receipts")
    op.drop_table("access_requests")
