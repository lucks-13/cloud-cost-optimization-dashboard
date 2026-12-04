from alembic import op
import sqlalchemy as sa

revision = "0001_create_cost_records"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "cost_records",
        sa.Column("id", sa.Integer(), primary_key = True, autoincrement = True),
        sa.Column
    )

def downgrade() -> None:
    op.drop_table("cost_records")