"""Пользователи и история прогнозов."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001_users_predictions"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("fixture_id", sa.String(), nullable=False),
        sa.Column("bookmaker", sa.String(), nullable=False),
        sa.Column("outcome", sa.String(), nullable=False),
        sa.Column("minutes_to_kickoff", sa.Integer(), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("margin", sa.Float(), nullable=False),
        sa.Column("p", sa.Float(), nullable=False),
        sa.Column("p_previous_5m", sa.Float()),
        sa.Column("p_previous_10m", sa.Float()),
        sa.Column("p_previous_30m", sa.Float()),
        sa.Column(
            "others", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("anomaly_probability", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("is_anomaly", sa.Boolean(), nullable=False),
        sa.Column("horizon_minutes", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "anomaly_probability BETWEEN 0 AND 1 AND threshold BETWEEN 0 AND 1",
            name="ck_predictions_probabilities",
        ),
    )
    op.create_index(
        "ix_predictions_user_time", "predictions", ["user_id", "created_at", "id"]
    )
    op.create_index(
        "ix_predictions_user_fixture", "predictions", ["user_id", "fixture_id"]
    )


def downgrade() -> None:
    op.drop_table("predictions")
    op.drop_table("users")
