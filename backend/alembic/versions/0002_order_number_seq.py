"""order number sequence

Revision ID: 0002
Revises: 0001
"""
from alembic import op


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Order ids are "AT-{nextval}"; a sequence never hands out the same number twice,
    # unlike counting rows, which races across concurrent orders.
    op.execute("CREATE SEQUENCE order_number_seq START 1001")


def downgrade() -> None:
    op.execute("DROP SEQUENCE order_number_seq")
