"""API router for Brand Monthly Context endpoints.

Allows companies to store and retrieve per-month context (active campaigns,
recent projects, highlights) that will be injected into calendar generation.
"""
import logging
import uuid
from datetime import datetime
from typing import List

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, status

from database import get_db
from models.brand_context import BrandContextUpsert, BrandContextResponse, BrandContextHistoryItem
from routers.brands import verify_api_key
from models.calendar import CalendarResponse
from services.calendar_service import CalendarService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/brand-context",
    tags=["Monthly Brand Context"],
    dependencies=[Depends(verify_api_key)]
)


def _row_to_context(row: aiosqlite.Row) -> BrandContextResponse:
    r = dict(row)
    return BrandContextResponse(
        id=r["id"],
        brand_id=r["brand_id"],
        month=r["month"],
        year=r["year"],
        sequence_number=r.get("sequence_number", 1),
        highlights=r.get("highlights"),
        campaign_name=r.get("campaign_name"),
        campaign_description=r.get("campaign_description"),
        max_posts_about_this=r.get("max_posts_about_this", 2),
        created_at=datetime.fromisoformat(r["created_at"]),
        updated_at=datetime.fromisoformat(r["updated_at"]),
    )


def _row_to_history(row: aiosqlite.Row) -> BrandContextHistoryItem:
    r = dict(row)
    return BrandContextHistoryItem(
        id=r["id"],
        context_id=r["context_id"],
        brand_id=r["brand_id"],
        month=r["month"],
        year=r["year"],
        highlights_snapshot=r.get("highlights_snapshot"),
        campaign_name_snapshot=r.get("campaign_name_snapshot"),
        campaign_description_snapshot=r.get("campaign_description_snapshot"),
        max_posts_about_this_snapshot=r.get("max_posts_about_this_snapshot"),
        note=r.get("note"),
        saved_at=datetime.fromisoformat(r["saved_at"]),
    )


@router.get(
    "/{brand_id}/{year}/{month}",
    response_model=List[BrandContextResponse],
    summary="Get the monthly contexts for a brand",
)
async def get_monthly_contexts(
    brand_id: str,
    year: int,
    month: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> List[BrandContextResponse]:
    """Fetch all monthly context records for a specific brand, year, and month.
    Ordered by sequence_number ascending.
    """
    async with db.execute(
        "SELECT * FROM brand_monthly_contexts WHERE brand_id = ? AND year = ? AND month = ? ORDER BY sequence_number ASC",
        (brand_id, year, month),
    ) as cursor:
        rows = await cursor.fetchall()

    if not rows:
        return []
    return [_row_to_context(r) for r in rows]


@router.post(
    "/{brand_id}/{year}/{month}",
    response_model=BrandContextResponse,
    summary="Add a new monthly context for a brand",
)
async def add_monthly_context(
    brand_id: str,
    year: int,
    month: int,
    payload: BrandContextUpsert,
    db: aiosqlite.Connection = Depends(get_db),
) -> BrandContextResponse:
    """Add a new monthly context brief to the sequence for this month."""
    now = datetime.utcnow().isoformat()

    # Find the current max sequence_number
    async with db.execute(
        "SELECT MAX(sequence_number) as max_seq FROM brand_monthly_contexts WHERE brand_id = ? AND year = ? AND month = ?",
        (brand_id, year, month),
    ) as cursor:
        row = await cursor.fetchone()
        max_seq = row["max_seq"] if row and row["max_seq"] is not None else 0
        new_seq = max_seq + 1

    # Insert new record
    context_id = str(uuid.uuid4())
    await db.execute(
        """
        INSERT INTO brand_monthly_contexts
            (id, brand_id, month, year, sequence_number, highlights, campaign_name,
             campaign_description, max_posts_about_this, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            context_id,
            brand_id,
            month,
            year,
            new_seq,
            payload.highlights,
            payload.campaign_name,
            payload.campaign_description,
            payload.max_posts_about_this,
            now,
            now,
        ),
    )
    logger.info("Added monthly context (seq=%d) for brand=%s %d-%02d", new_seq, brand_id, year, month)
    await db.commit()

    # Return the inserted record
    async with db.execute(
        "SELECT * FROM brand_monthly_contexts WHERE id = ?", (context_id,)
    ) as cursor:
        inserted = await cursor.fetchone()

    return _row_to_context(inserted)

@router.post(
    "/{brand_id}/{year}/{month}/{context_id}/generate",
    response_model=CalendarResponse,
    summary="Generate posts specifically for this context",
)
async def generate_posts_for_context(
    brand_id: str,
    year: int,
    month: int,
    context_id: str,
    creativity_level: int = 0,
    db: aiosqlite.Connection = Depends(get_db),
) -> CalendarResponse:
    """Generate specific posts based on a single context brief and append to the monthly calendar."""
    calendar_service = CalendarService(db)
    existing_calendar = await calendar_service.get_calendar_for_month(brand_id, year, month)
    if not existing_calendar:
        raise HTTPException(
            status_code=400, 
            detail="You must generate the base calendar for this month before generating context-specific posts."
        )

    return await calendar_service.generate_posts_for_context(existing_calendar.id, context_id, creativity_level=creativity_level)


@router.get(
    "/{brand_id}/{year}/{month}/history",
    response_model=List[BrandContextHistoryItem],
    summary="Get the edit history for a brand's monthly context",
)
async def get_context_history(
    brand_id: str,
    year: int,
    month: int,
    db: aiosqlite.Connection = Depends(get_db),
) -> List[BrandContextHistoryItem]:
    """Fetch all historical snapshots of changes made to the monthly context,
    ordered newest first. Returns an empty list if no history exists.
    """
    async with db.execute(
        """
        SELECT h.* FROM brand_monthly_context_history h
        JOIN brand_monthly_contexts c ON h.context_id = c.id
        WHERE h.brand_id = ? AND h.year = ? AND h.month = ?
        ORDER BY h.saved_at DESC
        """,
        (brand_id, year, month),
    ) as cursor:
        rows = await cursor.fetchall()

    return [_row_to_history(r) for r in rows]
