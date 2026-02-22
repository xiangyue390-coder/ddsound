"""phase1 core tables

Revision ID: 20260222_0001
Revises:
Create Date: 2026-02-22 13:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "20260222_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "conversations" not in tables:
        op.create_table(
            "conversations",
            sa.Column("id", sa.String(), primary_key=True, nullable=False),
            sa.Column("profile_id", sa.String(), nullable=True),
            sa.Column("target_language", sa.String(), nullable=False, server_default="zh"),
            sa.Column("native_language", sa.String(), nullable=False, server_default="en"),
            sa.Column("teaching_style", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="SET NULL"),
        )

    if "messages" not in tables:
        op.create_table(
            "messages",
            sa.Column("id", sa.String(), primary_key=True, nullable=False),
            sa.Column("conversation_id", sa.String(), nullable=False),
            sa.Column("role", sa.String(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("audio_path", sa.String(), nullable=True),
            sa.Column("generation_id", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["generation_id"], ["generations.id"], ondelete="SET NULL"),
        )

    if "teaching_settings" not in tables:
        op.create_table(
            "teaching_settings",
            sa.Column("id", sa.String(), primary_key=True, nullable=False),
            sa.Column("native_language", sa.String(), nullable=False, server_default="en"),
            sa.Column("target_language", sa.String(), nullable=False, server_default="zh"),
            sa.Column("teaching_style", sa.Text(), nullable=True),
            sa.Column("llm_base_url", sa.String(), nullable=True),
            sa.Column("llm_api_key", sa.String(), nullable=True),
            sa.Column("llm_model", sa.String(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        )

    # Seed singleton row if missing
    bind.execute(
        sa.text(
            """
            INSERT INTO teaching_settings (
                id, native_language, target_language, teaching_style,
                llm_base_url, llm_api_key, llm_model, created_at, updated_at
            )
            SELECT
                'default', 'en', 'zh', NULL,
                'https://api.chr1.com/v1',
                'sk-yANfIyHAqkMxQu84grf9dunBVZRpoQ9oR4UPYMk8PtJl8L6D',
                'gemini-2.5-flash',
                CURRENT_TIMESTAMP,
                CURRENT_TIMESTAMP
            WHERE NOT EXISTS (
                SELECT 1 FROM teaching_settings WHERE id='default'
            )
            """
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "messages" in tables:
        op.drop_table("messages")
    if "conversations" in tables:
        op.drop_table("conversations")
    if "teaching_settings" in tables:
        op.drop_table("teaching_settings")
