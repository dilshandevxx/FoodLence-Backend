"""Allow descriptive ML model version identifiers on scans.

Revision ID: 0006_expand_ml_model_version
Revises: 0005_seed_reference
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_expand_ml_model_version"
down_revision: Union[str, Sequence[str], None] = "0005_seed_reference"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "scans",
        "ml_model_version",
        schema="app",
        existing_type=sa.String(length=40),
        type_=sa.String(length=128),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "scans",
        "ml_model_version",
        schema="app",
        existing_type=sa.String(length=128),
        type_=sa.String(length=40),
        existing_nullable=True,
    )
