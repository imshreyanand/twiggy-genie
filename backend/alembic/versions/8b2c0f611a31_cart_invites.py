"""Short-lived, revocable add-only cart invitations."""

from alembic import op
import sqlalchemy as sa

revision = "8b2c0f611a31"
down_revision = "8cf20d61a31e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("carts", sa.Column("invite_digest", sa.String(64)))
    op.add_column("carts", sa.Column("invite_expires", sa.DateTime(timezone=True)))
    op.create_index("ix_carts_invite_digest", "carts", ["invite_digest"], unique=True)


def downgrade():
    op.drop_index("ix_carts_invite_digest", table_name="carts")
    op.drop_column("carts", "invite_expires")
    op.drop_column("carts", "invite_digest")
