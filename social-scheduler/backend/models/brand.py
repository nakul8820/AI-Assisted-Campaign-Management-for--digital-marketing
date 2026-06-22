"""Pydantic models for the Brand resource.

Contains request and response schemas, including validation rules and computed attributes.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class BrandBase(BaseModel):
    """Base schema for brand fields, shared between create, update, and response models."""
    sub_industry: Optional[str] = None
    website: Optional[str] = None
    size: Optional[str] = None
    description: Optional[str] = None
    tagline: Optional[str] = None
    audience_age_range: Optional[str] = None
    audience_gender_skew: Optional[str] = None
    audience_income_level: Optional[str] = None
    audience_languages: Optional[List[str]] = None
    audience_primary_language: Optional[str] = None
    audience_secondary_language: Optional[str] = None
    audience_location_scope: Optional[str] = None
    audience_ideal_customer: Optional[str] = None
    voice_formality: Optional[int] = Field(default=5, ge=1, le=10)
    voice_humor: Optional[int] = Field(default=5, ge=1, le=10)
    voice_boldness: Optional[int] = Field(default=5, ge=1, le=10)
    voice_emotionality: Optional[int] = Field(default=5, ge=1, le=10)
    voice_educational_entertaining: Optional[int] = Field(default=5, ge=1, le=10)
    voice_local_aspirational: Optional[int] = Field(default=5, ge=1, le=10)
    voice_adjectives: Optional[List[str]] = None
    voice_words_never_use: Optional[List[str]] = None
    voice_phrases_always_use: Optional[List[str]] = None
    content_pillars: Optional[List[Dict[str, Any]]] = None
    content_post_types: Optional[Dict[str, List[str]]] = None
    content_cta_preferences: Optional[List[str]] = None
    content_topics_avoid: Optional[List[str]] = None
    posting_frequency: Optional[Dict[str, int]] = None
    competitors_handles: Optional[List[str]] = None
    competitors_differentiation: Optional[str] = None
    competitors_overused_topics: Optional[str] = None
    performance_best_pillar: Optional[str] = None
    performance_best_day: Optional[str] = None
    performance_best_time: Optional[str] = None
    performance_best_language: Optional[str] = None
    performance_best_post_type: Optional[str] = None
    performance_avg_engagement: Optional[float] = Field(default=0.0, ge=0.0)
    performance_edits_pattern: Optional[str] = None
    brand_summary: Optional[str] = None
    industry_template: Optional[Dict[str, Any]] = None
    instagram_insights: Optional[Dict[str, Any]] = None

class BrandCreate(BrandBase):
    """Model for creating a new brand. Enforces required fields."""
    name: str = Field(..., min_length=1, description="Name of the brand")
    industry: str = Field(..., min_length=1, description="Primary industry sector")
    city: str = Field(..., min_length=1, description="City where the business is based")
    state: str = Field(..., min_length=1, description="State where the business is based")

class BrandUpdate(BaseModel):
    """Model for updating an existing brand. All fields are optional to support partial updates."""
    name: Optional[str] = None
    industry: Optional[str] = None
    sub_industry: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    website: Optional[str] = None
    size: Optional[str] = None
    description: Optional[str] = None
    tagline: Optional[str] = None
    brand_summary: Optional[str] = None
    audience_age_range: Optional[str] = None
    audience_gender_skew: Optional[str] = None
    audience_income_level: Optional[str] = None
    audience_languages: Optional[List[str]] = None
    audience_primary_language: Optional[str] = None
    audience_secondary_language: Optional[str] = None
    audience_location_scope: Optional[str] = None
    audience_ideal_customer: Optional[str] = None
    voice_formality: Optional[int] = Field(default=None, ge=1, le=10)
    voice_humor: Optional[int] = Field(default=None, ge=1, le=10)
    voice_boldness: Optional[int] = Field(default=None, ge=1, le=10)
    voice_emotionality: Optional[int] = Field(default=None, ge=1, le=10)
    voice_educational_entertaining: Optional[int] = Field(default=None, ge=1, le=10)
    voice_local_aspirational: Optional[int] = Field(default=None, ge=1, le=10)
    voice_adjectives: Optional[List[str]] = None
    voice_words_never_use: Optional[List[str]] = None
    voice_phrases_always_use: Optional[List[str]] = None
    content_pillars: Optional[List[Dict[str, Any]]] = None
    content_post_types: Optional[Dict[str, List[str]]] = None
    content_cta_preferences: Optional[List[str]] = None
    content_topics_avoid: Optional[List[str]] = None
    posting_frequency: Optional[Dict[str, int]] = None
    competitors_handles: Optional[List[str]] = None
    competitors_differentiation: Optional[str] = None
    competitors_overused_topics: Optional[str] = None
    performance_best_pillar: Optional[str] = None
    performance_best_day: Optional[str] = None
    performance_best_time: Optional[str] = None
    performance_best_language: Optional[str] = None
    performance_best_post_type: Optional[str] = None
    performance_avg_engagement: Optional[float] = Field(default=None, ge=0.0)
    performance_edits_pattern: Optional[str] = None

class BrandResponse(BrandBase):
    """Full brand object returned by the API, including audit timestamps and computed completion metrics."""
    id: str
    name: str
    industry: str
    city: str
    state: str
    created_at: datetime
    updated_at: datetime
    setup_completion_percent: int

class BrandListItem(BaseModel):
    """Summary item for the brand listing dashboard."""
    id: str
    name: str
    industry: str
    city: str
    setup_completion_percent: int

class PillarItem(BaseModel):
    """Pillar recommendations from Gemini."""
    name: str
    description: str
    frequency_per_month: int
    best_platforms: List[str]

class PostFrequency(BaseModel):
    """Post frequency recommendation per platform."""
    Instagram: int
    LinkedIn: int
    Facebook: int

class PostTypes(BaseModel):
    """Recommended post types per platform."""
    Instagram: List[str]
    LinkedIn: List[str]
    Facebook: List[str]

class VoiceDefaults(BaseModel):
    """Recommended voice defaults on a scale of 1-10."""
    formality: int = Field(..., ge=1, le=10)
    humor: int = Field(..., ge=1, le=10)
    boldness: int = Field(..., ge=1, le=10)
    emotionality: int = Field(..., ge=1, le=10)

class IndustryTemplateResponse(BaseModel):
    """Recommended default brand setup settings generated by AI based on industry and location."""
    recommended_pillars: List[PillarItem]
    recommended_post_frequency: PostFrequency
    recommended_post_types: PostTypes
    voice_defaults: VoiceDefaults
    suggested_adjectives: List[str]
    suggested_ctas: List[str]
    topics_to_avoid: List[str]
    industry_specific_tips: List[str]

class DescriptionGenerateRequest(BaseModel):
    name: str = Field(..., description="Brand name")
    industry: str = Field(..., description="Industry")
    city: str = Field(..., description="City")
    state: str = Field(..., description="State")

class DescriptionGenerateResponse(BaseModel):
    description: str = Field(..., description="Generated concise brand description")
