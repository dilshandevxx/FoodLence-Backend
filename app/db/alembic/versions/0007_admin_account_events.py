"""Record dashboard account changes without copying profile or scan data."""
from alembic import op

revision = "0007_admin_account_events"
down_revision = "0006_expand_ml_model_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE audit.account_events (
            event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            actor_id uuid NOT NULL,
            account_id uuid NOT NULL,
            is_active boolean NOT NULL,
            reason varchar(300) NOT NULL CHECK (length(btrim(reason)) >= 5),
            changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK (actor_id <> account_id)
        )
    """)
    op.execute("CREATE INDEX ix_account_events ON audit.account_events(account_id, event_id DESC)")


def downgrade() -> None:
    op.drop_table("account_events", schema="audit")
