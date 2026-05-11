"""initial schema

Revision ID: 0001
Revises:
Create Date: 2025-05-11

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("google_email", sa.Text),
        sa.Column("telegram_chat_id", sa.BigInteger),
        sa.Column("mcp_token", sa.Text, unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("google_id", sa.Text, unique=True),
        sa.Column("role", sa.Enum("admin", "editor", "viewer", name="user_role"), nullable=False),
        sa.Column("google_access_token", sa.Text),
        sa.Column("google_refresh_token", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "drive_files",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("drive_file_id", sa.Text, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("mime_type", sa.Text),
        sa.Column("folder_path", sa.Text),
        sa.Column("privacy_excluded", sa.Boolean, server_default="false", nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True)),
        sa.Column("drive_modified_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("workspace_id", "drive_file_id", name="uq_workspace_drive_file"),
    )

    op.create_table(
        "chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("file_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drive_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("chunk_index", sa.Integer, nullable=False),
        sa.Column("tokens_count", sa.Integer),
        sa.Column("embedding", sa.Text),  # stored as vector(1536) via raw SQL below
    )

    op.execute("ALTER TABLE chunks ALTER COLUMN embedding TYPE vector(1536) USING NULL::vector")

    op.execute("""
        CREATE INDEX chunks_embedding_idx ON chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    op.create_table(
        "folder_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("template_json", postgresql.JSONB, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "query_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("query_text", sa.Text, nullable=False),
        sa.Column("result_file_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drive_files.id")),
        sa.Column("result_snippet", sa.Text),
        sa.Column("rating", sa.Enum("up", "down", name="query_rating")),
        sa.Column("response_time_ms", sa.Integer),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "index_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.Enum("pending", "running", "done", "failed", name="index_job_status"), nullable=False),
        sa.Column("files_total", sa.Integer, server_default="0"),
        sa.Column("files_done", sa.Integer, server_default="0"),
        sa.Column("errors_json", postgresql.JSONB, server_default="'[]'"),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("index_jobs")
    op.drop_table("query_logs")
    op.drop_table("folder_templates")
    op.drop_table("chunks")
    op.drop_table("drive_files")
    op.drop_table("users")
    op.drop_table("workspaces")
    op.execute("DROP TYPE IF EXISTS index_job_status")
    op.execute("DROP TYPE IF EXISTS query_rating")
    op.execute("DROP TYPE IF EXISTS user_role")
