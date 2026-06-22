"""Calendar service module.

Coordinates database operations and Gemini prompt invocations for monthly content calendar
generation, rescheduling posts, deleting calendars, and regenerating single post concepts.
"""
import asyncio
import logging
import uuid
from datetime import datetime, date, time
from typing import Any, Dict, List, Optional
import aiosqlite
from fastapi import HTTPException, status

from database import get_db_path, from_json, to_json, JSON_FIELDS
from models.calendar import (
    CalendarGenerateRequest,
    RegenerateCalendarRequest,
    CalendarResponse,
    PostResponse,
    CalendarSummary,
    PostRescheduleRequest
)
from services.brand_service import BrandService
from services.festival_service import FestivalService
from services.ai_service import AIService
from prompts.calendar_prompts import get_calendar_generation_prompt

logger = logging.getLogger(__name__)

class CalendarService:
    """Service class encapsulating business logic for content calendar operations."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        """Initialize with active database connection and Gemini service.
        
        Args:
            db: The async aiosqlite Connection object.
        """
        self.db = db
        self.gemini = AIService()

    async def generate_calendar(self, request: CalendarGenerateRequest) -> CalendarResponse:
        """Generate a new monthly content calendar using Gemini.
        
        Orchestrates brand profile loading, frequency calculation, regional campaigns matching,
        auto-retry validations, and database storage under a 40-second timeout constraints.
        
        Args:
            request: The validated CalendarGenerateRequest object.
            
        Returns:
            The complete CalendarResponse object.
            
        Raises:
            HTTPException: 404 if brand not found, 504 on timeout, 400 on generation failure.
        """
        logger.info(
            "Generating calendar for campaign=%s, brand=%s, month=%d, year=%d", 
            request.campaign_id,
            request.brand_id, 
            request.month, 
            request.year
        )
        
        # 0. Resolve campaign
        import json
        if not request.campaign_id:
            if not request.brand_id:
                raise HTTPException(status_code=400, detail="brand_id is required if campaign_id is not provided.")
            query = "SELECT * FROM campaigns WHERE brand_id = ? AND campaign_type = 'always_on' AND status = 'active' ORDER BY start_date DESC LIMIT 1"
            async with self.db.execute(query, (request.brand_id,)) as cursor:
                camp_row = await cursor.fetchone()
            if not camp_row:
                raise HTTPException(status_code=400, detail="campaign_id is required, and no active 'always_on' campaign was found for this brand.")
            campaign = dict(camp_row)
        else:
            query = "SELECT * FROM campaigns WHERE id = ?"
            async with self.db.execute(query, (request.campaign_id,)) as cursor:
                camp_row = await cursor.fetchone()
            if not camp_row:
                raise HTTPException(status_code=404, detail="Campaign not found")
            campaign = dict(camp_row)
            if not request.brand_id:
                request.brand_id = campaign['brand_id']
            elif request.brand_id != campaign['brand_id']:
                raise HTTPException(status_code=400, detail="request.brand_id does not match campaign.brand_id")
                
        # Parse JSON fields in campaign
        campaign['goals'] = json.loads(campaign['goals']) if campaign.get('goals') else []
        campaign['intensity_override'] = json.loads(campaign['intensity_override']) if campaign.get('intensity_override') else {}
        
        # 1. Fetch brand profile
        brand_service = BrandService(self.db)
        try:
            brand_res = await brand_service.get_brand(request.brand_id)
        except HTTPException as e:
            if e.status_code == 404:
                raise HTTPException(status_code=404, detail="Brand not found")
            raise e
            
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary", "")

        # 2. Check if calendar already exists
        existing_calendar = await self.get_calendar_for_month(request.brand_id, request.year, request.month)
        if existing_calendar and not request.target_dates:
            logger.info("Calendar already exists for this brand/month/year. Returning 409 Conflict.")
            raise HTTPException(status_code=409, detail={"message": "Calendar already exists", "calendar_id": existing_calendar.id})

        # 3. Calculate platform targets
        freq = brand.get("posting_frequency") or {}
        total_posts = 0
        platform_counts = {}
        
        # Calculate overlap duration
        import calendar as pycalendar
        month_start = date(request.year, request.month, 1)
        _, days_in_month = pycalendar.monthrange(request.year, request.month)
        month_end = date(request.year, request.month, days_in_month)
        
        c_start = date.fromisoformat(campaign["start_date"])
        c_end = date.fromisoformat(campaign["end_date"]) if campaign.get("end_date") else None
        
        overlap_start = max(month_start, c_start)
        overlap_end = min(month_end, c_end) if c_end else month_end
        
        if overlap_start > overlap_end:
            raise HTTPException(
                status_code=400, 
                detail=f"Campaign '{campaign['name']}' is not active during {request.month}/{request.year} (runs {campaign['start_date']} to {campaign['end_date']})."
            )
        
        overlap_days = (overlap_end - overlap_start).days + 1
        weeks_in_period = overlap_days / 7.0
        
        if campaign.get('intensity_override'):
            # use those values directly as posts-per-period
            for platform, count in campaign['intensity_override'].items():
                if count > 0 and platform in request.platforms:
                    platform_counts[platform] = count
                    total_posts += count
        elif request.target_dates:
            # When target_dates are provided, we ignore duration_days
            # and just generate posts for these exact dates.
            total_posts = len(request.target_dates)
            # Distribute exactly 1 post per target date across the requested platforms
            for i in range(total_posts):
                platform = request.platforms[i % len(request.platforms)]
                platform_counts[platform] = platform_counts.get(platform, 0) + 1
        else:
            for platform in request.platforms:
                w_freq = 0
                if request.override_frequency and platform in request.override_frequency:
                    w_freq = request.override_frequency[platform]
                elif isinstance(freq, dict):
                    w_freq = freq.get(platform, 0)
                    
                if w_freq > 0:
                    count = int(w_freq * weeks_in_period)
                    if count < 1:
                        count = 1
                    platform_counts[platform] = count
                    total_posts += count
                    
            # Enforce total posts limits (4 - 60)
            if total_posts < 4:
                if platform_counts:
                    first_p = list(platform_counts.keys())[0]
                    platform_counts[first_p] += (4 - total_posts)
                else:
                    platform_counts["Instagram"] = 4
                total_posts = 4
            elif total_posts > 60:
                factor = 60.0 / total_posts
                total_posts = 0
                for p in list(platform_counts.keys()):
                    platform_counts[p] = max(1, int(platform_counts[p] * factor))
                    total_posts += platform_counts[p]
                # Adjust remaining diff
                diff = 60 - total_posts
                if diff != 0 and platform_counts:
                    first_p = list(platform_counts.keys())[0]
                    platform_counts[first_p] += diff
                    total_posts = 60
                
        logger.info("Total posts target: %d. Platform allocation: %s", total_posts, platform_counts)

        # 4. Fetch festivals for the month
        festival_service = FestivalService(self.db)
        scored_festivals = await festival_service.get_festivals_for_month(
            year=request.year,
            month=request.month,
            industry="ALL", # Force ALL to bypass industry filter as requested by user
            state=brand.get("city", "") # Use city/state location context
        )
        
        festivals_list = scored_festivals or []
        
        # If target dates are selected, only send festivals near those dates
        if request.target_dates and festivals_list:
            filtered_festivals = []
            target_date_objs = []
            for d_str in request.target_dates:
                try:
                    target_date_objs.append(datetime.strptime(d_str, "%Y-%m-%d").date())
                except ValueError:
                    pass
            
            for f in festivals_list:
                if f.get("date_type") == "fixed" and f.get("fixed_month") and f.get("fixed_day"):
                    try:
                        f_date = date(request.year, f.get("fixed_month"), f.get("fixed_day"))
                        # Keep if within 3 days of any target date
                        if any(abs((f_date - td).days) <= 3 for td in target_date_objs):
                            filtered_festivals.append(f)
                    except Exception:
                        pass
                else:
                    # Keep lunar festivals just in case
                    filtered_festivals.append(f)
            festivals_list = filtered_festivals
            
        if festivals_list and campaign['campaign_type'] == 'festival':
            # Find the closest festival to overlap_start
            import math
            closest_fest = None
            min_diff = float('inf')
            for f in festivals_list:
                # We might not have exact parsed dates for lunar easily, but if it has a fixed date:
                if f.get('date_type') == 'fixed':
                    try:
                        f_date = date(request.year, f.get('fixed_month'), f.get('fixed_day'))
                        diff = abs((f_date - overlap_start).days)
                        if diff < min_diff:
                            min_diff = diff
                            closest_fest = f
                    except Exception: pass
            if closest_fest:
                closest_fest['is_primary_campaign_festival'] = True
            
        # 5. Extract performance data from brand
        perf_data = None
        if brand.get("performance_best_pillar") or brand.get("performance_best_day"):
            perf_data = {
                "best_pillar": brand.get("performance_best_pillar"),
                "best_day": brand.get("performance_best_day"),
                "best_type": brand.get("performance_best_post_type"),
                "avg_rate": str(brand.get("performance_avg_engagement", 0)),
                "confidence_note": brand.get("performance_edits_pattern") or "Use benchmarks."
            }

        # 5.5 Fetch monthly context (if set by the company)
        monthly_context = None
        async with self.db.execute(
            "SELECT * FROM brand_monthly_contexts WHERE brand_id = ? AND year = ? AND month = ?",
            (request.brand_id, request.year, request.month)
        ) as cursor:
            ctx_row = await cursor.fetchone()
        if ctx_row:
            ctx = dict(ctx_row)
            if ctx.get("highlights") or ctx.get("campaign_name"):
                monthly_context = {
                    "highlights": ctx.get("highlights") or "",
                    "campaign_name": ctx.get("campaign_name") or "",
                    "campaign_description": ctx.get("campaign_description") or "",
                    "max_posts_about_this": ctx.get("max_posts_about_this", 2),
                }
                logger.info(
                    "Monthly context found for brand=%s %d-%02d — injecting into prompt.",
                    request.brand_id, request.year, request.month
                )

        # 5.6 Fetch company key dates for the target month
        company_key_dates = []
        async with self.db.execute(
            "SELECT * FROM brand_key_dates WHERE brand_id = ? AND month = ?",
            (request.brand_id, request.month)
        ) as cursor:
            async for row in cursor:
                k = dict(row)
                # Ensure year matches if one_time
                if k.get("date_type") == "one_time" and k.get("year") != request.year:
                    continue
                
                # Calculate ordinal if annual
                if k.get("date_type") == "annual" and k.get("founding_year"):
                    ordinal = request.year - k.get("founding_year")
                    if ordinal > 0:
                        k["calculated_ordinal"] = ordinal
                
                company_key_dates.append(k)


        # 5.7 Fetch Instagram Insights if available
        instagram_insights = None
        async with self.db.execute("SELECT * FROM client_insights WHERE brand_id = ?", (request.brand_id,)) as cursor:
            insights_row = await cursor.fetchone()
            if insights_row:
                instagram_insights = dict(insights_row)
                logger.info("Injected Instagram Insights into Calendar Prompt for brand=%s", request.brand_id)

        # 6. Create or update calendar record with status='generating'
        if existing_calendar:
            calendar_id = existing_calendar.id
            new_total = (existing_calendar.total_posts or 0) + total_posts
            await self.db.execute(
                "UPDATE calendars SET status = 'generating', total_posts = ? WHERE id = ?",
                (new_total, calendar_id)
            )
        else:
            calendar_id = str(uuid.uuid4())
            await self.db.execute(
                "INSERT INTO calendars (id, brand_id, month, year, status, total_posts, generated_at, campaign_id) VALUES (?, ?, ?, ?, 'generating', ?, ?, ?)",
                (calendar_id, request.brand_id, request.month, request.year, total_posts, None, campaign['id'])
            )
        await self.db.commit()

        # 7-8. Build prompt and invoke AI with a 40s timeout
        now = datetime.now()
        start_date = f"{request.year}-{request.month:02d}-01"
        if request.year == now.year and request.month == now.month:
            start_date = now.strftime("%Y-%m-%d")

        formatted_target_dates = None
        if request.target_dates:
            formatted_target_dates = []
            for d in request.target_dates:
                try:
                    dt = datetime.strptime(d, "%Y-%m-%d")
                    day_of_week = dt.strftime("%A")
                    formatted_target_dates.append(f"{d} ({day_of_week})")
                except ValueError:
                    formatted_target_dates.append(d)

        prompt = get_calendar_generation_prompt(
            brand=brand,
            brand_summary=brand_summary,
            month=request.month,
            year=request.year,
            total_posts=total_posts,
            platform_counts=platform_counts,
            festivals=festivals_list,
            performance_data=perf_data,
            monthly_context=monthly_context,
            company_key_dates=company_key_dates,
            start_date=start_date,
            duration_days=request.duration_days,
            target_dates=formatted_target_dates,
            campaign=campaign,
            user_instructions=request.user_instructions,
            instagram_insights=instagram_insights
        )

        def validate_posts(posts_list: Any) -> List[str]:
            """Validate the Gemini generated JSON posts array."""
            errors = []
            if not isinstance(posts_list, list):
                return ["Response from Gemini is not a JSON list of posts"]
                
            for idx, post in enumerate(posts_list):
                required = ["date", "platform", "post_type", "content_pillar", "content_idea", "hook_suggestion"]
                for field in required:
                    if not post.get(field):
                        errors.append(f"Post at index {idx} is missing required field '{field}'")
                        
                # Validate date boundary
                p_date = post.get("date")
                if p_date:
                    try:
                        dt = datetime.strptime(p_date, "%Y-%m-%d").date()
                        if request.target_dates:
                            if p_date not in request.target_dates:
                                errors.append(
                                    f"Post at index {idx} has date '{p_date}' "
                                    f"which is not in target dates {request.target_dates}"
                                )
                        else:
                            if dt.month != request.month or dt.year != request.year:
                                errors.append(
                                    f"Post at index {idx} has date '{p_date}' "
                                    f"which is outside target month {request.month}/{request.year}"
                                )
                    except ValueError:
                        errors.append(f"Post at index {idx} has invalid date format '{p_date}' (use YYYY-MM-DD)")
                        
                # Validate platform inclusion
                platform = post.get("platform")
                if platform and platform not in request.platforms:
                    errors.append(
                        f"Post at index {idx} has invalid platform '{platform}' "
                        f"(must be in {request.platforms})"
                    )
            return errors

        # Calculate temperature
        temp = 1.0 + (request.creativity_level * 0.2)
        
        raw_posts = []
        try:
            # Enforce 40-second timeout constraints
            raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(prompt, temperature=temp), timeout=40.0)
            
            # 9. Perform validation check
            validation_errors = validate_posts(raw_posts)
            if validation_errors:
                logger.warning("First generation attempt failed validation: %s", validation_errors)
                # Formulate amended prompt for retry
                feedback = "\n".join(validation_errors[:10]) # Cap to first 10 to keep context small
                retry_prompt = (
                    f"{prompt}\n\n"
                    f"CRITICAL: Your previous response failed validation with these errors:\n{feedback}\n\n"
                    f"Please regenerate the exact JSON array of {total_posts} posts, fixing these specific errors. "
                )
                if request.target_dates:
                    retry_prompt += "Ensure all generated dates match your target dates."
                else:
                    retry_prompt += f"Ensure all dates fall within {request.month}/{request.year}."
                raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(retry_prompt, temperature=temp), timeout=40.0)
                
                # Check validation again
                validation_errors = validate_posts(raw_posts)
                if validation_errors:
                    logger.error("Validation failed again on retry: %s", validation_errors)
                    # Proceed as best-effort if list returned, otherwise raise
                    if not isinstance(raw_posts, list):
                        raise ValueError(f"Failed to generate valid posts array: {validation_errors}")
        except asyncio.TimeoutError:
            # Clean up the pending calendar record
            await self.db.execute("DELETE FROM calendars WHERE id = ?", (calendar_id,))
            await self.db.commit()
            logger.error("Gemini calendar generation timed out.")
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Calendar generation timed out. Please try again."
            )
        except Exception as e:
            await self.db.execute("DELETE FROM calendars WHERE id = ?", (calendar_id,))
            await self.db.commit()
            logger.error("Failed to generate calendar: %s", str(e))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Calendar generation failed: {str(e)}"
            )

        # 10. Insert all generated posts into database
        logger.info("Inserting %d posts into database...", len(raw_posts))
        for post in raw_posts:
            post_id = str(uuid.uuid4())
            
            # Parse dates and times
            s_date = None
            try:
                s_date = datetime.strptime(post.get("date"), "%Y-%m-%d").date()
            except Exception:
                # Fallback to current year/month/day
                s_date = date(request.year, request.month, 1)
                
            s_time = None
            time_str = post.get("suggested_posting_time")
            if time_str:
                try:
                    s_time = datetime.strptime(time_str, "%H:%M").time()
                except Exception:
                    s_time = time(9, 0)
            else:
                s_time = time(9, 0)
                
            db_post = {
                "id": post_id,
                "calendar_id": calendar_id,
                "brand_id": request.brand_id,
                "scheduled_date": s_date.isoformat(),
                "scheduled_time": s_time.isoformat() if s_time else None,
                "day_of_week": post.get("day_of_week") or s_date.strftime("%A"),
                "platform": post.get("platform") or "Instagram",
                "post_type": post.get("post_type") or "static",
                "content_pillar": post.get("content_pillar"),
                "content_idea": post.get("content_idea"),
                "hook_suggestion": post.get("hook_suggestion"),
                "visual_direction": post.get("visual_direction"),
                "occasion_tie_in": post.get("occasion_tie_in"),
                "priority": post.get("priority") or "medium",
                "estimated_engagement": post.get("estimated_engagement") or "medium",
                "hashtags_tier1": to_json([]),
                "hashtags_tier2": to_json([]),
                "hashtags_tier3": to_json([]),
                "cta": None,
                "character_count": len(post.get("hook_suggestion") or "") + len(post.get("content_idea") or ""),
                "engagement_score": to_json(None),
                "improvement_tip": None,
                "status": "draft",
                "edit_count": 0,
                "original_caption": None,
                "user_notes": None,
                "published_at": None,
                "actual_likes": 0,
                "actual_comments": 0,
                "actual_shares": 0,
                "actual_reach": 0,
                "actual_engagement_rate": 0.0,
                "campaign_id": campaign['id']
            }
            
            columns = ", ".join(db_post.keys())
            placeholders = ", ".join([f":{k}" for k in db_post.keys()])
            query = f"INSERT INTO posts ({columns}) VALUES ({placeholders})"
            await self.db.execute(query, db_post)

        # 11. Update calendar record status
        now_dt = datetime.utcnow()
        await self.db.execute(
            "UPDATE calendars SET status = 'ready', total_posts = ?, generated_at = ? WHERE id = ?",
            (len(raw_posts), now_dt.isoformat(), calendar_id)
        )
        await self.db.commit()
        
        # 12. Return the populated calendar response
        return await self.get_calendar(calendar_id)

    async def regenerate_calendar(self, calendar_id: str, request: RegenerateCalendarRequest) -> CalendarResponse:
        """Regenerate a calendar selectively, keeping specified drafts and locked posts."""
        from services.festival_service import FestivalService
        from prompts.calendar_prompts import get_calendar_generation_prompt
        import json

        # 1. Fetch existing calendar and posts
        calendar = await self.get_calendar(calendar_id)
        if not calendar:
            raise HTTPException(status_code=404, detail="Calendar not found")
        
        # We need the full post dicts
        posts = []
        async with self.db.execute("SELECT * FROM posts WHERE calendar_id = ?", (calendar_id,)) as cursor:
            async for row in cursor:
                posts.append(dict(row))

        # 2. Filter posts
        kept_posts = []
        discarded_post_ids = []
        platform_kept_counts = {p: 0 for p in request.platforms}
        
        for p in posts:
            is_locked = p.get("status") == "approved"
            is_kept_draft = p.get("id") in request.keep_post_ids
            if is_locked or is_kept_draft:
                kept_posts.append(p)
                plat = p.get("platform")
                if plat in platform_kept_counts:
                    platform_kept_counts[plat] += 1
            else:
                discarded_post_ids.append(p.get("id"))

        # 3. Calculate deficit per platform
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(calendar.brand_id)
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary", "")

        freq = brand.get("posting_frequency") or {}
        total_posts_target = 0
        target_platform_counts = {}
        for platform in request.platforms:
            w_freq = freq.get(platform, 0) if isinstance(freq, dict) else 0
            if w_freq > 0:
                count = max(1, int(w_freq * 4.3))
                target_platform_counts[platform] = count
                total_posts_target += count

        # Enforce limits (4 - 60) for total
        if total_posts_target < 4:
            if target_platform_counts:
                first_p = list(target_platform_counts.keys())[0]
                target_platform_counts[first_p] += (4 - total_posts_target)
            else:
                target_platform_counts["Instagram"] = 4
            total_posts_target = 4
        elif total_posts_target > 60:
            factor = 60.0 / total_posts_target
            total_posts_target = 0
            for p in list(target_platform_counts.keys()):
                target_platform_counts[p] = max(1, int(target_platform_counts[p] * factor))
                total_posts_target += target_platform_counts[p]

        # Calculate difference (deficit)
        deficit_platform_counts = {}
        new_posts_needed = 0
        for p in request.platforms:
            target = target_platform_counts.get(p, 0)
            kept = platform_kept_counts.get(p, 0)
            deficit = max(0, target - kept)
            if deficit > 0:
                deficit_platform_counts[p] = deficit
                new_posts_needed += deficit

        if new_posts_needed == 0:
            # 4. Delete discarded posts
            if discarded_post_ids:
                placeholders = ",".join("?" * len(discarded_post_ids))
                await self.db.execute(f"DELETE FROM posts WHERE id IN ({placeholders})", discarded_post_ids)
            # We already have enough kept posts
            # Update calendar total
            await self.db.execute(
                "UPDATE calendars SET total_posts = ? WHERE id = ?",
                (len(kept_posts), calendar_id)
            )
            await self.db.commit()
            return await self.get_calendar(calendar_id)

        # 5. Fetch context exactly like generation
        festival_service = FestivalService(self.db)
        scored_festivals = await festival_service.get_festivals_for_month(
            year=calendar.year, month=calendar.month,
            industry="ALL", state=brand.get("city", "")
        )
        festivals_list = []
        if scored_festivals:
            fest_ids = [f["id"] for f in scored_festivals]
            festivals_list = await festival_service.get_festival_angles_for_brand(
                brand_id=calendar.brand_id, festival_ids=fest_ids
            )

        perf_data = None
        if brand.get("performance_best_pillar"):
            perf_data = {
                "best_pillar": brand.get("performance_best_pillar"),
                "best_day": brand.get("performance_best_day"),
                "best_type": brand.get("performance_best_post_type"),
                "avg_rate": str(brand.get("performance_avg_engagement", 0)),
                "confidence_note": brand.get("performance_edits_pattern") or "Use benchmarks."
            }

        monthly_context = None
        async with self.db.execute(
            "SELECT * FROM brand_monthly_contexts WHERE brand_id = ? AND year = ? AND month = ?",
            (calendar.brand_id, calendar.year, calendar.month)
        ) as cursor:
            ctx_row = await cursor.fetchone()
        if ctx_row:
            ctx = dict(ctx_row)
            if ctx.get("highlights") or ctx.get("campaign_name"):
                monthly_context = {
                    "highlights": ctx.get("highlights") or "",
                    "campaign_name": ctx.get("campaign_name") or "",
                    "campaign_description": ctx.get("campaign_description") or "",
                    "max_posts_about_this": ctx.get("max_posts_about_this", 2),
                }

        company_key_dates = []
        async with self.db.execute(
            "SELECT * FROM brand_key_dates WHERE brand_id = ? AND month = ?",
            (calendar.brand_id, calendar.month)
        ) as cursor:
            async for row in cursor:
                k = dict(row)
                if k.get("date_type") == "one_time" and k.get("year") != calendar.year: continue
                if k.get("date_type") == "annual" and k.get("founding_year"):
                    ordinal = calendar.year - k.get("founding_year")
                    if ordinal > 0: k["calculated_ordinal"] = ordinal
                company_key_dates.append(k)

        # 5.7 Fetch Instagram Insights
        instagram_insights = None
        async with self.db.execute("SELECT * FROM client_insights WHERE brand_id = ?", (calendar.brand_id,)) as cursor:
            insights_row = await cursor.fetchone()
            if insights_row:
                instagram_insights = dict(insights_row)

        now = datetime.now()
        start_date = f"{calendar.year}-{calendar.month:02d}-01"
        if calendar.year == now.year and calendar.month == now.month:
            start_date = now.strftime("%Y-%m-%d")

        campaign = None
        if getattr(calendar, 'campaign_id', None):
            query = "SELECT * FROM campaigns WHERE id = ?"
            async with self.db.execute(query, (calendar.campaign_id,)) as cursor:
                camp_row = await cursor.fetchone()
            if camp_row:
                campaign = dict(camp_row)
                campaign['goals'] = json.loads(campaign['goals']) if campaign.get('goals') else []
                campaign['intensity_override'] = json.loads(campaign['intensity_override']) if campaign.get('intensity_override') else {}

        prompt = get_calendar_generation_prompt(
            brand=brand, brand_summary=brand_summary,
            month=calendar.month, year=calendar.year,
            total_posts=new_posts_needed, platform_counts=deficit_platform_counts,
            festivals=festivals_list, performance_data=perf_data,
            monthly_context=monthly_context, company_key_dates=company_key_dates,
            retained_posts=kept_posts,
            start_date=start_date,
            duration_days=request.duration_days,
            campaign=campaign,
            instagram_insights=instagram_insights
        )

        # 6. Generate AI missing posts
        temp = 1.0 + (request.creativity_level * 0.2)
        raw_posts = []
        try:
            raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(prompt, temperature=temp), timeout=40.0)
            if not isinstance(raw_posts, list):
                raise ValueError("Failed to generate valid posts array")
        except Exception as e:
            logger.error("Failed to regenerate calendar posts: %s", str(e))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Calendar regeneration failed: {str(e)}"
            )

        # 7. Insert new posts
        def to_json(val): return json.dumps(val) if val is not None else None
        
        for post in raw_posts:
            post_id = str(uuid.uuid4())
            s_date = None
            try: s_date = datetime.strptime(post.get("date"), "%Y-%m-%d").date()
            except Exception: s_date = date(calendar.year, calendar.month, 1)
            
            s_time = None
            if post.get("suggested_posting_time"):
                try: s_time = datetime.strptime(post.get("suggested_posting_time"), "%H:%M").time()
                except Exception: s_time = time(9, 0)
            else: s_time = time(9, 0)
                
            db_post = {
                "id": post_id, "calendar_id": calendar_id, "brand_id": calendar.brand_id,
                "scheduled_date": s_date.isoformat(), "scheduled_time": s_time.isoformat() if s_time else None,
                "day_of_week": post.get("day_of_week") or s_date.strftime("%A"),
                "platform": post.get("platform") or "Instagram", "post_type": post.get("post_type") or "static",
                "content_pillar": post.get("content_pillar"), "content_idea": post.get("content_idea"),
                "hook_suggestion": post.get("hook_suggestion"), "visual_direction": post.get("visual_direction"),
                "occasion_tie_in": post.get("occasion_tie_in"), "priority": post.get("priority") or "medium",
                "estimated_engagement": post.get("estimated_engagement") or "medium",
                "hashtags_tier1": "[]", "hashtags_tier2": "[]", "hashtags_tier3": "[]",
                "cta": None, "character_count": len(post.get("hook_suggestion") or "") + len(post.get("content_idea") or ""),
                "engagement_score": None, "improvement_tip": None, "status": "draft",
                "edit_count": 0, "original_caption": None, "user_notes": None,
                "published_at": None, "actual_likes": 0, "actual_comments": 0, "actual_shares": 0,
                "actual_reach": 0, "actual_engagement_rate": 0.0,
                "campaign_id": getattr(calendar, 'campaign_id', None)
            }
            
            columns = ", ".join(db_post.keys())
            placeholders = ", ".join([f":{k}" for k in db_post.keys()])
            await self.db.execute(f"INSERT INTO posts ({columns}) VALUES ({placeholders})", db_post)

        # 8. Delete discarded posts now that generation succeeded
        if discarded_post_ids:
            placeholders = ",".join("?" * len(discarded_post_ids))
            await self.db.execute(f"DELETE FROM posts WHERE id IN ({placeholders})", discarded_post_ids)

        # 9. Update calendar total posts
        await self.db.execute(
            "UPDATE calendars SET total_posts = ?, generated_at = ? WHERE id = ?",
            (len(kept_posts) + len(raw_posts), datetime.utcnow().isoformat(), calendar_id)
        )
        await self.db.commit()

        return await self.get_calendar(calendar_id)

    async def generate_posts_for_context(self, calendar_id: str, context_id: str, creativity_level: int = 0) -> CalendarResponse:
        """Generate specific posts based on a single context brief and append to the monthly calendar."""
        logger.info("Generating context-specific posts for calendar=%s, context=%s", calendar_id, context_id)
        
        # 1. Fetch calendar
        query = "SELECT * FROM calendars WHERE id = ?"
        async with self.db.execute(query, (calendar_id,)) as cursor:
            cal_row = await cursor.fetchone()
            if not cal_row:
                raise HTTPException(status_code=404, detail="Calendar not found")
            calendar = dict(cal_row)

        # 2. Fetch context
        query = "SELECT * FROM brand_monthly_contexts WHERE id = ?"
        async with self.db.execute(query, (context_id,)) as cursor:
            ctx_row = await cursor.fetchone()
            if not ctx_row:
                raise HTTPException(status_code=404, detail="Context not found")
            context = dict(ctx_row)
            
        # 3. Fetch brand
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(calendar["brand_id"])
        brand = brand_res.model_dump()
        brand_summary = brand.get("brand_summary", "")
        
        # 4. Build prompt
        from prompts.context_prompts import get_context_generation_prompt
        total_posts = context.get("max_posts_about_this") or 2
        
        prompt = get_context_generation_prompt(
            brand=brand,
            brand_summary=brand_summary,
            month=calendar["month"],
            year=calendar["year"],
            context=context,
            total_posts=total_posts
        )
        
        # 5. Generate with AI
        temp = 1.0 + (creativity_level * 0.2)
        try:
            raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(prompt, temperature=temp), timeout=30.0)
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="AI generation timed out")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Generation failed: {str(e)}")
            
        # 6. Insert posts
        for post in raw_posts:
            post_id = str(uuid.uuid4())
            s_date = None
            try:
                s_date = datetime.strptime(post.get("date"), "%Y-%m-%d").date()
            except Exception:
                s_date = date(calendar["year"], calendar["month"], 1)
                
            s_time = time(9, 0)
                
            db_post = {
                "id": post_id,
                "calendar_id": calendar_id,
                "brand_id": calendar["brand_id"],
                "context_id": context_id,
                "scheduled_date": s_date.isoformat(),
                "scheduled_time": s_time.isoformat(),
                "day_of_week": post.get("day_of_week") or s_date.strftime("%A"),
                "platform": post.get("platform") or "Instagram",
                "post_type": post.get("post_type") or "static",
                "content_pillar": post.get("content_pillar"),
                "content_idea": post.get("content_idea"),
                "hook_suggestion": post.get("hook_suggestion"),
                "visual_direction": post.get("visual_direction"),
                "occasion_tie_in": post.get("occasion_tie_in"),
                "priority": post.get("priority") or "medium",
                "estimated_engagement": "medium",
                "hashtags_tier1": to_json([]),
                "hashtags_tier2": to_json([]),
                "hashtags_tier3": to_json([]),
                "cta": None,
                "character_count": len(post.get("hook_suggestion") or "") + len(post.get("content_idea") or ""),
                "engagement_score": to_json(None),
                "improvement_tip": None,
                "status": "draft",
                "edit_count": 0,
                "original_caption": None,
                "user_notes": None,
                "published_at": None,
                "actual_likes": 0,
                "actual_comments": 0,
                "actual_shares": 0,
                "actual_reach": 0,
                "actual_engagement_rate": 0.0,
                "campaign_id": calendar.get("campaign_id")
            }
            columns = ", ".join(db_post.keys())
            placeholders = ", ".join([f":{k}" for k in db_post.keys()])
            query = f"INSERT INTO posts ({columns}) VALUES ({placeholders})"
            await self.db.execute(query, db_post)
            
        # Update calendar total_posts
        await self.db.execute(
            "UPDATE calendars SET total_posts = total_posts + ? WHERE id = ?",
            (len(raw_posts), calendar_id)
        )
        await self.db.commit()
        
        return await self.get_calendar(calendar_id)

    async def get_calendar(self, calendar_id: str) -> CalendarResponse:
        """Fetch a calendar and all its posts.
        
        Args:
            calendar_id: The UUID of the calendar.
            
        Returns:
            The populated CalendarResponse object.
            
        Raises:
            HTTPException: 404 if calendar not found.
        """
        logger.info("Fetching calendar details for %s", calendar_id)
        query = """
            SELECT c.*, camp.name as campaign_name, camp.campaign_type 
            FROM calendars c
            LEFT JOIN campaigns camp ON c.campaign_id = camp.id
            WHERE c.id = ?
        """
        async with self.db.execute(query, (calendar_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Calendar not found")
            cal_dict = dict(row)
            
        # Parse datetime
        if cal_dict.get("generated_at") and isinstance(cal_dict["generated_at"], str):
            cal_dict["generated_at"] = datetime.fromisoformat(cal_dict["generated_at"])
            
        # Fetch posts
        posts_query = "SELECT * FROM posts WHERE calendar_id = ? ORDER BY scheduled_date ASC, scheduled_time ASC"
        async with self.db.execute(posts_query, (calendar_id,)) as cursor:
            post_rows = await cursor.fetchall()
            
        posts_list = []
        for prow in post_rows:
            p = dict(prow)
            # Deserialize JSON columns
            for col in JSON_FIELDS:
                if col in p:
                    p[col] = from_json(p[col])
                    if col.startswith("hashtags_") and p[col] is None:
                        p[col] = []
                    
            # Parse dates/times
            if isinstance(p.get("scheduled_date"), str):
                p["scheduled_date"] = date.fromisoformat(p["scheduled_date"])
            if isinstance(p.get("scheduled_time"), str):
                p["scheduled_time"] = time.fromisoformat(p["scheduled_time"])
            if isinstance(p.get("created_at"), str):
                p["created_at"] = datetime.fromisoformat(p["created_at"].replace("Z", "+00:00"))
            if isinstance(p.get("updated_at"), str):
                p["updated_at"] = datetime.fromisoformat(p["updated_at"].replace("Z", "+00:00"))
            if p.get("published_at") and isinstance(p["published_at"], str):
                p["published_at"] = datetime.fromisoformat(p["published_at"].replace("Z", "+00:00"))
                
            posts_list.append(PostResponse(**p))
            
        cal_dict["posts"] = posts_list
        return CalendarResponse(**cal_dict)

    async def get_calendar_for_month(
        self, brand_id: str, year: int, month: int
    ) -> Optional[CalendarResponse]:
        """Query and return a calendar for a brand in a specific year and month.
        
        Args:
            brand_id: The UUID of the brand.
            year: Calendar year.
            month: Calendar month (1-12).
            
        Returns:
            The CalendarResponse, or None if not found.
        """
        query = "SELECT id FROM calendars WHERE brand_id = ? AND year = ? AND month = ?"
        async with self.db.execute(query, (brand_id, year, month)) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            return await self.get_calendar(row["id"])

    async def get_post(self, post_id: str) -> PostResponse:
        """Fetch a single post details by its ID.
        
        Args:
            post_id: The UUID of the post.
            
        Returns:
            The PostResponse object.
            
        Raises:
            HTTPException: 404 if post not found.
        """
        query = "SELECT * FROM posts WHERE id = ?"
        async with self.db.execute(query, (post_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Post not found")
            p = dict(row)
            
        # Deserialize JSON columns
        for col in JSON_FIELDS:
            if col in p:
                p[col] = from_json(p[col])
                if col.startswith("hashtags_") and p[col] is None:
                    p[col] = []
                
        # Parse dates/times
        if isinstance(p.get("scheduled_date"), str):
            p["scheduled_date"] = date.fromisoformat(p["scheduled_date"])
        if isinstance(p.get("scheduled_time"), str):
            p["scheduled_time"] = time.fromisoformat(p["scheduled_time"])
        if isinstance(p.get("created_at"), str):
            p["created_at"] = datetime.fromisoformat(p["created_at"].replace("Z", "+00:00"))
        if isinstance(p.get("updated_at"), str):
            p["updated_at"] = datetime.fromisoformat(p["updated_at"].replace("Z", "+00:00"))
        if p.get("published_at") and isinstance(p["published_at"], str):
            p["published_at"] = datetime.fromisoformat(p["published_at"].replace("Z", "+00:00"))
            
        return PostResponse(**p)

    async def reschedule_post(self, post_id: str, request: PostRescheduleRequest) -> PostResponse:
        """Reschedule a post's date and time.
        
        Args:
            post_id: The UUID of the post.
            request: The rescheduling payload containing new date and optional time.
            
        Returns:
            The updated PostResponse.
        """
        # Ensure post exists
        await self.get_post(post_id)
        
        new_day = request.new_date.strftime("%A")
        now = datetime.utcnow().isoformat()
        
        update_data = {
            "scheduled_date": request.new_date.isoformat(),
            "day_of_week": new_day,
            "updated_at": now,
            "post_id": post_id
        }
        
        time_clause = ""
        if request.new_time is not None:
            time_clause = "scheduled_time = :scheduled_time,"
            update_data["scheduled_time"] = request.new_time.isoformat()
            
        query = f"UPDATE posts SET scheduled_date = :scheduled_date, {time_clause} day_of_week = :day_of_week, updated_at = :updated_at WHERE id = :post_id"
        await self.db.execute(query, update_data)
        await self.db.commit()
        
        return await self.get_post(post_id)

    async def delete_calendar(self, calendar_id: str) -> bool:
        """Delete a calendar record and all its associated posts.
        
        Args:
            calendar_id: The UUID of the calendar to delete.
            
        Returns:
            True if deletion was completed.
        """
        # Verify calendar exists
        await self.get_calendar(calendar_id)
        
        await self.db.execute("DELETE FROM posts WHERE calendar_id = ?", (calendar_id,))
        await self.db.execute("DELETE FROM calendars WHERE id = ?", (calendar_id,))
        await self.db.commit()
        logger.info("Successfully deleted calendar %s and all associated posts.", calendar_id)
        return True

    async def regenerate_single_post(self, post_id: str, instruction: Optional[str] = None) -> PostResponse:
        """Query Gemini to generate a fresh copywriting concept and hook for a single post.
        
        Args:
            post_id: The UUID of the post.
            instruction: Optional styling/copywriting request instruction.
            
        Returns:
            The updated PostResponse.
        """
        post_obj = await self.get_post(post_id)
        post = post_obj.model_dump()
        
        # Load brand details
        brand_service = BrandService(self.db)
        brand_res = await brand_service.get_brand(post["brand_id"])
        brand_summary = brand_res.brand_summary or ""
        
        from prompts.brand_prompts import SYSTEM_PERSONA
        
        # Assemble the prompt
        prompt = f"""{SYSTEM_PERSONA}
Brand: {brand_summary}
Platform: {post.get('platform')}
Post type: {post.get('post_type')}  
Content pillar: {post.get('content_pillar')}
Date: {post.get('scheduled_date')}"""

        if post.get("occasion_tie_in"):
            prompt += f"\nFestival tie-in: {post.get('occasion_tie_in')}"
        if instruction:
            prompt += f"\nSpecial instruction: {instruction}"
            
        prompt += """

Generate a fresh content idea and hook for this single post. Return ONLY this JSON:
{
  "content_idea": "2-3 sentences",
  "hook_suggestion": "exact opening line",
  "visual_direction": "one sentence"
}"""
        
        # Query Gemini JSON
        gemini_res = await self.gemini.generate_json(prompt)
        
        content_idea = gemini_res.get("content_idea", post.get("content_idea"))
        hook_suggestion = gemini_res.get("hook_suggestion", post.get("hook_suggestion"))
        visual_direction = gemini_res.get("visual_direction", post.get("visual_direction"))
        
        # Increment edit count and set status back to 'draft'
        new_edit_count = post.get("edit_count", 0) + 1
        now = datetime.utcnow().isoformat()
        
        # Store original caption on first edit
        orig_caption = post.get("original_caption")
        if not orig_caption:
            orig_caption = post.get("hook_suggestion")
            
        await self.db.execute(
            "UPDATE posts SET content_idea = ?, hook_suggestion = ?, visual_direction = ?, status = 'draft', edit_count = ?, original_caption = ?, updated_at = ? WHERE id = ?",
            (content_idea, hook_suggestion, visual_direction, new_edit_count, orig_caption, now, post_id)
        )
        await self.db.commit()
        logger.info("Successfully regenerated content for post %s.", post_id)
        
        return await self.get_post(post_id)

    async def approve_post(self, post_id: str) -> PostResponse:
        """Approve a post by setting its status to 'approved'."""
        # Ensure post exists
        await self.get_post(post_id)
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "UPDATE posts SET status = 'approved', updated_at = ? WHERE id = ?",
            (now, post_id)
        )
        await self.db.commit()
        return await self.get_post(post_id)

    async def reject_post(self, post_id: str) -> PostResponse:
        """Reject a post by resetting its status to 'draft'."""
        # Ensure post exists
        await self.get_post(post_id)
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "UPDATE posts SET status = 'draft', updated_at = ? WHERE id = ?",
            (now, post_id)
        )
        await self.db.commit()
        return await self.get_post(post_id)

    async def edit_post(self, post_id: str, update_data: dict) -> PostResponse:
        """Partially update post fields in the database."""
        # Ensure post exists
        await self.get_post(post_id)
        
        # Build dynamic query
        allowed_fields = {
            "content_idea", "hook_suggestion", "visual_direction", 
            "scheduled_date", "scheduled_time", "platform", "post_type", 
            "content_pillar", "cta", "status", "priority", "estimated_engagement",
            "caption_primary", "caption_secondary"
        }
        
        updates = []
        params = {"post_id": post_id}
        
        for k, v in update_data.items():
            if k in allowed_fields:
                # Convert date/time to ISO strings
                if isinstance(v, (date, time)):
                    v = v.isoformat()
                updates.append(f"{k} = :{k}")
                params[k] = v
                    
        if not updates:
            return await self.get_post(post_id)
            
        now = datetime.utcnow().isoformat()
        updates.append("updated_at = :updated_at")
        params["updated_at"] = now
        
        query = f"UPDATE posts SET {', '.join(updates)} WHERE id = :post_id"
        await self.db.execute(query, params)
        await self.db.commit()
        return await self.get_post(post_id)

