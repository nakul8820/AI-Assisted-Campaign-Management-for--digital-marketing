from typing import List
import uuid
import logging
import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from database import get_db
from models.brand_key_date import BrandKeyDateCreate, BrandKeyDateUpdate, BrandKeyDateResponse
from routers.brands import verify_api_key

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/brand-key-dates",
    tags=["Company Key Dates"],
    dependencies=[Depends(verify_api_key)]
)

@router.get("/{brand_id}", response_model=List[BrandKeyDateResponse])
async def list_key_dates(brand_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """List all key dates and milestones for a brand."""
    dates = []
    async with db.execute(
        "SELECT * FROM brand_key_dates WHERE brand_id = ? ORDER BY month, day", 
        (brand_id,)
    ) as cursor:
        async for row in cursor:
            d = dict(row)
            d["auto_schedule"] = bool(d["auto_schedule"])
            dates.append(BrandKeyDateResponse(**d))
    return dates

@router.post("/{brand_id}", response_model=BrandKeyDateResponse)
async def create_key_date(brand_id: str, req: BrandKeyDateCreate, db: aiosqlite.Connection = Depends(get_db)):
    """Create a new key date/milestone."""
    date_id = str(uuid.uuid4())
    
    # Check if brand exists
    async with db.execute("SELECT id FROM brands WHERE id = ?", (brand_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="Brand not found")

    await db.execute("""
        INSERT INTO brand_key_dates 
        (id, brand_id, title, description, date_type, month, day, year, founding_year, importance, auto_schedule, post_type_hint, content_angle)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        date_id, brand_id, req.title, req.description, req.date_type, req.month, req.day, 
        req.year, req.founding_year, req.importance, int(req.auto_schedule), req.post_type_hint, req.content_angle
    ))
    await db.commit()
    
    async with db.execute("SELECT * FROM brand_key_dates WHERE id = ?", (date_id,)) as cursor:
        row = await cursor.fetchone()
        d = dict(row)
        d["auto_schedule"] = bool(d["auto_schedule"])
        return BrandKeyDateResponse(**d)

@router.delete("/{brand_id}/{date_id}")
async def delete_key_date(brand_id: str, date_id: str, db: aiosqlite.Connection = Depends(get_db)):
    """Delete a key date."""
    await db.execute("DELETE FROM brand_key_dates WHERE id = ? AND brand_id = ?", (date_id, brand_id))
    await db.commit()
    return {"status": "success", "message": "Date deleted"}
