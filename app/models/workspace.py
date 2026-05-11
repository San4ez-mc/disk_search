import uuid
from datetime import datetime
from sqlalchemy import Column, String, BigInteger, Text, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    google_email = Column(Text, nullable=True)
    telegram_chat_id = Column(BigInteger, nullable=True)
    mcp_token = Column(Text, unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    users = relationship("User", back_populates="workspace", cascade="all, delete-orphan")
    drive_files = relationship("DriveFile", back_populates="workspace", cascade="all, delete-orphan")
    chunks = relationship("Chunk", back_populates="workspace", cascade="all, delete-orphan")
    folder_templates = relationship("FolderTemplate", back_populates="workspace", cascade="all, delete-orphan")
    query_logs = relationship("QueryLog", back_populates="workspace", cascade="all, delete-orphan")
    index_jobs = relationship("IndexJob", back_populates="workspace", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    email = Column(Text, nullable=False)
    google_id = Column(Text, unique=True, nullable=True)
    role = Column(SAEnum("admin", "editor", "viewer", name="user_role"), nullable=False, default="viewer")
    google_access_token = Column(Text, nullable=True)   # encrypted at application level
    google_refresh_token = Column(Text, nullable=True)  # encrypted at application level
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    workspace = relationship("Workspace", back_populates="users")
    query_logs = relationship("QueryLog", back_populates="user")
