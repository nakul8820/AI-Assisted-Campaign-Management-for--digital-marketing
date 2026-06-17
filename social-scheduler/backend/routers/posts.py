"""API router for post approvals, bulk actions, workflow queues, edits, and history.

Protected by API key verification header. Adheres to Python 3.9 type annotations.
"""
import logging
from typing import List, Optional
import aiosqlite
from fastapi import APIRouter, Depends, BackgroundTasks, status, Query

from database import get_db
from routers.brands import verify_api_key
from models.calendar import PostResponse
from models.post import (
    PostApproveRequest,
    PostRejectRequest,
    PostEditRequest,
    PostRequestChangesRequest,
    BulkApproveRequest,
    BulkActionResponse,
    ApprovalQueueResponse,
    PostHistoryResponse,
    ManualPostCreate,
    CreativeBriefRequest,
    CreativeBriefResponse
)
from services.post_service import PostService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/posts",
    tags=["Posts & Workflow"],
    dependencies=[Depends(verify_api_key)]
)

@router.get("/{brand_id}/queue", response_model=ApprovalQueueResponse, summary="Get pending approval queue")
async def get_approval_queue(
    brand_id: str, 
    db: aiosqlite.Connection = Depends(get_db)
) -> ApprovalQueueResponse:
    """Fetch metadata and list of posts pending approval for a brand."""
    service = PostService(db)
    return await service.get_approval_queue(brand_id)

@router.get("/single/{post_id}", response_model=PostResponse, summary="Get a single post by ID")
async def get_single_post(
    post_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Retrieve full details of a single post."""
    from database import get_post_with_calendar
    post = await get_post_with_calendar(post_id)
    if not post:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Post not found")
    return PostResponse(**post)

@router.get("/{brand_id}", response_model=List[PostResponse], summary="List and filter posts for a brand")
async def get_posts(
    brand_id: str,
    status: Optional[str] = Query(None, description="Filter posts by workflow status"),
    platform: Optional[str] = Query(None, description="Filter posts by social platform name"),
    month: Optional[int] = Query(None, description="Filter posts by scheduled month"),
    year: Optional[int] = Query(None, description="Filter posts by scheduled year"),
    campaign_id: Optional[str] = Query(None, description="Filter posts by campaign ID"),
    db: aiosqlite.Connection = Depends(get_db)
) -> List[PostResponse]:
    """Retrieve all posts for a brand with optional status, platform, date, and campaign filters."""
    service = PostService(db)
    posts = await service.get_posts(brand_id, status, platform, month, year)
    # Filter by campaign_id in Python (avoids touching DB layer)
    if campaign_id:
        posts = [p for p in posts if getattr(p, 'campaign_id', None) == campaign_id]
    return posts

@router.post("/{post_id}/approve", response_model=PostResponse, summary="Approve a post")
async def approve_post(
    post_id: str,
    payload: PostApproveRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Update post status to 'approved' and log the action."""
    service = PostService(db)
    return await service.approve_post(post_id, payload)

@router.post("/{post_id}/reject", response_model=PostResponse, summary="Reject a post")
async def reject_post(
    post_id: str,
    payload: PostRejectRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Update post status to 'draft' and log rejection action."""
    service = PostService(db)
    return await service.reject_post(post_id, payload)

@router.put("/{post_id}/edit", response_model=PostResponse, summary="Edit a post's content")
async def edit_post(
    post_id: str,
    payload: PostEditRequest,
    background_tasks: BackgroundTasks,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Partially update post fields and reset status to draft if approved."""
    service = PostService(db)
    return await service.edit_post(post_id, payload, background_tasks)

@router.post("/{post_id}/request-changes", response_model=PostResponse, summary="Request changes on a post")
async def request_changes(
    post_id: str,
    payload: PostRequestChangesRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Revert status to draft and save instruction requirements."""
    service = PostService(db)
    return await service.request_changes(post_id, payload)

@router.post("/{brand_id}/bulk-approve", response_model=BulkActionResponse, summary="Bulk approve multiple posts")
async def bulk_approve(
    brand_id: str,
    payload: BulkApproveRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> BulkActionResponse:
    """Approve a list of post IDs at once, validating brand ownership."""
    service = PostService(db)
    return await service.bulk_approve(brand_id, payload)

@router.get("/{post_id}/history", response_model=PostHistoryResponse, summary="Get post revision history timeline")
async def get_post_history(
    post_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostHistoryResponse:
    """Get history timeline for a single post."""
    service = PostService(db)
    return await service.get_post_history(post_id)

@router.post("/{brand_id}/manual-post", response_model=PostResponse, summary="Manually create a post")
async def create_manual_post(
    brand_id: str,
    payload: ManualPostCreate,
    db: aiosqlite.Connection = Depends(get_db)
) -> PostResponse:
    """Create a manual post on the calendar. Auto-creates calendar if needed."""
    service = PostService(db)
    return await service.create_manual_post(brand_id, payload)

@router.post("/{post_id}/suggest-creative", response_model=CreativeBriefResponse, summary="Get AI creative suggestions")
async def suggest_creative_brief(
    post_id: str,
    payload: CreativeBriefRequest,
    db: aiosqlite.Connection = Depends(get_db)
) -> CreativeBriefResponse:
    """Generate a creative brief (hook, visual, copy angle) for a manual post idea."""
    service = PostService(db)
    return await service.suggest_creative_brief(post_id, payload)

@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a post")
async def delete_post(
    post_id: str,
    db: aiosqlite.Connection = Depends(get_db)
) -> None:
    """Delete a single post from the calendar permanently."""
    service = PostService(db)
    await service.delete_post(post_id)
    return None
