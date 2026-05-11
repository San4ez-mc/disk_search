import uuid
from datetime import datetime
from sqlalchemy import Column, Text, Boolean, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from app.core.database import Base


class DriveFile(Base):
    __tablename__ = "drive_files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    drive_file_id = Column(Text, nullable=False)
    name = Column(Text, nullable=False)
    mime_type = Column(Text, nullable=True)
    folder_path = Column(Text, nullable=True)
    privacy_excluded = Column(Boolean, default=False, nullable=False)
    indexed_at = Column(DateTime(timezone=True), nullable=True)
    drive_modified_at = Column(DateTime(timezone=True), nullable=True)

    workspace = relationship("Workspace", back_populates="drive_files")
    chunks = relationship("Chunk", back_populates="file", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_id = Column(UUID(as_uuid=True), ForeignKey("drive_files.id", ondelete="CASCADE"), nullable=False)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    tokens_count = Column(Integer, nullable=True)
    embedding = Column(Vector(1536), nullable=True)

    file = relationship("DriveFile", back_populates="chunks")
    workspace = relationship("Workspace", back_populates="chunks")
