"""Caption service module.

Handles single caption generation, iterative refinement, batch caption 
generation, and automated human-edit pattern analysis in SQLite.
"""
import asyncio
import logging
import uuid
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
import aiosqlite
from fastapi import HTTPException, status, BackgroundTasks

from database import update_post_caption, get_db_path, from_json, to_json, JSON_FIELDS
from models.caption import (
    CaptionGenerateRequest,
    CaptionRefineRequest,
    CaptionBatchGenerateRequest,
    CaptionResponse,
    BatchCaptionResponse,
    EditPatternResponse,
    EngagementScore
)
from services.brand_service import BrandService
from services.ai_service import AIService

logger = logging.getLogger(__name__)

class CaptionService:
    """Service class encapsulating business logic for AI Caption generation & refinement."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        """Initialize with active database connection and Gemini service.
        
        Args:
            db: The async aiosqlite Connection object.
        """
        self.db = db
        self.gemini = AIService()

    def _validate_caption_json(self, res: Any) -> List[str]:
        """Validate that all required fields are present in the Gemini JSON.
        
        Args:
            res: Decoded JSON dictionary from Gemini.
            
        Returns:
            A list of validation error message strings.
        """
        errors = []
        if not isinstance(res, dict):
            return ["Response from Gemini is not a JSON object"]
            
        required_fields = ["caption_primary", "hashtags_tier1", "hashtags_tier2", "hashtags_tier3", "cta", "character_count", "engagement_score", "improvement_tip"]
        for f in required_fields:
            if f not in res or res[f] is None:
                errors.append(f"Missing required field '{f}'")
                
        score = res.get("engagement_score")
        if not isinstance(score, dict):
            errors.append("engagement_score is not a JSON object")
        else:
            score_fields = ["hook_strength", "readability", "local_relevance", "cta_clarity", "brand_voice_match", "overall"]
            for sf in score_fields:
                if sf not in score or score[sf] is None:
                    errors.append(f"Missing engagement score rating '{sf}'")
                    
        return errors

    async def generate_caption(self, request: CaptionGenerateRequest) -> CaptionResponse:
        """Generate a caption for a single post draft.
        
        Fetches the brand summary, checks editing patterns, formats, invokes Gemini,
        saves results, and keeps track of original versions if regenerating.
        
        Args:
            request: The CaptionGenerateRequest schema.
            
        Returns:
            The populated CaptionResponse object.
        """
        logger.info("Generating caption for post=%s, force_regenerate=%s", request.post_id, request.force_regenerate)
        
        # 1. Fetch post from database
        query_post = "SELECT * FROM posts WHERE id = ?"
        async with self.db.execute(query_post, (request.post_id,)) as cursor:
            post_row = await cursor.fetchone()
        if not post_row:
            raise HTTPException(status_code=404, detail="Post not found")
        post = dict(post_row)
        
        # Deserialize list/dict fields of post for easy usage
        for col in JSON_FIELDS:
            if col in post:
                post[col] = from_json(post[col])
                if col.startswith("hashtags_") and post[col] is None:
                    post[col] = []
                    
        # 3. If post.caption_primary exists and force_regenerate is False
        if post.get("caption_primary") and not request.force_regenerate:
            logger.info("Caption already exists and force_regenerate is False. Returning existing caption.")
            return await self.get_caption_for_post(request.post_id)
            
        # 2. Fetch brand profile
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(post["brand_id"])
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary") or ""
        
        # 4. Get editing_pattern
        editing_pattern = brand.get("performance_edits_pattern")
        
        # 4.5 Fetch Instagram Insights
        instagram_insights = None
        async with self.db.execute("SELECT * FROM client_insights WHERE brand_id = ?", (post["brand_id"],)) as cursor:
            insights_row = await cursor.fetchone()
            if insights_row:
                instagram_insights = dict(insights_row)
        
        # 5. Build prompt
        from prompts.caption_prompts import get_caption_generation_prompt
        primary_lang = brand.get("audience_primary_language") or "English"
        secondary_lang = brand.get("audience_secondary_language")
        
        prompt = get_caption_generation_prompt(
            brand=brand,
            brand_summary=brand_summary,
            post=post,
            platform=post["platform"],
            primary_language=primary_lang,
            secondary_language=secondary_lang,
            editing_pattern=editing_pattern,
            instagram_insights=instagram_insights
        )
        
        # 6. Call gemini
        temp = 1.0 + (request.creativity_level * 0.2)
        start_time = time.time()
        gemini_res = await self.gemini.generate_json(prompt, temperature=temp)
        duration_ms = int((time.time() - start_time) * 1000)
        logger.info("Gemini single caption call (1 post) completed in %d ms", duration_ms)
        
        # 7. Validate response has all required fields
        errors = self._validate_caption_json(gemini_res)
        if errors:
            logger.error("Gemini caption generation failed validation: %s", errors)
            raise ValueError(f"Failed to generate valid caption: {', '.join(errors)}")
            
        # 8. Update post in database
        score_data = gemini_res.get("engagement_score") or {}
        
        # Store original caption if regenerating
        old_caption_primary = post.get("caption_primary")
        edit_count = post.get("edit_count", 0)
        if old_caption_primary:
            edit_count += 1
            if not post.get("original_caption"):
                await self.db.execute(
                    "UPDATE posts SET original_caption = ? WHERE id = ?",
                    (old_caption_primary, request.post_id)
                )
                await self.db.commit()
                
        caption_data = {
            "caption_primary": gemini_res.get("caption_primary"),
            "caption_secondary": gemini_res.get("caption_secondary"),
            "hashtags_tier1": gemini_res.get("hashtags_tier1") or [],
            "hashtags_tier2": gemini_res.get("hashtags_tier2") or [],
            "hashtags_tier3": gemini_res.get("hashtags_tier3") or [],
            "cta": gemini_res.get("cta"),
            "character_count": gemini_res.get("character_count"),
            "engagement_score": score_data,
            "improvement_tip": gemini_res.get("improvement_tip"),
            "updated_at": datetime.utcnow().isoformat(),
            "edit_count": edit_count
        }
        
        await update_post_caption(request.post_id, caption_data)
        
        return await self.get_caption_for_post(request.post_id)

    async def refine_caption(
        self, request: CaptionRefineRequest, background_tasks: BackgroundTasks
    ) -> CaptionResponse:
        """Refine an existing caption based on human input instructions.
        
        Tracks original copy versions in `post_edits` and evaluates if a new background 
        pattern summary cycle needs to be executed.
        
        Args:
            request: The CaptionRefineRequest payload.
            background_tasks: FastAPI background worker context.
            
        Returns:
            The refined CaptionResponse object.
        """
        logger.info("Refining caption for post=%s with instruction='%s'", request.post_id, request.instruction)
        
        # 1. Fetch post
        query_post = "SELECT * FROM posts WHERE id = ?"
        async with self.db.execute(query_post, (request.post_id,)) as cursor:
            post_row = await cursor.fetchone()
        if not post_row:
            raise HTTPException(status_code=404, detail="Post not found")
        post = dict(post_row)
        
        # 2. Raise 400 if post.caption_primary is None
        if not post.get("caption_primary"):
            raise HTTPException(
                status_code=400,
                detail="No caption generated yet — call /generate first"
            )
            
        # 3. Fetch brand profile
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(post["brand_id"])
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary") or ""
        
        # Deserialize post score for prompting
        orig_score = from_json(post["engagement_score"]) or {}
        
        # 4. Store current caption as original before refining: Insert into post_edits table
        edit_id = str(uuid.uuid4())
        orig_caption = post["caption_primary"]
        orig_len = len(orig_caption)
        
        # Insert initial edit record
        insert_edit = """
            INSERT INTO post_edits (
                id, post_id, brand_id, original_caption, original_length, platform, edit_instruction
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        await self.db.execute(
            insert_edit,
            (edit_id, request.post_id, post["brand_id"], orig_caption, orig_len, post["platform"], request.instruction)
        )
        await self.db.commit()
        
        # 5. Build refine prompt
        from prompts.caption_prompts import get_caption_refine_prompt
        primary_lang = brand.get("audience_primary_language") or "English"
        secondary_lang = brand.get("audience_secondary_language")
        
        prompt = get_caption_refine_prompt(
            brand_summary=brand_summary,
            original_caption=orig_caption,
            platform=post["platform"],
            instruction=request.instruction,
            original_score=orig_score,
            primary_language=primary_lang,
            secondary_language=secondary_lang
        )
        
        # 6. Call Gemini
        temp = 1.0 + (request.creativity_level * 0.2)
        start_time = time.time()
        gemini_res = await self.gemini.generate_json(prompt, temperature=temp)
        duration_ms = int((time.time() - start_time) * 1000)
        logger.info("Gemini refine caption call completed in %d ms", duration_ms)
        
        # Validate response
        errors = self._validate_caption_json(gemini_res)
        if errors:
            logger.error("Gemini refine caption failed validation: %s", errors)
            raise ValueError(f"Failed to refine caption: {', '.join(errors)}")
            
        # 7. Update post with refined caption
        edit_count = post.get("edit_count", 0) + 1
        
        # Save original caption in posts if not already stored
        if not post.get("original_caption"):
            await self.db.execute(
                "UPDATE posts SET original_caption = ? WHERE id = ?",
                (orig_caption, request.post_id)
            )
            await self.db.commit()
            
        caption_data = {
            "caption_primary": gemini_res.get("caption_primary"),
            "caption_secondary": gemini_res.get("caption_secondary"),
            "hashtags_tier1": gemini_res.get("hashtags_tier1") or [],
            "hashtags_tier2": gemini_res.get("hashtags_tier2") or [],
            "hashtags_tier3": gemini_res.get("hashtags_tier3") or [],
            "cta": gemini_res.get("cta"),
            "character_count": gemini_res.get("character_count"),
            "engagement_score": gemini_res.get("engagement_score"),
            "improvement_tip": gemini_res.get("improvement_tip"),
            "updated_at": datetime.utcnow().isoformat(),
            "edit_count": edit_count
        }
        
        await update_post_caption(request.post_id, caption_data)
        
        # 8. Complete the post_edits record
        new_caption = gemini_res.get("caption_primary")
        new_len = len(new_caption)
        len_change = new_len - orig_len
        
        update_edit = """
            UPDATE post_edits
            SET edited_caption = ?, edited_length = ?, length_change = ?
            WHERE id = ?
        """
        await self.db.execute(update_edit, (new_caption, new_len, len_change, edit_id))
        await self.db.commit()
        
        # 10. Check if brand has accumulated 10+ new edits since last pattern analysis
        async with self.db.execute("SELECT COUNT(*) as cnt FROM post_edits WHERE brand_id = ?", (post["brand_id"],)) as cursor:
            cnt_row = await cursor.fetchone()
            total_edits = cnt_row["cnt"] if cnt_row else 0
            
        if total_edits >= 10 and total_edits % 10 == 0:
            logger.info("Brand %s has accumulated %d edits. Scheduling edit pattern analysis.", post["brand_id"], total_edits)
            background_tasks.add_task(_run_analyse_edit_patterns_bg, post["brand_id"])
            
        return await self.get_caption_for_post(request.post_id)

    async def batch_generate_captions(self, request: CaptionBatchGenerateRequest) -> BatchCaptionResponse:
        """Batch generate captions for an entire monthly calendar schedule.
        
        Splits queries into logical sub-batches of 10 max to optimize Gemini context,
        handling partial generation failures gracefully.
        
        Args:
            request: The CaptionBatchGenerateRequest payload.
            
        Returns:
            The BatchCaptionResponse object summary details.
        """
        logger.info("Batch generating captions for calendar=%s", request.calendar_id)
        
        # 1. Fetch all posts for calendar_id
        query = "SELECT * FROM posts WHERE calendar_id = ?"
        async with self.db.execute(query, (request.calendar_id,)) as cursor:
            rows = await cursor.fetchall()
        posts = [dict(r) for r in rows]
        
        total_posts = len(posts)
        
        # 2. Apply platform_filter if provided
        if request.platform_filter:
            posts = [p for p in posts if p["platform"] in request.platform_filter]
            
        # 3. If overwrite_existing is False: filter out posts that already have captions
        skipped_count = 0
        if not request.overwrite_existing:
            original_len = len(posts)
            posts = [p for p in posts if not p.get("caption_primary")]
            skipped_count = original_len - len(posts)
            
        # 4. If no posts to process: return empty response
        if not posts:
            logger.info("No posts to process for batch generation.")
            return BatchCaptionResponse(
                calendar_id=request.calendar_id,
                total_posts=total_posts,
                captions_generated=0,
                captions_skipped=skipped_count,
                failed_post_ids=[],
                results=[]
            )
            
        # 5. Fetch brand profile
        brand_id = posts[0]["brand_id"]
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(brand_id)
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary") or ""
        primary_lang = brand.get("audience_primary_language") or "English"
        secondary_lang = brand.get("audience_secondary_language")
        
        # 5.5 Fetch Instagram Insights
        instagram_insights = None
        async with self.db.execute("SELECT * FROM client_insights WHERE brand_id = ?", (brand_id,)) as cursor:
            insights_row = await cursor.fetchone()
            if insights_row:
                instagram_insights = dict(insights_row)

        # 6. Split posts into batches of 10 max
        batches = [posts[i:i + 10] for i in range(0, len(posts), 10)]
        
        generated_results = []
        failed_ids = []
        generated_count = 0
        
        from prompts.caption_prompts import get_batch_caption_prompt
        
        for b_idx, batch in enumerate(batches):
            logger.info("Processing caption generation batch %d/%d (post count: %d)...", b_idx + 1, len(batches), len(batch))
            
            # Prepare batch posts dictionaries with deserialized strings
            batch_posts_data = []
            for p in batch:
                p_copy = dict(p)
                for col in JSON_FIELDS:
                    if col in p_copy:
                        p_copy[col] = from_json(p_copy[col])
                        if col.startswith("hashtags_") and p_copy[col] is None:
                            p_copy[col] = []
                batch_posts_data.append(p_copy)
                
            prompt = get_batch_caption_prompt(
                brand_summary=brand_summary,
                brand=brand,
                posts=batch_posts_data,
                primary_language=primary_lang,
                secondary_language=secondary_lang,
                instagram_insights=instagram_insights
            )
            
            try:
                start_time = time.time()
                gemini_res = await self.gemini.generate_json(prompt)
                duration_ms = int((time.time() - start_time) * 1000)
                logger.info("Gemini batch caption call (post count: %d) completed in %d ms", len(batch), duration_ms)
                
                # Gemini batch caption output MUST be validated:
                # - Must be a list
                if not isinstance(gemini_res, list):
                    logger.error("Gemini batch response is not a list: %s", gemini_res)
                    failed_ids.extend([p["id"] for p in batch])
                    continue
                    
                # Match results to posts by post_id
                matched_ids_in_batch = set()
                for item in gemini_res:
                    if not isinstance(item, dict):
                        continue
                    p_id = item.get("post_id")
                    if not p_id:
                        continue
                        
                    # Find matching post in batch
                    matching_post = next((p for p in batch if p["id"] == p_id), None)
                    if not matching_post:
                        logger.warning("Gemini returned post_id %s which is not in current batch.", p_id)
                        continue
                        
                    matched_ids_in_batch.add(p_id)
                    
                    # Update each matched post in database
                    item_score = item.get("engagement_score") or {}
                    overall_score = item_score.get("overall", 5)
                    
                    score_obj = {
                        "hook_strength": item_score.get("hook_strength", overall_score),
                        "readability": item_score.get("readability", overall_score),
                        "local_relevance": item_score.get("local_relevance", overall_score),
                        "cta_clarity": item_score.get("cta_clarity", overall_score),
                        "brand_voice_match": item_score.get("brand_voice_match", overall_score),
                        "overall": overall_score
                    }
                    
                    # Store original caption if regenerating
                    old_caption = matching_post.get("caption_primary")
                    edit_count = matching_post.get("edit_count", 0)
                    if old_caption:
                        edit_count += 1
                        if not matching_post.get("original_caption"):
                            await self.db.execute(
                                "UPDATE posts SET original_caption = ? WHERE id = ?",
                                (old_caption, p_id)
                            )
                            await self.db.commit()
                            
                    char_count = item.get("character_count")
                    if char_count is None:
                        char_count = len(item.get("caption_primary") or "")
                        
                    caption_data = {
                        "caption_primary": item.get("caption_primary"),
                        "caption_secondary": item.get("caption_secondary"),
                        "hashtags_tier1": item.get("hashtags_tier1") or [],
                        "hashtags_tier2": item.get("hashtags_tier2") or [],
                        "hashtags_tier3": item.get("hashtags_tier3") or [],
                        "cta": item.get("cta") or "",
                        "character_count": char_count,
                        "engagement_score": score_obj,
                        "improvement_tip": item.get("improvement_tip") or "Great post.",
                        "updated_at": datetime.utcnow().isoformat(),
                        "edit_count": edit_count
                    }
                    
                    await update_post_caption(p_id, caption_data)
                    generated_count += 1
                    
                    # Add to response results
                    caption_resp = await self.get_caption_for_post(p_id)
                    generated_results.append(caption_resp)
                    
                # Track failed post_ids for any that don't have a matching result in output
                for p in batch:
                    if p["id"] not in matched_ids_in_batch:
                        logger.error("Post %s has no matching result generated.", p["id"])
                        failed_ids.append(p["id"])
                        
            except Exception as e:
                logger.error("Failed to generate batch %d: %s", b_idx + 1, str(e), exc_info=True)
                failed_ids.extend([p["id"] for p in batch])
                continue
                
        return BatchCaptionResponse(
            calendar_id=request.calendar_id,
            total_posts=total_posts,
            captions_generated=generated_count,
            captions_skipped=skipped_count,
            failed_post_ids=failed_ids,
            results=generated_results
        )

    async def analyse_edit_patterns(
        self, brand_id: str, db: Optional[aiosqlite.Connection] = None
    ) -> EditPatternResponse:
        """Analyze recent human modifications of captions to learn writing preferences.
        
        Synthesizes editing preferences and updates the brand profile context.
        When called from a background task (db=None), opens its own DB connection
        so it doesn't depend on the request-scoped connection that has been closed.
        
        Args:
            brand_id: The UUID of the brand.
            db: Optional existing DB connection. Opens a fresh one if None.
            
        Returns:
            The EditPatternResponse representation summary.
        """
        logger.info("Analyzing edit patterns for brand %s", brand_id)

        # Open a fresh connection when called from background task
        own_db = db is None
        if own_db:
            db = await aiosqlite.connect(get_db_path())
            db.row_factory = aiosqlite.Row

        try:
            # 1. Fetch last 20 edit records for this brand
            query_edits = """
                SELECT original_caption, edited_caption, length_change, platform
                FROM post_edits
                WHERE brand_id = ?
                ORDER BY edit_timestamp DESC
                LIMIT 20
            """
            async with db.execute(query_edits, (brand_id,)) as cursor:
                rows = await cursor.fetchall()
                
            # Fetch brand details
            async with db.execute("SELECT name, industry, city, performance_edits_pattern FROM brands WHERE id = ?", (brand_id,)) as cursor:
                brand_row = await cursor.fetchone()
            if not brand_row:
                raise HTTPException(status_code=404, detail="Brand not found")
                
            brand_name = brand_row["name"]
            industry = brand_row["industry"]
            city = brand_row["city"]
            existing_pattern = brand_row["performance_edits_pattern"] or ""
            
            # 2. If fewer than 5 edits: return existing pattern without regenerating
            if len(rows) < 5:
                logger.info("Fewer than 5 edits found (%d). Skipping analysis.", len(rows))
                return EditPatternResponse(
                    brand_id=brand_id,
                    edits_analysed=len(rows),
                    pattern_summary=existing_pattern,
                    updated_at=datetime.utcnow()
                )
                
            # 3. Build edit_pairs list
            edit_pairs = []
            for r in rows:
                edit_pairs.append({
                    "original_caption": r["original_caption"],
                    "edited_caption": r["edited_caption"],
                    "length_change": r["length_change"],
                    "platform": r["platform"]
                })
                
            # 4. Call AI service
            from prompts.caption_prompts import get_edit_pattern_analysis_prompt
            prompt = get_edit_pattern_analysis_prompt(brand_name, industry, city, edit_pairs)
            
            start_time = time.time()
            pattern_summary = await self.gemini.generate(prompt)
            duration_ms = int((time.time() - start_time) * 1000)
            logger.info("Edit pattern analysis completed in %d ms", duration_ms)
            
            # 5. Update brand
            now = datetime.utcnow().isoformat()
            await db.execute(
                "UPDATE brands SET performance_edits_pattern = ?, updated_at = ? WHERE id = ?",
                (pattern_summary, now, brand_id)
            )
            await db.commit()
            
            return EditPatternResponse(
                brand_id=brand_id,
                edits_analysed=len(rows),
                pattern_summary=pattern_summary,
                updated_at=datetime.utcnow()
            )
        finally:
            if own_db:
                await db.close()

    async def get_caption_for_post(self, post_id: str) -> CaptionResponse:
        """Fetch the current caption parameters generated for a post.
        
        Args:
            post_id: The UUID of the post.
            
        Returns:
            The CaptionResponse details.
            
        Raises:
            HTTPException: 404 if post or caption does not exist.
        """
        query = "SELECT * FROM posts WHERE id = ?"
        async with self.db.execute(query, (post_id,)) as cursor:
            row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Post not found")
            
        post = dict(row)
        if not post.get("caption_primary"):
            raise HTTPException(
                status_code=404, 
                detail="No caption generated yet — call /generate first"
            )
            
        # We need brand languages to populate primary/secondary languages
        async with self.db.execute("SELECT audience_primary_language, audience_secondary_language FROM brands WHERE id = ?", (post["brand_id"],)) as cursor:
            brand_row = await cursor.fetchone()
            
        lang_primary = brand_row["audience_primary_language"] if brand_row else "English"
        lang_secondary = brand_row["audience_secondary_language"] if brand_row else None
        
        # Deserialize fields
        for col in JSON_FIELDS:
            if col in post:
                post[col] = from_json(post[col])
                if col.startswith("hashtags_") and post[col] is None:
                    post[col] = []
                    
        # Parse engagement scores
        score_data = post.get("engagement_score")
        if not score_data or not isinstance(score_data, dict):
            score_data = {
                "hook_strength": 5,
                "readability": 5,
                "local_relevance": 5,
                "cta_clarity": 5,
                "brand_voice_match": 5,
                "overall": 5
            }
            
        # Parse generation timestamp
        gen_at = post.get("updated_at")
        if isinstance(gen_at, str):
            try:
                gen_at = datetime.fromisoformat(gen_at.replace("Z", "+00:00"))
            except Exception:
                gen_at = datetime.utcnow()
        else:
            gen_at = datetime.utcnow()
            
        return CaptionResponse(
            post_id=post_id,
            platform=post["platform"],
            caption_primary=post["caption_primary"],
            caption_secondary=post.get("caption_secondary"),
            hashtags_tier1=post.get("hashtags_tier1") or [],
            hashtags_tier2=post.get("hashtags_tier2") or [],
            hashtags_tier3=post.get("hashtags_tier3") or [],
            cta=post.get("cta") or "",
            character_count=post.get("character_count") or 0,
            engagement_score=EngagementScore(**score_data),
            improvement_tip=post.get("improvement_tip") or "",
            language_primary=lang_primary,
            language_secondary=lang_secondary,
            generated_at=gen_at
        )


async def _run_analyse_edit_patterns_bg(brand_id: str) -> None:
    """Standalone coroutine for background_tasks.add_task().

    Opens its own database connection so it is completely decoupled from
    the request-scoped DB connection (which is closed before this runs).

    Args:
        brand_id: The brand UUID to analyze edit patterns for.
    """
    logger.info("[BG] Starting edit pattern analysis for brand %s", brand_id)
    try:
        service = CaptionService.__new__(CaptionService)
        service.gemini = AIService()
        service.db = None  # Not used — analyse_edit_patterns opens its own
        await service.analyse_edit_patterns(brand_id, db=None)
        logger.info("[BG] Edit pattern analysis complete for brand %s", brand_id)
    except Exception as exc:
        logger.error("[BG] Edit pattern analysis failed for brand %s: %s", brand_id, exc)
