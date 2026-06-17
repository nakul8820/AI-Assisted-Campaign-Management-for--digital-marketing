"""Post service module.

Handles post approval lists, status edits, manual revisions, history timelines,
and bulk approval operations. Adheres to Python 3.9 type annotations.
"""
import uuid
import logging
from datetime import datetime, date, time
from typing import Any, Dict, List, Optional
import aiosqlite
from fastapi import HTTPException, status, BackgroundTasks

from database import (
    get_posts_by_brand,
    get_posts_pending_approval,
    get_post_with_calendar,
    bulk_update_post_status,
    log_approval_action,
    to_json,
    from_json
)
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
from models.calendar import PostResponse
from services.caption_service import CaptionService
from services.ai_service import AIService
from prompts.creative_prompts import get_creative_brief_prompt
import json

logger = logging.getLogger(__name__)

class PostService:
    """Service class encapsulating business logic for post approval states and revisions."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        """Initialize with active database connection."""
        self.db = db

    async def get_approval_queue(self, brand_id: str) -> ApprovalQueueResponse:
        """Fetch all posts pending approval and calculate queue metadata."""
        # 1. Fetch brand details
        query_brand = "SELECT name FROM brands WHERE id = ?"
        async with self.db.execute(query_brand, (brand_id,)) as cursor:
            brand_row = await cursor.fetchone()
        if not brand_row:
            raise HTTPException(status_code=404, detail="Brand not found")
        brand_name = brand_row["name"]

        # 2. Fetch posts pending approval
        pending_rows = await get_posts_pending_approval(brand_id)

        # 3. Calculate metrics
        by_platform = {}
        by_pillar = {}
        next_post_date = None
        posts = []

        for p in pending_rows:
            posts.append(PostResponse(**p))
            
            plat = p["platform"]
            by_platform[plat] = by_platform.get(plat, 0) + 1
            
            pillar = p["content_pillar"] or "Unassigned"
            by_pillar[pillar] = by_pillar.get(pillar, 0) + 1
            
            s_date = p["scheduled_date"]
            if isinstance(s_date, str):
                s_date = date.fromisoformat(s_date)
            if next_post_date is None or s_date < next_post_date:
                next_post_date = s_date

        return ApprovalQueueResponse(
            brand_id=brand_id,
            brand_name=brand_name,
            total_pending=len(posts),
            posts=posts,
            by_platform=by_platform,
            by_pillar=by_pillar,
            next_post_date=next_post_date
        )

    async def approve_post(self, post_id: str, request: PostApproveRequest) -> PostResponse:
        """Approve a post and log the approval action."""
        # 1. Fetch post
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        # 2. Cannot approve post without a caption
        if not post.get("caption_primary"):
            raise HTTPException(
                status_code=400,
                detail="Cannot approve post without a caption. Generate a caption first."
            )

        # 3. Cannot change status of published posts
        if post.get("status") == "published":
            raise HTTPException(
                status_code=400,
                detail="Cannot change status of published posts."
            )

        # 4. Record previous status
        previous_status = post["status"]

        # 5. Update post status to approved
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "UPDATE posts SET status = 'approved', updated_at = ? WHERE id = ?",
            (now, post_id)
        )
        await self.db.commit()

        # 6. Log to approval_actions
        await log_approval_action(
            post_id=post_id,
            brand_id=post["brand_id"],
            action="approved",
            previous_status=previous_status,
            new_status="approved",
            notes=request.notes
        )

        updated_post = await get_post_with_calendar(post_id)
        return PostResponse(**updated_post)

    async def reject_post(self, post_id: str, request: PostRejectRequest) -> PostResponse:
        """Reject a post and log the action."""
        # 1. Fetch post
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        # 2. Cannot change status of published posts
        if post.get("status") == "published":
            raise HTTPException(
                status_code=400,
                detail="Cannot change status of published posts."
            )

        # 3. Update post status to draft
        previous_status = post["status"]
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "UPDATE posts SET status = 'draft', updated_at = ? WHERE id = ?",
            (now, post_id)
        )
        await self.db.commit()

        # 4. Log to approval_actions
        await log_approval_action(
            post_id=post_id,
            brand_id=post["brand_id"],
            action="rejected",
            previous_status=previous_status,
            new_status="draft",
            notes=request.notes
        )

        updated_post = await get_post_with_calendar(post_id)
        return PostResponse(**updated_post)

    async def edit_post(
        self, post_id: str, request: PostEditRequest, background_tasks: BackgroundTasks
    ) -> PostResponse:
        """Edit post fields, track history, and reset status to draft if approved."""
        # 1. Fetch post
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        # 2. Cannot change status of published posts
        if post.get("status") == "published":
            raise HTTPException(
                status_code=400,
                detail="Cannot change status of published posts."
            )

        previous_status = post["status"]
        edit_count = post.get("edit_count", 0)
        orig_caption_field = post.get("original_caption")

        # 3. Track caption edits specifically
        caption_edited = False
        if request.caption_primary is not None and request.caption_primary != post.get("caption_primary"):
            caption_edited = True
            
            # a. Store edit record in post_edits table
            edit_id = str(uuid.uuid4())
            orig_caption = post.get("caption_primary") or ""
            new_caption = request.caption_primary
            orig_len = len(orig_caption)
            new_len = len(new_caption)
            len_change = new_len - orig_len
            
            insert_edit = """
                INSERT INTO post_edits (
                    id, post_id, brand_id, original_caption, edited_caption,
                    original_length, edited_length, length_change, platform, edit_instruction
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            await self.db.execute(
                insert_edit,
                (edit_id, post_id, post["brand_id"], orig_caption, new_caption,
                 orig_len, new_len, len_change, post["platform"], "manual_edit")
            )
            
            # b. Preserve original AI output
            if not orig_caption_field:
                orig_caption_field = orig_caption
                
            # c. Increment edit count
            edit_count += 1

        # 4. Map dynamic edits to update query
        update_fields = {}
        if request.caption_primary is not None:
            update_fields["caption_primary"] = request.caption_primary
        if request.caption_secondary is not None:
            update_fields["caption_secondary"] = request.caption_secondary
        if request.content_idea is not None:
            update_fields["content_idea"] = request.content_idea
        if request.hook_suggestion is not None:
            update_fields["hook_suggestion"] = request.hook_suggestion
        if request.visual_direction is not None:
            update_fields["visual_direction"] = request.visual_direction
        if request.hashtags_tier1 is not None:
            update_fields["hashtags_tier1"] = to_json(request.hashtags_tier1)
        if request.hashtags_tier2 is not None:
            update_fields["hashtags_tier2"] = to_json(request.hashtags_tier2)
        if request.hashtags_tier3 is not None:
            update_fields["hashtags_tier3"] = to_json(request.hashtags_tier3)
        if request.cta is not None:
            update_fields["cta"] = request.cta
        if request.user_notes is not None:
            update_fields["user_notes"] = request.user_notes
            
        if request.scheduled_date is not None:
            update_fields["scheduled_date"] = request.scheduled_date.isoformat()
            # 5. Update day of week if date changes
            update_fields["day_of_week"] = request.scheduled_date.strftime("%A")
            
        if request.scheduled_time is not None:
            update_fields["scheduled_time"] = request.scheduled_time.isoformat()

        if caption_edited:
            update_fields["original_caption"] = orig_caption_field
            update_fields["edit_count"] = edit_count

        # 6. Revert approved post back to draft
        status_reverted = False
        if previous_status == "approved":
            update_fields["status"] = "draft"
            status_reverted = True

        now = datetime.utcnow().isoformat()
        update_fields["updated_at"] = now

        if update_fields:
            clauses = ", ".join(f"{col} = ?" for col in update_fields.keys())
            query = f"UPDATE posts SET {clauses} WHERE id = ?"
            params = list(update_fields.values()) + [post_id]
            await self.db.execute(query, params)
            await self.db.commit()

        # 7. Log approval timeline history
        if status_reverted:
            await log_approval_action(
                post_id=post_id,
                brand_id=post["brand_id"],
                action="reverted_to_draft",
                previous_status=previous_status,
                new_status="draft",
                notes="caption_edited"
            )
        else:
            await log_approval_action(
                post_id=post_id,
                brand_id=post["brand_id"],
                action="edited",
                previous_status=previous_status,
                new_status=post["status"] if "status" not in update_fields else update_fields["status"],
                notes="manual_edit"
            )

        # 9. Trigger background edit pattern learning task if multiple of 10 edits
        async with self.db.execute("SELECT COUNT(*) as count FROM post_edits WHERE brand_id = ?", (post["brand_id"],)) as cursor:
            cnt_row = await cursor.fetchone()
            total_edits = cnt_row["count"] if cnt_row else 0

        if total_edits >= 10 and total_edits % 10 == 0:
            caption_service = CaptionService(self.db)
            background_tasks.add_task(caption_service.analyse_edit_patterns, post["brand_id"])

        updated_post = await get_post_with_calendar(post_id)
        return PostResponse(**updated_post)

    async def request_changes(self, post_id: str, request: PostRequestChangesRequest) -> PostResponse:
        """Flag changes requested on a post and log history."""
        # 1. Fetch post
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        # 2. Update status and notes
        previous_status = post["status"]
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "UPDATE posts SET status = 'draft', user_notes = ?, updated_at = ? WHERE id = ?",
            (request.changes_requested, now, post_id)
        )
        await self.db.commit()

        # 3. Log to approval actions
        await log_approval_action(
            post_id=post_id,
            brand_id=post["brand_id"],
            action="changes_requested",
            previous_status=previous_status,
            new_status="draft",
            notes=request.changes_requested
        )

        updated_post = await get_post_with_calendar(post_id)
        return PostResponse(**updated_post)

    async def bulk_approve(self, brand_id: str, request: BulkApproveRequest) -> BulkActionResponse:
        """Validate and approve a batch of post IDs in bulk."""
        if not request.post_ids:
            return BulkActionResponse(
                success_count=0,
                failed_count=0,
                failed_ids=[],
                message="No post IDs provided."
            )

        # 1. Fetch posts and validate ownership
        placeholders = ", ".join("?" for _ in request.post_ids)
        query = f"SELECT id, brand_id, status, caption_primary FROM posts WHERE id IN ({placeholders})"
        async with self.db.execute(query, request.post_ids) as cursor:
            rows = await cursor.fetchall()

        posts_by_id = {r["id"]: dict(r) for r in rows}
        valid_ids = []
        failed_ids = []

        for p_id in request.post_ids:
            p = posts_by_id.get(p_id)
            if not p:
                failed_ids.append(p_id)
                continue
            # Ownership check: must belong to the brand_id
            if p["brand_id"] != brand_id:
                failed_ids.append(p_id)
                continue
            # Check has caption
            if not p.get("caption_primary"):
                failed_ids.append(p_id)
                continue
            # Check not published
            if p["status"] == "published":
                failed_ids.append(p_id)
                continue

            valid_ids.append(p_id)

        # 2. Bulk update status in DB
        success_count = 0
        if valid_ids:
            success_count = await bulk_update_post_status(valid_ids, "approved")
            # Log append-only action
            for p_id in valid_ids:
                p = posts_by_id[p_id]
                await log_approval_action(
                    post_id=p_id,
                    brand_id=brand_id,
                    action="approved",
                    previous_status=p["status"],
                    new_status="approved",
                    notes="bulk_approved"
                )

        return BulkActionResponse(
            success_count=success_count,
            failed_count=len(failed_ids),
            failed_ids=failed_ids,
            message=f"Successfully approved {success_count} posts. Failed to approve {len(failed_ids)} posts."
        )

    async def get_post_history(self, post_id: str) -> PostHistoryResponse:
        """Collect timeline of approval actions and caption edits."""
        # 1. Fetch post
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        # 2. Fetch approval actions
        query_actions = "SELECT * FROM approval_actions WHERE post_id = ? ORDER BY actioned_at DESC"
        async with self.db.execute(query_actions, (post_id,)) as cursor:
            action_rows = await cursor.fetchall()
        actions = [dict(a) for a in action_rows]

        # 3. Fetch caption edits
        query_edits = "SELECT * FROM post_edits WHERE post_id = ? ORDER BY edit_timestamp DESC"
        async with self.db.execute(query_edits, (post_id,)) as cursor:
            edit_rows = await cursor.fetchall()
        edits = [dict(e) for e in edit_rows]

        return PostHistoryResponse(
            post_id=post_id,
            current_status=post["status"],
            edit_count=post.get("edit_count", 0),
            approval_actions=actions,
            caption_edits=edits
        )

    async def get_posts(
        self, brand_id: str, status: Optional[str], platform: Optional[str], month: Optional[int], year: Optional[int]
    ) -> List[PostResponse]:
        """Fetch posts with optional filter sets."""
        rows = await get_posts_by_brand(brand_id, status, platform, month, year)
        return [PostResponse(**r) for r in rows]

    async def create_manual_post(self, brand_id: str, request: ManualPostCreate) -> PostResponse:
        """Create a new manual post, auto-creating a calendar for that month if needed."""
        # Check brand
        async with self.db.execute("SELECT id FROM brands WHERE id = ?", (brand_id,)) as cursor:
            if not await cursor.fetchone():
                raise HTTPException(status_code=404, detail="Brand not found")
        
        m = request.scheduled_date.month
        y = request.scheduled_date.year
        
        # Check if calendar exists
        async with self.db.execute("SELECT id FROM calendars WHERE brand_id = ? AND month = ? AND year = ?", (brand_id, m, y)) as cursor:
            cal_row = await cursor.fetchone()
            
        if cal_row:
            calendar_id = cal_row["id"]
        else:
            calendar_id = str(uuid.uuid4())
            await self.db.execute(
                "INSERT INTO calendars (id, brand_id, month, year, status, total_posts, generated_at) VALUES (?, ?, ?, ?, 'approved', 0, ?)",
                (calendar_id, brand_id, m, y, datetime.utcnow().isoformat())
            )
            
        # Create post
        post_id = str(uuid.uuid4())
        await self.db.execute("""
            INSERT INTO posts (
                id, calendar_id, brand_id, scheduled_date, scheduled_time, day_of_week, 
                platform, post_type, content_pillar, content_idea, priority, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft')
        """, (
            post_id, calendar_id, brand_id, request.scheduled_date.isoformat(),
            request.scheduled_time.isoformat() if request.scheduled_time else None,
            request.scheduled_date.strftime("%A"), request.platform, request.post_type,
            request.content_pillar, request.content_idea, request.priority
        ))
        await self.db.commit()
        
        updated_post = await get_post_with_calendar(post_id)
        return PostResponse(**updated_post)

    async def suggest_creative_brief(self, post_id: str, request: CreativeBriefRequest) -> CreativeBriefResponse:
        """Generate a hook, visual direction, and angle for a manual post idea."""
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")
            
        async with self.db.execute("SELECT * FROM brands WHERE id = ?", (post["brand_id"],)) as cursor:
            brand_row = await cursor.fetchone()
            brand = dict(brand_row)
            
        prompt = get_creative_brief_prompt(
            brand=brand, 
            platform=post["platform"], 
            post_type=post["post_type"], 
            user_idea=request.user_idea
        )
        
        ai = AIService()
        try:
            brief = await ai.generate_json(prompt)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"AI failed to return valid JSON brief: {str(e)}")
            
        # Update post with new fields
        await self.db.execute("""
            UPDATE posts 
            SET hook_suggestion = ?, visual_direction = ?, content_idea = ?, content_pillar = COALESCE(content_pillar, ?)
            WHERE id = ?
        """, (
            brief.get("hook_suggestion", ""), 
            brief.get("visual_direction", ""), 
            brief.get("copywriting_angle", ""), 
            brief.get("content_pillar"),
            post_id
        ))
        await self.db.commit()
        
        return CreativeBriefResponse(
            hook_suggestion=brief.get("hook_suggestion", ""),
            visual_direction=brief.get("visual_direction", ""),
            copywriting_angle=brief.get("copywriting_angle", ""),
            content_pillar=brief.get("content_pillar")
        )

    async def delete_post(self, post_id: str) -> None:
        """Permanently delete a post from the database."""
        post = await get_post_with_calendar(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found")
        await self.db.execute("DELETE FROM post_edits WHERE post_id = ?", (post_id,))
        await self.db.execute("DELETE FROM approval_actions WHERE post_id = ?", (post_id,))
        await self.db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        await self.db.commit()
