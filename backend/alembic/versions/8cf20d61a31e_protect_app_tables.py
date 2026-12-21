"""Restrict PostgreSQL app data to backend database access."""

from alembic import op

revision = "8cf20d61a31e"
down_revision = "32aff5f9a578"
branch_labels = None
depends_on = None

TABLES = (
    "app_users",
    "user_profiles",
    "carts",
    "cart_items",
    "restaurants",
    "dishes",
    "order_confirmations",
    "orders",
    "order_items",
    "order_status_events",
    "conversations",
    "chat_messages",
)


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    # The backend connects as the database owner. Supabase REST client roles have
    # no policies granting app-table access, and the auth schema is unaffected.
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
