from sqlalchemy import Column, Integer, BigInteger, String, Text, DateTime, Float, JSON, Enum, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from .database import Base
import enum

class ReviewStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class PRDetails(Base):
    """Pull Request details model"""
    __tablename__ = "pr_details"
    
    id = Column(Integer, primary_key=True, index=True)
    pr_number = Column(Integer, nullable=False)
    pr_title = Column(String(500), nullable=False)
    pr_url = Column(String(500), nullable=False)
    repository_name = Column(String(255), nullable=False)
    repository_owner = Column(String(255), nullable=False)
    author = Column(String(255), nullable=False)
    branch_name = Column(String(255), nullable=False)
    base_branch = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    reviews = relationship("Review", back_populates="pr_details", cascade="all, delete-orphan")

class Review(Base):
    """Code review results model"""
    __tablename__ = "reviews"
    
    id = Column(Integer, primary_key=True, index=True)
    pr_details_id = Column(Integer, ForeignKey("pr_details.id", ondelete="CASCADE"), nullable=False)
    status = Column(Enum(ReviewStatus), default=ReviewStatus.PENDING)
    
    # Review results
    overall_score = Column(Float, nullable=True)
    critical_issues = Column(JSON, default=list)
    warnings = Column(JSON, default=list)
    suggestions = Column(JSON, default=list)
    
    # Review metadata
    files_reviewed = Column(Integer, default=0)
    lines_reviewed = Column(Integer, default=0)
    review_duration_ms = Column(Integer, nullable=True)
    
    # GitHub comment ID - Changed to BigInteger to handle large IDs
    github_comment_id = Column(BigInteger, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    
    # Error tracking
    error_message = Column(Text, nullable=True)
    
    # Relationships
    pr_details = relationship("PRDetails", back_populates="reviews")
    
    def to_dict(self):
        """Convert review to dictionary"""
        return {
            "id": self.id,
            "pr_details": {
                "pr_number": self.pr_details.pr_number,
                "pr_title": self.pr_details.pr_title,
                "pr_url": self.pr_details.pr_url,
                "repository_name": self.pr_details.repository_name,
                "author": self.pr_details.author
            },
            "status": self.status.value,
            "overall_score": self.overall_score,
            "critical_issues": self.critical_issues,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
            "files_reviewed": self.files_reviewed,
            "lines_reviewed": self.lines_reviewed,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }
