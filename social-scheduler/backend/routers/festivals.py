"""API router for festival endpoints.

Exposes REST routes for Festivals and campaign angle generation, protected by API Key verification.
"""
import logging
from typing import List, Optional
import aiosqlite
from fastapi import APIRouter, Header, HTTPException, Depends, status, Query
from pydantic import BaseModel

from database import get_db
from models.festival import FestivalResponse, FestivalWithAngle, MonthFestivalsResponse
from routers.brands import verify_api_key
from services.brand_service import BrandService
from services.festival_service import FestivalService

logger = logging.getLogger(__name__)

# Apply the global verify_api_key dependency to all routes
router = APIRouter(
    prefix="/festivals",
    tags=["Festivals"],
    dependencies=[Depends(verify_api_key)]
)

class BrandAnglesRequest(BaseModel):
    """Request schema for generating custom brand festival angles."""
    brand_id: str
    year: int
    month: int

@router.get(
    "/month/{year}/{month}",
    response_model=MonthFestivalsResponse,
    summary="Get ranked festivals for a specific month and industry"
)
async def get_month_festivals(
    year: int,
    month: int,
    industry: str = Query(default="", description="The industry of the brand (optional)"),
    state: str = Query(default="", description="The state location of the brand (optional)"),
    db: aiosqlite.Connection = Depends(get_db)
) -> MonthFestivalsResponse:
    """Retrieve all active regional and national festivals for a month, ranked by relevance scoring."""
    service = FestivalService(db)
    scored_list = await service.get_festivals_for_month(year, month, industry, state)
    
    # Populate the FestivalWithAngle fields with static defaults for previewing without LLM latency
    festivals_with_angle = []
    high_relevance_count = 0
    
    for f in scored_list:
        if f.get("relevance_score") == 3:
            high_relevance_count += 1
            
        # Map DB boolean flags
        f["is_national"] = bool(f.get("is_national", 0))
        f["is_shopping_occasion"] = bool(f.get("is_shopping_occasion", 0))
        f["is_gifting_occasion"] = bool(f.get("is_gifting_occasion", 0))
        f["is_active"] = bool(f.get("is_active", 1))
        
        # Add default empty values for campaign fields
        f["recommended_angle"] = f"Celebrate {f.get('name')}!"
        f["should_post"] = True
        f["relevance_reason"] = f"Automatically matched for your industry '{industry}' in {state}."
        f["content_ideas"] = []
        f["offer_opportunity"] = bool(f.get("is_shopping_occasion", 0))
        f["offer_suggestion"] = "Consider a special holiday discount." if f.get("is_shopping_occasion") else None
        f["what_competitors_will_do"] = "Post a generic holiday greeting image."
        
        festivals_with_angle.append(f)
        
    return MonthFestivalsResponse(
        month=month,
        year=year,
        industry=industry,
        festivals=festivals_with_angle,
        total_count=len(festivals_with_angle),
        high_relevance_count=high_relevance_count
    )

@router.post(
    "/brand-angles",
    response_model=List[FestivalWithAngle],
    summary="Generate custom brand-specific festival angles via Gemini"
)
async def generate_brand_angles(
    payload: BrandAnglesRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[FestivalWithAngle]:
    """Identify relevant festivals and query Gemini to generate custom campaign concepts for the brand."""
    brand_service = BrandService(db)
    brand = await brand_service.get_brand(payload.brand_id)
    
    # Resolve relevant festivals for the brand's industry/state
    festival_service = FestivalService(db)
    festivals = await festival_service.get_festivals_for_month(
        year=payload.year,
        month=payload.month,
        industry=brand.industry,
        state=brand.city # Use city/state context
    )
    
    if not festivals:
        return []
        
    # Query Gemini concurrently for angles
    festival_ids = [f["id"] for f in festivals]
    results = await festival_service.get_festival_angles_for_brand(payload.brand_id, festival_ids)
    return results

@router.get(
    "/{festival_id}",
    response_model=FestivalResponse,
    summary="Get a single festival details"
)
async def get_festival(
    festival_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> FestivalResponse:
    """Retrieve details of a single festival by its ID."""
    query = "SELECT * FROM festivals WHERE id = ?"
    async with db.execute(query, (festival_id,)) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Festival not found"
            )
        f = dict(row)
        
        # Deserialize JSON arrays
        from database import from_json
        for k in [
            "states_primary", "states_secondary", "industries_high", 
            "industries_medium", "industries_low", "recommended_angles", 
            "hooks", "avoid"
        ]:
            if k in f:
                f[k] = from_json(f[k])
                
        # Parse audit dates
        from datetime import datetime
        if isinstance(f.get("created_at"), str):
            f["created_at"] = datetime.fromisoformat(f["created_at"].replace("Z", "+00:00"))
            
        f["is_national"] = bool(f.get("is_national", 0))
        f["is_shopping_occasion"] = bool(f.get("is_shopping_occasion", 0))
        f["is_gifting_occasion"] = bool(f.get("is_gifting_occasion", 0))
        f["is_active"] = bool(f.get("is_active", 1))
        
        return FestivalResponse(**f)

@router.get(
    "",
    response_model=List[FestivalResponse],
    summary="List all active festivals"
)
async def list_festivals(
    month: Optional[int] = Query(None, ge=1, le=12, description="Filter by festival month"),
    is_national: Optional[bool] = Query(None, description="Filter by national significance"),
    db: aiosqlite.Connection = Depends(get_db)
) -> List[FestivalResponse]:
    """Retrieve a list of all active festivals, with optional filtering parameters."""
    conditions = ["is_active = 1"]
    params = []
    
    if month is not None:
        conditions.append("((date_type = 'fixed' AND fixed_month = ?) OR (date_type = 'lunar' AND fixed_month = ?))")
        params.extend([month, month])
        
    if is_national is not None:
        conditions.append("is_national = ?")
        params.append(1 if is_national else 0)
        
    where_clause = " AND ".join(conditions)
    query = f"SELECT * FROM festivals WHERE {where_clause}"
    
    async with db.execute(query, params) as cursor:
        rows = await cursor.fetchall()
        
    results = []
    from database import from_json
    from datetime import datetime
    
    for row in rows:
        f = dict(row)
        for k in [
            "states_primary", "states_secondary", "industries_high", 
            "industries_medium", "industries_low", "recommended_angles", 
            "hooks", "avoid"
        ]:
            if k in f:
                f[k] = from_json(f[k])
                
        if isinstance(f.get("created_at"), str):
            f["created_at"] = datetime.fromisoformat(f["created_at"].replace("Z", "+00:00"))
            
        f["is_national"] = bool(f.get("is_national", 0))
        f["is_shopping_occasion"] = bool(f.get("is_shopping_occasion", 0))
        f["is_gifting_occasion"] = bool(f.get("is_gifting_occasion", 0))
        f["is_active"] = bool(f.get("is_active", 1))
        
        results.append(FestivalResponse(**f))
        
    return results
