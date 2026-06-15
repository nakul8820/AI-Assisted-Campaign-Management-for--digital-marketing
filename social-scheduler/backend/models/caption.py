"""Pydantic models for caption-related request and response structures.

Ensures absolute compatibility under Python 3.9 using typing collections.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, computed_field

class CaptionGenerateRequest(BaseModel):
    """Request payload to generate a caption for a single post."""
    post_id: str = Field(..., description="The UUID of the post")
    force_regenerate: bool = Field(default=False, description="Whether to overwrite existing caption")
    creativity_level: int = Field(default=0, ge=0, le=5, description="Creativity level from 0 to 5")

class CaptionRefineRequest(BaseModel):
    """Request payload to refine an existing caption with instructions."""
    post_id: str = Field(..., description="The UUID of the post")
    instruction: str = Field(..., description="E.g., 'make shorter', 'more casual', 'stronger CTA'")
    creativity_level: int = Field(default=0, ge=0, le=5, description="Creativity level from 0 to 5")

class CaptionBatchGenerateRequest(BaseModel):
    """Request payload to generate captions for an entire calendar batch."""
    calendar_id: str = Field(..., description="The UUID of the calendar")
    platform_filter: Optional[List[str]] = Field(default=None, description="Generate only for specified platforms")
    overwrite_existing: bool = Field(default=False, description="Whether to overwrite existing captions")

class EngagementScore(BaseModel):
    """Engagement scores of the generated caption, scored on a scale of 1-10."""
    hook_strength: int = Field(..., ge=1, le=10, description="Hook strength")
    readability: int = Field(..., ge=1, le=10, description="Readability")
    local_relevance: int = Field(..., ge=1, le=10, description="Local relevance")
    cta_clarity: int = Field(..., ge=1, le=10, description="CTA clarity")
    brand_voice_match: int = Field(..., ge=1, le=10, description="Brand voice match")
    overall: int = Field(..., ge=1, le=10, description="Overall average score (rounded down)")

class CaptionResponse(BaseModel):
    """Full detail of a generated post caption."""
    post_id: str
    platform: str
    caption_primary: str
    caption_secondary: Optional[str] = None
    hashtags_tier1: List[str] = Field(default_factory=list)
    hashtags_tier2: List[str] = Field(default_factory=list)
    hashtags_tier3: List[str] = Field(default_factory=list)
    cta: str
    character_count: int
    engagement_score: EngagementScore
    improvement_tip: str
    language_primary: str
    language_secondary: Optional[str] = None
    generated_at: datetime

    @computed_field
    @property
    def all_hashtags(self) -> List[str]:
        """Union of all hashtag tiers, preserving order of appearance."""
        seen = set()
        union = []
        for tag in self.hashtags_tier1 + self.hashtags_tier2 + self.hashtags_tier3:
            if tag not in seen:
                seen.add(tag)
                union.append(tag)
        return union

class BatchCaptionResponse(BaseModel):
    """Summary of execution and results for batch caption generation."""
    calendar_id: str
    total_posts: int
    captions_generated: int
    captions_skipped: int
    failed_post_ids: List[str] = Field(default_factory=list)
    results: List[CaptionResponse] = Field(default_factory=list)

class EditPatternResponse(BaseModel):
    """Status details of analyzed edit patterns for a brand."""
    brand_id: str
    edits_analysed: int
    pattern_summary: str
    updated_at: datetime
