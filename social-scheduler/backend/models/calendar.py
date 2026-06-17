"""Pydantic models for the Calendar and Post resources.

Defines schemas for requesting calendar generation, returning calendars with
aggregate post statistics, and rescheduling schedules.
"""
from datetime import datetime, date, time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, computed_field

class RegenerateCalendarRequest(BaseModel):
    """Payload to request the partial regeneration of an existing monthly calendar."""
    keep_post_ids: List[str] = Field(
        default=[],
        description="List of draft post IDs to retain during regeneration."
    )
    platforms: List[str] = Field(
        default=["Instagram", "LinkedIn", "Facebook"],
        description="List of platforms to generate posts for"
    )
    creativity_level: int = Field(
        default=0,
        ge=0, le=5,
        description="Creativity level from 0 to 5, mapping to AI temperature"
    )
    duration_days: int = Field(
        default=30,
        description="Timeframe for calendar generation (e.g., 7, 14, 30 days)"
    )

class CalendarGenerateRequest(BaseModel):
    """Payload to request the generation of a new monthly social media calendar."""
    campaign_id: Optional[str] = Field(default=None, description="The UUID of the campaign to generate for")
    brand_id: Optional[str] = Field(default=None, description="The UUID of the brand (can be derived from campaign)")
    month: int = Field(..., ge=1, le=12, description="The calendar month (1-12)")
    year: int = Field(..., description="The calendar year")
    platforms: List[str] = Field(
        default=["Instagram", "LinkedIn", "Facebook"],
        description="List of platforms to generate posts for"
    )
    override_frequency: Optional[Dict[str, int]] = Field(
        default=None,
        description="Optional posts-per-week override mapping for each platform"
    )
    creativity_level: int = Field(
        default=0,
        ge=0, le=5,
        description="Creativity level from 0 to 5, mapping to AI temperature"
    )
    duration_days: int = Field(
        default=30,
        description="Timeframe for calendar generation (e.g., 7, 14, 30 days)"
    )
    target_dates: Optional[List[str]] = Field(
        default=None,
        description="Optional specific dates to exclusively generate posts for (e.g., ['2026-06-15', '2026-06-18'])"
    )
    user_instructions: Optional[str] = Field(
        default=None,
        description="Optional specific instructions or topics from the user"
    )

class PostResponse(BaseModel):
    """Full representation of a scheduled social media post."""
    id: str
    calendar_id: str
    brand_id: str
    scheduled_date: date
    scheduled_time: Optional[time] = None
    day_of_week: Optional[str] = None
    platform: str
    post_type: str
    content_pillar: Optional[str] = None
    content_idea: Optional[str] = None
    hook_suggestion: Optional[str] = None
    visual_direction: Optional[str] = None
    occasion_tie_in: Optional[str] = None
    priority: str = "medium"
    estimated_engagement: str = "medium"
    caption_primary: Optional[str] = None
    caption_secondary: Optional[str] = None
    hashtags_tier1: List[str] = Field(default_factory=list)
    hashtags_tier2: List[str] = Field(default_factory=list)
    hashtags_tier3: List[str] = Field(default_factory=list)
    cta: Optional[str] = None
    character_count: Optional[int] = None
    campaign_id: Optional[str] = None
    engagement_score: Optional[Dict[str, Any]] = None
    improvement_tip: Optional[str] = None
    status: str = "draft"
    edit_count: int = 0
    original_caption: Optional[str] = None
    user_notes: Optional[str] = None
    published_at: Optional[datetime] = None
    actual_likes: int = 0
    actual_comments: int = 0
    actual_shares: int = 0
    actual_reach: int = 0
    actual_engagement_rate: float = 0.0
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def is_festival_post(self) -> bool:
        """Determines if this post is tied to a specific festival or theme day."""
        return self.occasion_tie_in is not None

class CalendarResponse(BaseModel):
    """Full monthly calendar structure returned from queries, including computed breakdown statistics."""
    id: str
    brand_id: str
    month: int
    year: int
    status: str
    total_posts: int
    generated_at: Optional[datetime] = None
    campaign_id: Optional[str] = None
    campaign_name: Optional[str] = None
    campaign_type: Optional[str] = None
    posts: List[PostResponse] = Field(default_factory=list)

    @computed_field
    @property
    def posts_by_platform(self) -> Dict[str, int]:
        """Group and count posts by platform."""
        counts = {}
        for p in self.posts:
            counts[p.platform] = counts.get(p.platform, 0) + 1
        return counts

    @computed_field
    @property
    def posts_by_status(self) -> Dict[str, int]:
        """Group and count posts by workflow status."""
        counts = {}
        for p in self.posts:
            counts[p.status] = counts.get(p.status, 0) + 1
        return counts

    @computed_field
    @property
    def posts_by_pillar(self) -> Dict[str, int]:
        """Group and count posts by content pillar."""
        counts = {}
        for p in self.posts:
            pillar = p.content_pillar or "Unassigned"
            counts[pillar] = counts.get(pillar, 0) + 1
        return counts

class CalendarSummary(BaseModel):
    """A light-weight calendar representation suitable for dashboard listings."""
    id: str
    brand_id: str
    month: int
    year: int
    status: str
    total_posts: int
    generated_at: Optional[datetime] = None

class PostRescheduleRequest(BaseModel):
    """Payload to reschedule a post to a new date and time."""
    new_date: date
    new_time: Optional[time] = None
