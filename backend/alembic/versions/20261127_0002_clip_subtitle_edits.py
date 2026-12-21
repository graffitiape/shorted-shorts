"""Keep subtitle corrections with each rendered clip.

Revision ID: 20261127_0002
Revises: 20260906_0001
"""
from alembic import op
import sqlalchemy as sa

revision = "20261127_0002"
down_revision = "20260906_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The initial migration uses current metadata, so fresh installs already
    # include this column. Existing libraries need the additive migration.
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("clips")}
    if "subtitle_edits_json" not in columns:
        op.add_column("clips", sa.Column("subtitle_edits_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("clips") as batch:
        batch.drop_column("subtitle_edits_json")
