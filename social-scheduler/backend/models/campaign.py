from pydantic import BaseModel, Field, computed_field
from typing import List, Optional, Any, Dict
from datetime import date, datetime

class CampaignGenerateRequest(BaseModel):
    brand_id: str
    name: str = Field(..., description="Name of the campaign (e.g., 'Summer Drop')")
    launch_date: str = Field(..., description="Target launch date in YYYY-MM-DD")
    duration_days: int = Field(
        default=14,
        ge=7, le=14,
        description="Number of days the campaign leads up to the launch date (between 7 and 14)"
    )
    objective_description: str = Field(..., description="The objective and description of the campaign")
    platforms: List[str] = Field(
        default=["Instagram", "LinkedIn", "Facebook"],
        description="Target platforms for the campaign posts"
    )
    creativity_level: int = Field(
        default=0,
        ge=0, le=5,
        description="Creativity level from 0 to 5, mapping to AI temperature"
    )
    voice_formality: Optional[int] = Field(None, ge=1, le=10, description="Override brand formality")
    voice_humor: Optional[int] = Field(None, ge=1, le=10, description="Override brand humor")
    voice_boldness: Optional[int] = Field(None, ge=1, le=10, description="Override brand boldness")

class CampaignBriefResponse(BaseModel):
    id: str
    brand_id: str
    name: str
    launch_date: str
    duration_days: int
    objective_description: str
    created_at: str

# NEW MODELS FOR AGENCY PIVOT

class AccountManagerCreate(BaseModel):
    name: str
    email: Optional[str] = None
    role: str = "account_manager"

class AccountManagerResponse(BaseModel):
    id: str
    name: str
    email: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime

class ClientMetaCreate(BaseModel):
    account_manager_id: Optional[str] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    retainer_type: str = "always_on"
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    client_approval_required: bool = True
    internal_notes: Optional[str] = None

class ClientMetaUpdate(BaseModel):
    client_status: Optional[str] = None
    account_manager_id: Optional[str] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    retainer_type: Optional[str] = None
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    client_approval_required: Optional[bool] = None
    internal_notes: Optional[str] = None

class ClientMetaResponse(BaseModel):
    brand_id: str
    client_status: str
    account_manager_id: Optional[str] = None
    account_manager_name: Optional[str] = None
    contract_start_date: Optional[date] = None
    contract_end_date: Optional[date] = None
    retainer_type: str
    primary_contact_name: Optional[str] = None
    primary_contact_email: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    client_approval_required: bool
    internal_notes: Optional[str] = None
    active_campaigns_count: int
    total_campaigns_count: int
    created_at: datetime
    updated_at: datetime

class CampaignCreate(BaseModel):
    brand_id: str
    name: str
    campaign_type: str
    goals: List[str] = Field(default_factory=list)
    start_date: date
    end_date: Optional[date] = None
    intensity_override: Optional[Dict[str, Any]] = None
    tone_override: Optional[str] = None
    budget_context: Optional[str] = None
    client_approval_required: Optional[bool] = None
    created_by: Optional[str] = None

class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    campaign_type: Optional[str] = None
    goals: Optional[List[str]] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None
    intensity_override: Optional[Dict[str, Any]] = None
    tone_override: Optional[str] = None
    budget_context: Optional[str] = None
    client_approval_required: Optional[bool] = None
    created_by: Optional[str] = None

class CampaignResponse(BaseModel):
    id: str
    brand_id: str
    brand_name: str
    name: str
    campaign_type: str
    goals: List[str]
    start_date: date
    end_date: Optional[date] = None
    status: str
    intensity_override: Optional[Dict[str, Any]] = None
    tone_override: Optional[str] = None
    budget_context: Optional[str] = None
    client_approval_required: Optional[bool] = None
    created_by: Optional[str] = None
    created_by_name: Optional[str] = None
    calendars_count: int
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def is_active_now(self) -> bool:
        today = date.today()
        return self.status == 'active' and self.start_date <= today and (self.end_date is None or self.end_date >= today)

    @computed_field
    @property
    def days_remaining(self) -> Optional[int]:
        if self.end_date:
            today = date.today()
            return (self.end_date - today).days
        return None

class CampaignSummary(BaseModel):
    id: str
    name: str
    campaign_type: str
    status: str
    start_date: date
    end_date: Optional[date] = None
    is_active_now: bool

class ClientWithCampaigns(BaseModel):
    brand_id: str
    brand_name: str
    industry: str
    city: str
    setup_completion_percent: int
    client_status: str
    account_manager_id: Optional[str] = None
    account_manager_name: Optional[str] = None
    retainer_type: str
    client_approval_required: bool
    campaigns: List[CampaignSummary]
    active_campaigns_count: int
