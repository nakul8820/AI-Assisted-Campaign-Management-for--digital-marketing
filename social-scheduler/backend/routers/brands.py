"""API router for brand endpoints.

Exposes REST routes for Brand profiles, protected by a hardcoded API Key header dependency.
"""
import logging
from typing import List, Optional
import aiosqlite
from fastapi import APIRouter, Header, HTTPException, Depends, status

from config import settings
from database import get_db
from models.brand import (
    BrandCreate,
    BrandUpdate,
    BrandResponse,
    BrandListItem,
    IndustryTemplateResponse,
    DescriptionGenerateRequest,
    DescriptionGenerateResponse
)
from models.key_date import BrandKeyDateCreate, BrandKeyDateResponse
from services.brand_service import BrandService
from services.ai_service import AIService
from services.instagram_scraper_service import InstagramScraperService
from prompts.brand_prompts import get_description_generation_prompt
from pydantic import BaseModel

class AnalyzeInstagramRequest(BaseModel):
    instagram_username: str
    scrape_days: Optional[int] = None
    oldest_post_date: Optional[str] = None

logger = logging.getLogger(__name__)

async def verify_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> str:
    """Validate the incoming request's API Key against settings.
    
    Args:
        x_api_key: The X-API-Key HTTP header value.
        
    Returns:
        The validated API key.
        
    Raises:
        HTTPException: If the header is missing or incorrect (401 Unauthorized).
    """
    if not x_api_key or x_api_key != settings.API_KEY:
        logger.warning("Unauthorized access attempt with invalid or missing API Key header.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API Key"
        )
    return x_api_key

# Instantiate the router with the verify_api_key dependency applied globally to all routes
router = APIRouter(
    prefix="/brands",
    tags=["Brands"],
    dependencies=[Depends(verify_api_key)]
)

@router.post(
    "",
    response_model=BrandResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new brand profile"
)
async def create_brand(
    data: BrandCreate, 
    db: aiosqlite.Connection = Depends(get_db)
) -> BrandResponse:
    """Create a brand profile.
    
    If content pillars are not provided, default templates will be fetched from Gemini.
    """
    service = BrandService(db)
    return await service.create_brand(data)

@router.get(
    "/{brand_id}",
    response_model=BrandResponse,
    summary="Get a brand profile by ID"
)
async def get_brand(
    brand_id: str, 
    db: aiosqlite.Connection = Depends(get_db)
) -> BrandResponse:
    """Retrieve the full profile details for a given brand ID."""
    service = BrandService(db)
    return await service.get_brand(brand_id)

@router.post("/generate-description", response_model=DescriptionGenerateResponse)
async def generate_description(request: DescriptionGenerateRequest):
    """Generate a concise description based on brand identity."""
    ai = AIService()
    prompt = get_description_generation_prompt(request.name, request.industry, request.city, request.state)
    try:
        response_text = await ai.generate_text(prompt, max_tokens=150)
        return DescriptionGenerateResponse(description=response_text.strip())
    except Exception as e:
        logger.error("Failed to generate description: %s", e)
        raise HTTPException(status_code=500, detail="Failed to generate description")

@router.put(
    "/{brand_id}",
    response_model=BrandResponse,
    summary="Update a brand profile partially"
)
async def update_brand(
    brand_id: str,
    data: BrandUpdate,
    db: aiosqlite.Connection = Depends(get_db)
) -> BrandResponse:
    """Update fields of a brand.
    
    If brand-defining fields are modified, the brand summary is automatically regenerated.
    """
    service = BrandService(db)
    return await service.update_brand(brand_id, data)

@router.get(
    "/{brand_id}/summary",
    summary="Get current brand summary briefing"
)
async def get_brand_summary(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> dict:
    """Retrieve only the brand summary briefing paragraph."""
    service = BrandService(db)
    brand = await service.get_brand(brand_id)
    return {"brand_id": brand_id, "summary": brand.brand_summary}

@router.post(
    "/{brand_id}/regenerate-summary",
    summary="Force regenerate brand summary via Gemini"
)
async def regenerate_summary(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> dict:
    """Trigger the Gemini API to recreate the brand summary and update the database."""
    service = BrandService(db)
    summary = await service.regenerate_summary(brand_id)
    return {"brand_id": brand_id, "summary": summary}

@router.post(
    "/{brand_id}/industry-template",
    response_model=IndustryTemplateResponse,
    summary="Fetch industry setup template recommendations from Gemini"
)
async def get_industry_template(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> IndustryTemplateResponse:
    """Generate default setting recommendations for this brand's industry.
    
    This does not apply them automatically.
    """
    service = BrandService(db)
    brand = await service.get_brand(brand_id)
    template = await service.get_industry_template(
        industry=brand.industry,
        city=brand.city,
        state=brand.state,
        name=brand.name
    )
    return template

@router.get(
    "",
    response_model=List[BrandListItem],
    summary="List all brands"
)
async def list_brands(
    db: aiosqlite.Connection = Depends(get_db)
) -> List[BrandListItem]:
    """Retrieve a listing of all brands registered in the system (for agency dashboards)."""
    service = BrandService(db)
    brands = await service.list_brands()
    # Filter to match BrandListItem schema fields
    return [
        BrandListItem(
            id=b["id"],
            name=b["name"],
            industry=b["industry"],
            city=b["city"],
            setup_completion_percent=b["setup_completion_percent"]
        )
        for b in brands
    ]

@router.get(
    "/{brand_id}/key-dates",
    response_model=List[BrandKeyDateResponse],
    summary="List all key dates for a brand"
)
async def list_key_dates(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[BrandKeyDateResponse]:
    service = BrandService(db)
    return await service.get_key_dates(brand_id)

@router.post(
    "/{brand_id}/key-dates",
    response_model=BrandKeyDateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new key date for a brand"
)
async def create_key_date(
    brand_id: str,
    data: BrandKeyDateCreate,
    db: aiosqlite.Connection = Depends(get_db)
) -> BrandKeyDateResponse:
    service = BrandService(db)
    return await service.create_key_date(brand_id, data)

@router.delete(
    "/{brand_id}/key-dates/{date_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a key date"
)
async def delete_key_date(
    brand_id: str,
    date_id: str,
    db: aiosqlite.Connection = Depends(get_db)
):
    service = BrandService(db)
    await service.delete_key_date(brand_id, date_id)
    return None

@router.post(
    "/{brand_id}/analyze-instagram",
    summary="Scrape and analyze Instagram profile for a brand"
)
async def analyze_instagram(
    brand_id: str,
    request: AnalyzeInstagramRequest,
    db: aiosqlite.Connection = Depends(get_db)
):
    """Trigger the Instagram scraper and map-reduce analysis to update client_insights."""
    service = InstagramScraperService()
    try:
        insights = await service.analyze_brand_instagram(
            brand_id, 
            request.instagram_username,
            request.scrape_days,
            request.oldest_post_date
        )
        return {"brand_id": brand_id, "insights": insights}
    except Exception as e:
        logger.error(f"Failed to analyze Instagram for {brand_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
