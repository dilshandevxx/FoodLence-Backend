"""Store user reports and independently reviewed prediction corrections."""
from alembic import op

revision = "0008_prediction_feedback"
down_revision = "0007_admin_account_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE app.prediction_feedback (
            feedback_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            scan_ingredient_id uuid NOT NULL REFERENCES app.scan_ingredients(scan_ingredient_id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES app.users(user_id) ON DELETE CASCADE,
            report text NOT NULL CHECK(length(btrim(report)) BETWEEN 5 AND 1000),
            status varchar(20) NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending','accepted','rejected')),
            corrected_ingredient_id uuid REFERENCES kb.ingredients(ingredient_id) ON DELETE RESTRICT,
            reviewer_id uuid REFERENCES app.users(user_id) ON DELETE SET NULL,
            review_reason text,
            created_at timestamptz NOT NULL DEFAULT now(),
            reviewed_at timestamptz,
            CONSTRAINT ck_feedback_review_shape CHECK (
                (status='pending' AND reviewer_id IS NULL AND reviewed_at IS NULL AND corrected_ingredient_id IS NULL)
                OR (status='accepted' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND corrected_ingredient_id IS NOT NULL AND length(btrim(review_reason))>=5)
                OR (status='rejected' AND reviewer_id IS NOT NULL AND reviewed_at IS NOT NULL AND length(btrim(review_reason))>=5)
            )
        )
    """)
    op.execute("CREATE UNIQUE INDEX uq_feedback_pending_user_mention ON app.prediction_feedback(user_id,scan_ingredient_id) WHERE status='pending'")
    op.execute("CREATE INDEX ix_feedback_pending_recent ON app.prediction_feedback(created_at DESC) WHERE status='pending'")


def downgrade() -> None:
    op.drop_table("prediction_feedback", schema="app")
