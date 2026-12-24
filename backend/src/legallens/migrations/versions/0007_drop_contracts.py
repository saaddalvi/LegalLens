"""drop the Contract tables and the daily counters only Contracts used (ADR 0009)

This deletes every stored Contract, with its Clauses, brief and conversations. Users and Law
conversations are untouched. The downgrade brings back empty tables, not what was in them.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("contract_messages")
    op.drop_table("contract_conversations")
    op.drop_table("clauses")
    op.drop_table("contracts")
    op.drop_table("usage")


def _timestamp(name: str) -> sa.Column:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _parent(name: str, table: str, column_type) -> sa.Column:
    return sa.Column(
        name,
        column_type,
        sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
        nullable=False,
    )


def downgrade() -> None:
    uuid = sa.Uuid(as_uuid=False)
    op.create_table(
        "usage",
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("contracts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("queries", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "contracts",
        sa.Column("id", uuid, primary_key=True),
        _parent("user_id", "users", sa.Text()),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        _timestamp("created_at"),
        sa.Column("brief", JSONB()),
    )
    op.create_index("ix_contracts_user_id", "contracts", ["user_id"])
    op.create_table(
        "clauses",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        _parent("contract_id", "contracts", uuid),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("heading", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("piece", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
    )
    op.create_index("ix_clauses_contract_id", "clauses", ["contract_id"])
    op.create_table(
        "contract_conversations",
        sa.Column("id", uuid, primary_key=True),
        _parent("contract_id", "contracts", uuid),
        sa.Column("title", sa.Text(), nullable=False),
        _timestamp("created_at"),
        _timestamp("updated_at"),
    )
    op.create_index(
        "ix_contract_conversations_contract_id",
        "contract_conversations",
        ["contract_id"],
    )
    op.create_table(
        "contract_messages",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        _parent("contract_id", "contracts", uuid),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        _timestamp("created_at"),
        _parent("conversation_id", "contract_conversations", uuid),
    )
    op.create_index(
        "ix_contract_messages_contract_id", "contract_messages", ["contract_id"]
    )
    op.create_index(
        "ix_contract_messages_conversation_id",
        "contract_messages",
        ["conversation_id"],
    )
