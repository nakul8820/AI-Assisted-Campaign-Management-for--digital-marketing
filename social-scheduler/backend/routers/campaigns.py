import logging
from fastapi import APIRouter, Depends, HTTPException
import aiosqlite

from database import get_db
from models.campaign import CampaignGenerateRequest, CampaignBriefResponse
from models.calendar import CalendarResponse
from typing import List
from services.campaign_service import CampaignService

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/generate", response_model=CalendarResponse, status_code=201)
async def generate_campaign(request: CampaignGenerateRequest, db: aiosqlite.Connection = Depends(get_db)):
    """Generate a multi-week campaign arc."""
    logger.info("Generating campaign for brand=%s", request.brand_id)
    service = CampaignService(db)
    return await service.generate_campaign(request)

@router.get("/brand/{brand_id}", response_model=List[CampaignBriefResponse])
async def list_campaigns_for_brand(brand_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """Get all active campaigns for a brand."""
    service = CampaignService(db)
    return await service.get_campaigns_for_brand(brand_id)
