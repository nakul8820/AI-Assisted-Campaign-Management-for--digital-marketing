import logging
import uuid
import json
import asyncio
from datetime import datetime, date, time, timedelta
from typing import Any, List, Optional
import aiosqlite
from fastapi import HTTPException, status

from models.campaign import CampaignGenerateRequest
from models.calendar import CalendarResponse
from services.brand_service import BrandService
from services.calendar_service import CalendarService
from services.groq_service import GroqService
from prompts.campaign_prompts import get_campaign_launch_prompt

logger = logging.getLogger(__name__)

class CampaignService:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self.db = db
        self.gemini = GroqService()
        self.calendar_service = CalendarService(db)

    async def generate_campaign(self, request: CampaignGenerateRequest) -> CalendarResponse:
        logger.info(
            "Generating campaign '%s' for brand=%s, launch_date=%s, duration=%d",
            request.name, request.brand_id, request.launch_date, request.duration_days
        )
        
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

        # 2. Parse launch date and calculate target dates
        try:
            launch_dt = datetime.strptime(request.launch_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid launch_date format. Use YYYY-MM-DD.")

        # Calculate exact dates leading up to launch (inclusive of launch day)
        target_dates = []
        for i in range(request.duration_days - 1, -1, -1):
            dt = launch_dt - timedelta(days=i)
            day_of_week = dt.strftime("%A")
            target_dates.append(f"{dt.strftime('%Y-%m-%d')} ({day_of_week})")
            
        target_dates_str = "\n".join(target_dates)
        
        # Calculate calendar month/year based on launch date
        # (This assumes the campaign mostly takes place in the launch date's month)
        target_month = launch_dt.month
        target_year = launch_dt.year

        # 3. Create campaign_brief record
        campaign_id = str(uuid.uuid4())
        await self.db.execute(
            "INSERT INTO campaign_briefs (id, brand_id, name, launch_date, duration_days, objective_description) VALUES (?, ?, ?, ?, ?, ?)",
            (campaign_id, request.brand_id, request.name, request.launch_date, request.duration_days, request.objective_description)
        )

        # 4. Create or get Calendar record
        existing_calendar = await self.calendar_service.get_calendar_for_month(request.brand_id, target_year, target_month)
        if existing_calendar:
            calendar_id = existing_calendar.id
            new_total = (existing_calendar.total_posts or 0) + request.duration_days
            await self.db.execute(
                "UPDATE calendars SET status = 'generating', total_posts = ? WHERE id = ?",
                (new_total, calendar_id)
            )
        else:
            calendar_id = str(uuid.uuid4())
            await self.db.execute(
                "INSERT INTO calendars (id, brand_id, month, year, status, total_posts, generated_at) VALUES (?, ?, ?, ?, 'generating', ?, ?)",
                (calendar_id, request.brand_id, target_month, target_year, request.duration_days, None)
            )
        await self.db.commit()

        # 5. Build prompt and invoke AI
        prompt = get_campaign_launch_prompt(
            brand=brand,
            brand_summary=brand_summary,
            campaign_name=request.name,
            launch_date=request.launch_date,
            duration_days=request.duration_days,
            objective_description=request.objective_description,
            platforms=request.platforms,
            target_dates_str=target_dates_str,
            voice_formality=request.voice_formality,
            voice_humor=request.voice_humor,
            voice_boldness=request.voice_boldness
        )

        def validate_posts(posts_list: Any) -> List[str]:
            """Validate the AI generated JSON posts array."""
            errors = []
            if not isinstance(posts_list, list):
                return ["Response is not a JSON list of posts"]
                
            for idx, post in enumerate(posts_list):
                required = ["date", "platform", "post_type", "content_pillar", "content_idea", "hook_suggestion"]
                for field in required:
                    if not post.get(field):
                        errors.append(f"Post at index {idx} is missing required field '{field}'")
            return errors

        # Calculate temperature
        temp = 1.0 + (request.creativity_level * 0.2)
        
        raw_posts = []
        try:
            raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(prompt, temperature=temp), timeout=40.0)
            
            validation_errors = validate_posts(raw_posts)
            if validation_errors:
                logger.warning("First generation attempt failed validation: %s", validation_errors)
                raise ValueError("Validation errors in first attempt")
                
        except Exception as e:
            logger.warning("First generation failed, retrying once... Error: %s", str(e))
            try:
                raw_posts = await asyncio.wait_for(self.gemini.generate_json_array(prompt, temperature=temp), timeout=40.0)
                validation_errors = validate_posts(raw_posts)
                if validation_errors:
                    raise ValueError(f"Second attempt failed validation: {validation_errors}")
            except Exception as e2:
                logger.error("Failed to generate campaign: %s", str(e2))
                # Revert calendar status
                await self.db.execute("UPDATE calendars SET status = 'failed' WHERE id = ?", (calendar_id,))
                await self.db.commit()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Campaign generation failed: {str(e2)}"
                )

        # 6. Insert all generated posts into database
        logger.info("Inserting %d campaign posts into database...", len(raw_posts))
        for post in raw_posts:
            post_id = str(uuid.uuid4())
            
            s_date = None
            try:
                s_date = datetime.strptime(post.get("date"), "%Y-%m-%d").date()
            except Exception:
                s_date = launch_dt.date()
                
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
                "campaign_id": campaign_id
            }
            
            await self.db.execute("""
                INSERT INTO posts (
                    id, calendar_id, brand_id, scheduled_date, scheduled_time, day_of_week,
                    platform, post_type, content_pillar, content_idea, hook_suggestion,
                    visual_direction, occasion_tie_in, priority, estimated_engagement, campaign_id
                ) VALUES (
                    :id, :calendar_id, :brand_id, :scheduled_date, :scheduled_time, :day_of_week,
                    :platform, :post_type, :content_pillar, :content_idea, :hook_suggestion,
                    :visual_direction, :occasion_tie_in, :priority, :estimated_engagement, :campaign_id
                )
            """, db_post)
            
        # Update calendar to generated
        now_ts = datetime.now().isoformat()
        await self.db.execute(
            "UPDATE calendars SET status = 'generated', generated_at = ? WHERE id = ?",
            (now_ts, calendar_id)
        )
        await self.db.commit()
        
        logger.info("Successfully generated campaign. Fetching resulting calendar %s", calendar_id)
        return await self.calendar_service.get_calendar(calendar_id)

    async def get_campaigns_for_brand(self, brand_id: str) -> List[dict]:
        """Fetch all active campaigns for a specific brand."""
        async with self.db.execute(
            "SELECT id, brand_id, name, launch_date, duration_days, objective_description, created_at FROM campaign_briefs WHERE brand_id = ? ORDER BY launch_date DESC",
            (brand_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            
        campaigns = []
        for row in rows:
            campaigns.append({
                "id": row[0],
                "brand_id": row[1],
                "name": row[2],
                "launch_date": row[3],
                "duration_days": row[4],
                "objective_description": row[5],
                "created_at": row[6]
            })
        return campaigns
