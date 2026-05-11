import uuid
from datetime import datetime
from sqlalchemy import Column, Text, DateTime, ForeignKey, Integer, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base


class QueryLog(Base):
    __tablename__ = "query_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    query_text = Column(Text, nullable=False)
    result_file_id = Column(UUID(as_uuid=True), ForeignKey("drive_files.id"), nullable=True)
    result_snippet = Column(Text, nullable=True)
    rating = Column(SAEnum("up", "down", name="query_rating"), nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    workspace = relationship("Workspace", back_populates="query_logs")
    user = relationship("User", back_populates="query_logs")
