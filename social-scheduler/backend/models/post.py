"""Pydantic schemas for post approval, editing, bulk actions, queue, and history.

Adheres strictly to Python 3.9 type annotations using typing classes.
"""
from datetime import date, time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from models.calendar import PostResponse

class PostApproveRequest(BaseModel):
    """Payload to approve a post with optional notes."""
    notes: Optional[str] = None

class PostRejectRequest(BaseModel):
    """Payload to reject a post with optional notes."""
    notes: Optional[str] = None

class PostEditRequest(BaseModel):
    """Payload to edit post parameters."""
    caption_primary: Optional[str] = None
    caption_secondary: Optional[str] = None
    content_idea: Optional[str] = None
    hook_suggestion: Optional[str] = None
    visual_direction: Optional[str] = None
    hashtags_tier1: Optional[List[str]] = None
    hashtags_tier2: Optional[List[str]] = None
    hashtags_tier3: Optional[List[str]] = None
    cta: Optional[str] = None
    user_notes: Optional[str] = None
    scheduled_date: Optional[date] = None
    scheduled_time: Optional[time] = None

class PostRequestChangesRequest(BaseModel):
    """Payload to request caption revisions."""
    changes_requested: str = Field(..., description="Explanation of what needs to be changed")

class BulkApproveRequest(BaseModel):
    """Payload to approve a list of post IDs in bulk."""
    post_ids: List[str] = Field(..., description="List of post UUIDs to approve")

class BulkActionResponse(BaseModel):
    """Result summary of a bulk workflow update."""
    success_count: int
    failed_count: int
    failed_ids: List[str]
    message: str

class ApprovalQueueResponse(BaseModel):
    """Content approval queue overview including metrics and pending posts."""
    brand_id: str
    brand_name: str
    total_pending: int
    posts: List[PostResponse]
    by_platform: Dict[str, int]
    by_pillar: Dict[str, int]
    next_post_date: Optional[date] = None

class PostHistoryResponse(BaseModel):
    """Detailed timeline history logs of approval actions and caption edits for a single post."""
    post_id: str
    current_status: str
    edit_count: int
    approval_actions: List[Dict[str, Any]]
    caption_edits: List[Dict[str, Any]]

class ManualPostCreate(BaseModel):
    """Payload to create a post manually on the calendar."""
    scheduled_date: date
    scheduled_time: Optional[time] = None
    platform: str
    post_type: str
    content_pillar: Optional[str] = None
    content_idea: str = Field(..., description="The user's raw idea for the post")
    priority: str = "medium"

class CreativeBriefRequest(BaseModel):
    """Payload to generate AI creative suggestions for a post."""
    user_idea: str = Field(..., description="The raw idea to expand upon")

class CreativeBriefResponse(BaseModel):
    """AI suggested creative directions for a manual post."""
    hook_suggestion: str
    visual_direction: str
    copywriting_angle: str
    content_pillar: Optional[str] = None
