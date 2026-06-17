"""API router for calendar endpoints.

Exposes REST routes for generating monthly schedules, rescheduling posts,
regenerating copies, and listing dashboard stats.
"""
import logging
from typing import List, Optional
import aiosqlite
from fastapi import APIRouter, Header, HTTPException, Depends, status, Query
from pydantic import BaseModel

from database import get_db
from models.calendar import (
    CalendarGenerateRequest,
    RegenerateCalendarRequest,
    CalendarResponse,
    PostResponse,
    CalendarSummary,
    PostRescheduleRequest
)
from routers.brands import verify_api_key
from services.calendar_service import CalendarService

logger = logging.getLogger(__name__)

# Apply the global verify_api_key dependency to protect all routes
router = APIRouter(
    prefix="/calendar",
    tags=["Calendars & Scheduler"],
    dependencies=[Depends(verify_api_key)]
)

class PostRegenerateRequest(BaseModel):
    """Request payload to regenerate copy suggestions for a single post."""
    instruction: Optional[str] = None

@router.post(
    "/generate",
    response_model=CalendarResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a monthly content calendar via Gemini"
)
async def generate_calendar(
    payload: CalendarGenerateRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> CalendarResponse:
    """Generate a content calendar for a brand, month, and year.
    
    This includes allocating platforms, scheduling dates, and calling Gemini
    to generate post hooks, copy, and directions.
    """
    service = CalendarService(db)
    return await service.generate_calendar(payload)

@router.post(
    "/{calendar_id}/regenerate",
    response_model=CalendarResponse,
    status_code=status.HTTP_200_OK,
    summary="Regenerate a monthly content calendar selectively"
)
async def regenerate_calendar(
    calendar_id: str,
    payload: RegenerateCalendarRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> CalendarResponse:
    """Regenerate a calendar while keeping specified drafts and all locked posts."""
    service = CalendarService(db)
    return await service.regenerate_calendar(calendar_id, payload)

@router.get(
    "/{calendar_id}",
    response_model=CalendarResponse,
    summary="Get full calendar details by ID"
)
async def get_calendar(
    calendar_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> CalendarResponse:
    """Retrieve the calendar record along with all scheduled posts."""
    service = CalendarService(db)
    return await service.get_calendar(calendar_id)

@router.get(
    "/brand/{brand_id}/{year}/{month}",
    response_model=CalendarResponse,
    summary="Get calendar for a brand, year, and month"
)
async def get_brand_calendar_month(
    brand_id: str,
    year: int,
    month: int,
    db: aiosqlite.Connection = Depends(get_db)
) -> CalendarResponse:
    """Retrieve the monthly calendar configuration for a brand."""
    service = CalendarService(db)
    calendar = await service.get_calendar_for_month(brand_id, year, month)
    if not calendar:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar not found for this month and year"
        )
    return calendar

@router.get(
    "/brand/{brand_id}",
    response_model=List[CalendarSummary],
    summary="List calendars for a brand"
)
async def list_brand_calendars(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[CalendarSummary]:
    """Retrieve a list of all monthly calendars generated for a brand, ordered newest first."""
    query = """
        SELECT id, brand_id, month, year, status, total_posts, generated_at 
        FROM calendars 
        WHERE brand_id = ? 
        ORDER BY year DESC, month DESC
    """
    async with db.execute(query, (brand_id,)) as cursor:
        rows = await cursor.fetchall()
        
    summaries = []
    from datetime import datetime
    for row in rows:
        d = dict(row)
        if d.get("generated_at") and isinstance(d["generated_at"], str):
            d["generated_at"] = datetime.fromisoformat(d["generated_at"])
        summaries.append(CalendarSummary(**d))
    return summaries

@router.get(
    "/campaign/{campaign_id}",
    response_model=List[CalendarResponse],
    summary="List full calendars for a campaign"
)
async def list_campaign_calendars(
    campaign_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[CalendarResponse]:
    """Retrieve a list of all monthly calendars generated for a specific campaign, ordered newest first."""
    query = """
        SELECT id 
        FROM calendars 
        WHERE campaign_id = ? 
        ORDER BY year ASC, month ASC
    """
    async with db.execute(query, (campaign_id,)) as cursor:
        rows = await cursor.fetchall()
        
    service = CalendarService(db)
    calendars = []
    for row in rows:
        calendars.append(await service.get_calendar(row["id"]))
    return calendars

@router.get(
    "/campaign/{campaign_id}/{year}/{month}",
    response_model=CalendarResponse,
    summary="Get calendar for a campaign, year, and month"
)
async def get_campaign_calendar_month(
    campaign_id: str,
    year: int,
    month: int,
    db: aiosqlite.Connection = Depends(get_db)
) -> CalendarResponse:
    """Retrieve the monthly calendar configuration for a campaign."""
    query = "SELECT id FROM calendars WHERE campaign_id = ? AND year = ? AND month = ?"
    async with db.execute(query, (campaign_id, year, month)) as cursor:
        row = await cursor.fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar not found for this campaign, month, and year"
        )
        
    service = CalendarService(db)
    return await service.get_calendar(row["id"])

@router.delete(
    "/{calendar_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a calendar and all its posts"
)
async def delete_calendar(
    calendar_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> None:
    """Permanently delete a calendar record and all its associated posts."""
    service = CalendarService(db)
    await service.delete_calendar(calendar_id)
    return None

@router.get(
    "/{calendar_id}/posts",
    response_model=List[PostResponse],
    summary="List and filter posts in a calendar"
)
async def list_calendar_posts(
    calendar_id: str,
    platform: Optional[str] = Query(None, description="Filter posts by social platform name"),
    status: Optional[str] = Query(None, description="Filter posts by workflow status"),
    pillar: Optional[str] = Query(None, description="Filter posts by content pillar"),
    db: aiosqlite.Connection = Depends(get_db)
) -> List[PostResponse]:
    """Retrieve posts in a calendar with optional filters applied in-memory."""
    service = CalendarService(db)
    calendar = await service.get_calendar(calendar_id)
    posts = calendar.posts
    
    if platform:
        posts = [p for p in posts if p.platform.lower() == platform.lower()]
    if status:
        posts = [p for p in posts if p.status.lower() == status.lower()]
    if pillar:
        posts = [p for p in posts if p.content_pillar and p.content_pillar.lower() == pillar.lower()]
        
    return posts

@router.put(
    "/posts/{post_id}/reschedule",
    response_model=PostResponse,
    summary="Reschedule a scheduled post"
)
async def reschedule_post(
    post_id: str,
    payload: PostRescheduleRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Change the date and/or time a post is scheduled for."""
    service = CalendarService(db)
    return await service.reschedule_post(post_id, payload)

@router.post(
    "/posts/{post_id}/regenerate",
    response_model=PostResponse,
    summary="Regenerate single post copywriting"
)
async def regenerate_post(
    post_id: str,
    payload: PostRegenerateRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Invoke Gemini to rewrite the content concept and hook for a single post draft."""
    service = CalendarService(db)
    return await service.regenerate_single_post(post_id, payload.instruction)
