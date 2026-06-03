from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class ReviewStatusEnum(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

# GitHub Webhook Schema
class GitHubWebhookPayload(BaseModel):
    action: str
    number: int
    pull_request: Dict[str, Any]
    repository: Dict[str, Any]
    sender: Dict[str, Any]

# Review Schemas
class CriticalIssue(BaseModel):
    line: Optional[int] = None
    message: str
    severity: str = "critical"

class Warning(BaseModel):
    line: Optional[int] = None
    message: str
    severity: str = "warning"

class Suggestion(BaseModel):
    line: Optional[int] = None
    message: str
    suggestion: str

class ReviewRequest(BaseModel):
    pr_details_id: int
    files: List[Dict[str, Any]]

class ReviewResponse(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    critical_issues: List[CriticalIssue] = []
    warnings: List[Warning] = []
    suggestions: List[Suggestion] = []

class ReviewResult(BaseModel):
    id: int
    pr_details_id: int
    status: ReviewStatusEnum
    overall_score: Optional[float]
    critical_issues: List[Dict]
    warnings: List[Dict]
    suggestions: List[Dict]
    files_reviewed: int
    lines_reviewed: int
    created_at: datetime
    completed_at: Optional[datetime]
    error_message: Optional[str]

class PRDetailsResponse(BaseModel):
    id: int
    pr_number: int
    pr_title: str
    pr_url: str
    repository_name: str
    author: str
    created_at: datetime
    reviews: List[ReviewResult] = []

class WebhookResponse(BaseModel):
    message: str
    task_id: str
    pr_details_id: int