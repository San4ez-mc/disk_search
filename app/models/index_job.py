import uuid
from datetime import datetime
from sqlalchemy import Column, Text, DateTime, ForeignKey, Integer, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base


class IndexJob(Base):
    __tablename__ = "index_jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    status = Column(
        SAEnum("pending", "running", "done", "failed", name="index_job_status"),
        nullable=False,
        default="pending",
    )
    files_total = Column(Integer, default=0)
    files_done = Column(Integer, default=0)
    errors_json = Column(JSONB, default=list)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    workspace = relationship("Workspace", back_populates="index_jobs")
