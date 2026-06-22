from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class ClientInsightBase(BaseModel):
    brand_id: str
    visual_style: Optional[str] = None
    text_tone: Optional[str] = None
    successful_campaign_themes: Optional[str] = None
    top_hashtags: Optional[str] = None
    optimal_times: Optional[str] = None
    guiding_principles: Optional[str] = None

class ClientInsightCreate(ClientInsightBase):
    pass

class ClientInsightUpdate(BaseModel):
    visual_style: Optional[str] = None
    text_tone: Optional[str] = None
    successful_campaign_themes: Optional[str] = None
    top_hashtags: Optional[str] = None
    optimal_times: Optional[str] = None
    guiding_principles: Optional[str] = None

class ClientInsight(ClientInsightBase):
    id: str
    last_scraped_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Used by the LLM (Groq) for Structured JSON Output
class LLMInsightResponse(BaseModel):
    visual_style: str = Field(description="Detailed description of the brand's visual aesthetics (colors, composition, subjects)")
    text_tone: str = Field(description="The exact tone of voice used in successful captions")
    successful_campaign_themes: str = Field(description="The topics/campaigns that resonated most")
    top_hashtags: str = Field(description="The best performing hashtags")
    optimal_times: str = Field(description="The best posting windows based on the data")
    guiding_principles: str = Field(description="Overall strategic advice on blending the original goals with successful strategies")
