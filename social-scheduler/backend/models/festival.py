"""Pydantic models for the Festival resource.

Defines schemas for festival creation, responses, and campaign generation metadata.
"""
from datetime import datetime, date
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, computed_field

class FestivalBase(BaseModel):
    """Base schema containing common festival fields."""
    name: str = Field(..., description="Name of the festival")
    name_hindi: Optional[str] = None
    name_gujarati: Optional[str] = None
    name_tamil: Optional[str] = None
    name_marathi: Optional[str] = None
    name_bengali: Optional[str] = None
    date_type: str = Field(..., description="Date type (fixed or lunar)")
    fixed_month: Optional[int] = Field(default=None, ge=1, le=12)
    fixed_day: Optional[int] = Field(default=None, ge=1, le=31)
    lunar_description: Optional[str] = None
    states_primary: Optional[List[str]] = Field(default_factory=list)
    states_secondary: Optional[List[str]] = Field(default_factory=list)
    industries_high: Optional[List[str]] = Field(default_factory=list)
    industries_medium: Optional[List[str]] = Field(default_factory=list)
    industries_low: Optional[List[str]] = Field(default_factory=list)
    tone: Optional[str] = None
    recommended_angles: Optional[List[str]] = Field(default_factory=list)
    hooks: Optional[List[str]] = Field(default_factory=list)
    avoid: Optional[List[str]] = Field(default_factory=list)
    is_national: bool = False
    is_shopping_occasion: bool = False
    is_gifting_occasion: bool = False
    is_active: bool = True

class FestivalCreate(FestivalBase):
    """Model for creating a new festival (e.g. for database seeding)."""
    pass

class FestivalResponse(FestivalBase):
    """Full festival representation returned from database queries."""
    id: str
    created_at: datetime

    @computed_field
    @property
    def is_upcoming(self) -> bool:
        """Determines if the festival is upcoming relative to the current date.
        
        For fixed-date festivals, compares against today's month/day.
        For lunar festivals, defaults to True.
        """
        today = date.today()
        if self.date_type == "lunar":
            # If a fixed_month is specified as a typical occurrence month, check it
            if self.fixed_month is not None:
                return self.fixed_month >= today.month
            return True
            
        if self.fixed_month is None or self.fixed_day is None:
            return True
            
        try:
            fest_date = date(today.year, self.fixed_month, self.fixed_day)
            return fest_date >= today
        except ValueError:
            # Fallback for leap-year edge cases
            return True

class FestivalWithAngle(FestivalResponse):
    """Festival data combined with Gemini-generated custom campaign elements for a specific brand."""
    brand_specific_angle: str = Field(..., alias="recommended_angle")
    should_post: bool
    relevance_reason: str
    content_ideas: List[Dict[str, Any]]
    offer_opportunity: bool
    offer_suggestion: Optional[str] = None
    what_competitors_will_do: Optional[str] = None

    class Config:
        # Allow population of both standard and alias field names
        populate_by_name = True

class MonthFestivalsResponse(BaseModel):
    """Monthly festival campaign suggestion listing."""
    month: int
    year: int
    industry: str
    festivals: List[FestivalWithAngle]
    total_count: int
    high_relevance_count: int
