"""API router for caption-related endpoints.

Exposes endpoints protected by API key verification for generating, refining,
and querying captions and learning patterns.
"""
import logging
from typing import List
import aiosqlite
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status

from database import get_db
from models.caption import (
    CaptionGenerateRequest,
    CaptionRefineRequest,
    CaptionBatchGenerateRequest,
    CaptionResponse,
    BatchCaptionResponse,
    EditPatternResponse
)
from routers.brands import verify_api_key
from services.caption_service import CaptionService
from services.ai_service import AIQuotaExhaustedError

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/captions",
    tags=["Captions & Learning Engine"],
    dependencies=[Depends(verify_api_key)]
)

@router.post(
    "/generate",
    response_model=CaptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate copy/caption details for a post"
)
async def generate_caption(
    payload: CaptionGenerateRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> CaptionResponse:
    """Generate or retrieve a caption for a single post draft."""
    service = CaptionService(db)
    try:
        return await service.generate_caption(payload)
    except AIQuotaExhaustedError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI quota exhausted: {str(e)}"
        )

@router.post(
    "/refine",
    response_model=CaptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Refine a generated caption"
)
async def refine_caption(
    payload: CaptionRefineRequest,
    background_tasks: BackgroundTasks,
    db: aiosqlite.Connection = Depends(get_db)
) -> CaptionResponse:
    """Refine an existing caption draft and analyze historical patterns in background."""
    service = CaptionService(db)
    try:
        return await service.refine_caption(payload, background_tasks)
    except AIQuotaExhaustedError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI quota exhausted: {str(e)}"
        )

@router.post(
    "/batch-generate",
    response_model=BatchCaptionResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate captions in batch for a calendar"
)
async def batch_generate_captions(
    payload: CaptionBatchGenerateRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> BatchCaptionResponse:
    """Batch generate captions for posts in a monthly calendar."""
    service = CaptionService(db)
    try:
        return await service.batch_generate_captions(payload)
    except AIQuotaExhaustedError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI quota exhausted: {str(e)}"
        )

@router.get(
    "/post/{post_id}",
    response_model=CaptionResponse,
    summary="Get existing caption for a post"
)
async def get_caption_for_post(
    post_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> CaptionResponse:
    """Retrieve the caption for a post."""
    service = CaptionService(db)
    return await service.get_caption_for_post(post_id)

@router.post(
    "/analyse-patterns/{brand_id}",
    response_model=EditPatternResponse,
    summary="Trigger analysis of human edit patterns for a brand"
)
async def analyse_edit_patterns(
    brand_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> EditPatternResponse:
    """Manually invoke analysis on historical human edits to build voice preferences."""
    service = CaptionService(db)
    return await service.analyse_edit_patterns(brand_id)

@router.get(
    "/edit-history/{post_id}",
    response_model=List[dict],
    summary="Get edit history for a post"
)
async def get_edit_history(
    post_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> List[dict]:
    """Retrieve all logged human-edited versions and instructions for a post."""
    query = """
        SELECT * FROM post_edits 
        WHERE post_id = ? 
        ORDER BY edit_timestamp DESC
    """
    async with db.execute(query, (post_id,)) as cursor:
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]
