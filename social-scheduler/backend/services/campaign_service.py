import logging
import uuid
import json
import asyncio
from datetime import datetime, date, time, timedelta
from typing import Any, List, Optional
import aiosqlite
from fastapi import HTTPException, status

from models.campaign import (
    CampaignGenerateRequest, AccountManagerCreate, AccountManagerResponse,
    ClientMetaCreate, ClientMetaUpdate, ClientMetaResponse,
    ClientWithCampaigns, CampaignCreate, CampaignUpdate,
    CampaignResponse, CampaignSummary
)
from models.calendar import CalendarResponse
from services.brand_service import BrandService
from services.calendar_service import CalendarService
from services.ai_service import AIService
from prompts.campaign_prompts import get_campaign_launch_prompt

logger = logging.getLogger(__name__)

class CampaignService:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self.db = db
        self.gemini = AIService()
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

    async def create_account_manager(self, data: AccountManagerCreate) -> AccountManagerResponse:
        am_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        query = """
            INSERT INTO account_managers (id, name, email, role, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        await self.db.execute(query, (am_id, data.name, data.email, data.role, 1, now.isoformat()))
        await self.db.commit()
        
        return AccountManagerResponse(
            id=am_id,
            name=data.name,
            email=data.email,
            role=data.role,
            is_active=True,
            created_at=now
        )

    async def get_account_managers(self) -> List[AccountManagerResponse]:
        query = "SELECT * FROM account_managers WHERE is_active = 1 ORDER BY created_at"
        async with self.db.execute(query) as cursor:
            rows = await cursor.fetchall()
            
        res = []
        for r in rows:
            d = dict(r)
            d['is_active'] = bool(d['is_active'])
            d['created_at'] = datetime.fromisoformat(d['created_at'].replace('Z', '+00:00')) if isinstance(d['created_at'], str) else d['created_at']
            res.append(AccountManagerResponse(**d))
        return res

    async def get_client_meta(self, brand_id: str) -> ClientMetaResponse:
        query = """
            SELECT cm.*, am.name as account_manager_name 
            FROM client_meta cm
            LEFT JOIN account_managers am ON cm.account_manager_id = am.id
            WHERE cm.brand_id = ?
        """
        async with self.db.execute(query, (brand_id,)) as cursor:
            row = await cursor.fetchone()
            
        if not row:
            raise HTTPException(
                status_code=404, 
                detail="Client metadata not initialised for this brand. POST to /clients/{brand_id}/meta first."
            )
            
        d = dict(row)
        
        if d.get("contract_start_date") and isinstance(d["contract_start_date"], str):
            d["contract_start_date"] = date.fromisoformat(d["contract_start_date"])
        if d.get("contract_end_date") and isinstance(d["contract_end_date"], str):
            d["contract_end_date"] = date.fromisoformat(d["contract_end_date"])
        if d.get("created_at") and isinstance(d["created_at"], str):
            d["created_at"] = datetime.fromisoformat(d["created_at"].replace('Z', '+00:00'))
        if d.get("updated_at") and isinstance(d["updated_at"], str):
            d["updated_at"] = datetime.fromisoformat(d["updated_at"].replace('Z', '+00:00'))
            
        d["client_approval_required"] = bool(d["client_approval_required"])
        
        active_c_count = 0
        total_c_count = 0
        c_query = "SELECT status, start_date, end_date FROM campaigns WHERE brand_id = ?"
        async with self.db.execute(c_query, (brand_id,)) as c_cursor:
            c_rows = await c_cursor.fetchall()
            total_c_count = len(c_rows)
            today = date.today().isoformat()
            for cr in c_rows:
                if cr["status"] == "active" and cr["start_date"] <= today and (cr["end_date"] is None or cr["end_date"] >= today):
                    active_c_count += 1
                    
        d["active_campaigns_count"] = active_c_count
        d["total_campaigns_count"] = total_c_count
        
        return ClientMetaResponse(**d)

    async def get_or_create_client_meta(self, brand_id: str, data: ClientMetaCreate) -> ClientMetaResponse:
        async with self.db.execute("SELECT id FROM brands WHERE id = ?", (brand_id,)) as cursor:
            if not await cursor.fetchone():
                raise HTTPException(status_code=404, detail="Brand not found")

        async with self.db.execute("SELECT brand_id FROM client_meta WHERE brand_id = ?", (brand_id,)) as cursor:
            exists = await cursor.fetchone()

        now = datetime.utcnow().isoformat()
        
        if exists:
            update_data = data.model_dump(exclude_unset=True)
            if update_data:
                update_data["updated_at"] = now
                set_clause = ", ".join([f"{k} = :{k}" for k in update_data.keys()])
                query = f"UPDATE client_meta SET {set_clause} WHERE brand_id = :brand_id"
                update_data["brand_id"] = brand_id
                for k, v in update_data.items():
                    if isinstance(v, date): update_data[k] = v.isoformat()
                    elif isinstance(v, bool): update_data[k] = int(v)
                await self.db.execute(query, update_data)
                await self.db.commit()
        else:
            insert_data = data.model_dump()
            insert_data["brand_id"] = brand_id
            insert_data["created_at"] = now
            insert_data["updated_at"] = now
            insert_data["client_status"] = "active"
            for k, v in insert_data.items():
                if isinstance(v, date): insert_data[k] = v.isoformat()
                elif isinstance(v, bool): insert_data[k] = int(v)
                
            cols = ", ".join(insert_data.keys())
            vals = ", ".join([f":{k}" for k in insert_data.keys()])
            query = f"INSERT INTO client_meta ({cols}) VALUES ({vals})"
            await self.db.execute(query, insert_data)
            await self.db.commit()

        return await self.get_client_meta(brand_id)

    async def update_client_meta(self, brand_id: str, data: ClientMetaUpdate) -> ClientMetaResponse:
        async with self.db.execute("SELECT brand_id FROM client_meta WHERE brand_id = ?", (brand_id,)) as cursor:
            if not await cursor.fetchone():
                raise HTTPException(status_code=404, detail="Client metadata not found")

        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            update_data["updated_at"] = datetime.utcnow().isoformat()
            set_clause = ", ".join([f"{k} = :{k}" for k in update_data.keys()])
            query = f"UPDATE client_meta SET {set_clause} WHERE brand_id = :brand_id"
            update_data["brand_id"] = brand_id
            for k, v in update_data.items():
                if isinstance(v, date): update_data[k] = v.isoformat()
                elif isinstance(v, bool): update_data[k] = int(v)
            await self.db.execute(query, update_data)
            await self.db.commit()

        return await self.get_client_meta(brand_id)

    async def list_clients(self, status: Optional[str] = None, account_manager_id: Optional[str] = None) -> List[ClientWithCampaigns]:
        bs = BrandService(self.db)
        
        query = """
            SELECT b.*, cm.client_status, cm.account_manager_id, cm.retainer_type, cm.client_approval_required, am.name as account_manager_name
            FROM brands b
            LEFT JOIN client_meta cm ON b.id = cm.brand_id
            LEFT JOIN account_managers am ON cm.account_manager_id = am.id
        """
        params = []
        conds = []
        if status:
            if status == "prospect":
                conds.append("(cm.client_status IS NULL OR cm.client_status = ?)")
            else:
                conds.append("cm.client_status = ?")
            params.append(status)
        if account_manager_id:
            conds.append("cm.account_manager_id = ?")
            params.append(account_manager_id)
            
        if conds:
            query += " WHERE " + " AND ".join(conds)
            
        query += """
            ORDER BY 
            CASE COALESCE(cm.client_status, 'prospect')
                WHEN 'active' THEN 1
                WHEN 'prospect' THEN 2
                WHEN 'paused' THEN 3
                WHEN 'churned' THEN 4
                ELSE 5
            END,
            b.name
        """
        
        async with self.db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            
        res = []
        for r in rows:
            d = dict(r)
            brand_id = d["id"]
            brand_dict = dict(r)
            for k in ["content_pillars", "voice_adjectives", "content_post_types", "posting_frequency", "audience_languages"]:
                if k in brand_dict and isinstance(brand_dict[k], str):
                    try: brand_dict[k] = json.loads(brand_dict[k])
                    except: pass
            
            comp_pct = bs.calculate_setup_completion(brand_dict)
            campaigns = await self.list_campaigns_for_client(brand_id)
            
            c_summaries = []
            active_c_count = 0
            for c in campaigns:
                c_summaries.append(CampaignSummary(
                    id=c.id, name=c.name, campaign_type=c.campaign_type,
                    status=c.status, start_date=c.start_date, end_date=c.end_date,
                    is_active_now=c.is_active_now
                ))
                if c.is_active_now: active_c_count += 1
                    
            res.append(ClientWithCampaigns(
                brand_id=brand_id, brand_name=d["name"], industry=d["industry"], city=d["city"],
                setup_completion_percent=comp_pct, client_status=d.get("client_status") or "prospect",
                account_manager_id=d.get("account_manager_id"), account_manager_name=d.get("account_manager_name"),
                retainer_type=d.get("retainer_type") or "always_on", client_approval_required=bool(d.get("client_approval_required", 1)),
                campaigns=c_summaries, active_campaigns_count=active_c_count
            ))
        return res

    async def create_campaign(self, data: CampaignCreate) -> CampaignResponse:
        async with self.db.execute("SELECT id FROM brands WHERE id = ?", (data.brand_id,)) as cursor:
            if not await cursor.fetchone(): raise HTTPException(status_code=404, detail="Brand not found")
                
        valid_types = ['always_on', 'festival', 'product_launch', 'event_promotion', 'brand_awareness', 'custom']
        if data.campaign_type not in valid_types:
            raise HTTPException(status_code=400, detail=f"Invalid campaign_type. Must be one of {valid_types}")
            
        if data.end_date and data.end_date <= data.start_date:
            raise HTTPException(status_code=400, detail="end_date must be after start_date")
            
        if data.campaign_type == 'always_on':
            async with self.db.execute(
                "SELECT id FROM campaigns WHERE brand_id = ? AND campaign_type = 'always_on' AND status = 'active'", 
                (data.brand_id,)
            ) as cursor:
                if await cursor.fetchone():
                    raise HTTPException(status_code=400, detail="An active always-on campaign already exists for this client. Update it or set it to paused/completed first.")
                    
        campaign_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        insert_data = data.model_dump()
        insert_data["id"] = campaign_id
        insert_data["status"] = "active"
        insert_data["created_at"] = now
        insert_data["updated_at"] = now
        
        for k, v in insert_data.items():
            if isinstance(v, date): insert_data[k] = v.isoformat()
            elif isinstance(v, (list, dict)): insert_data[k] = json.dumps(v)
            elif isinstance(v, bool): insert_data[k] = int(v)
            
        cols = ", ".join(insert_data.keys())
        vals = ", ".join([f":{k}" for k in insert_data.keys()])
        query = f"INSERT INTO campaigns ({cols}) VALUES ({vals})"
        
        await self.db.execute(query, insert_data)
        await self.db.commit()
        return await self.get_campaign(campaign_id)

    async def get_campaign(self, campaign_id: str) -> CampaignResponse:
        query = """
            SELECT c.*, b.name as brand_name, am.name as created_by_name,
                   (SELECT COUNT(*) FROM calendars WHERE campaign_id = c.id) as calendars_count
            FROM campaigns c
            JOIN brands b ON c.brand_id = b.id
            LEFT JOIN account_managers am ON c.created_by = am.id
            WHERE c.id = ?
        """
        async with self.db.execute(query, (campaign_id,)) as cursor:
            row = await cursor.fetchone()
            
        if not row: raise HTTPException(status_code=404, detail="Campaign not found")
            
        d = dict(row)
        if d.get("goals"): d["goals"] = json.loads(d["goals"])
        else: d["goals"] = []
        if d.get("intensity_override"): d["intensity_override"] = json.loads(d["intensity_override"])
        
        if d.get("start_date"): d["start_date"] = date.fromisoformat(d["start_date"])
        if d.get("end_date"): d["end_date"] = date.fromisoformat(d["end_date"])
        if d.get("created_at"): d["created_at"] = datetime.fromisoformat(d["created_at"].replace('Z', '+00:00'))
        if d.get("updated_at"): d["updated_at"] = datetime.fromisoformat(d["updated_at"].replace('Z', '+00:00'))
        if d.get("client_approval_required") is not None: d["client_approval_required"] = bool(d["client_approval_required"])
            
        return CampaignResponse(**d)

    async def update_campaign(self, campaign_id: str, data: CampaignUpdate) -> CampaignResponse:
        existing = await self.get_campaign(campaign_id)
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            update_data["updated_at"] = datetime.utcnow().isoformat()
            set_clause = ", ".join([f"{k} = :{k}" for k in update_data.keys()])
            query = f"UPDATE campaigns SET {set_clause} WHERE id = :id"
            update_data["id"] = campaign_id
            for k, v in update_data.items():
                if isinstance(v, date): update_data[k] = v.isoformat()
                elif isinstance(v, (list, dict)): update_data[k] = json.dumps(v)
                elif isinstance(v, bool): update_data[k] = int(v)
            await self.db.execute(query, update_data)
            await self.db.commit()
        return await self.get_campaign(campaign_id)

    async def list_campaigns_for_client(self, brand_id: str) -> List[CampaignResponse]:
        query = "SELECT id FROM campaigns WHERE brand_id = ?"
        async with self.db.execute(query, (brand_id,)) as cursor:
            rows = await cursor.fetchall()
        campaigns = []
        for r in rows:
            c = await self.get_campaign(r["id"])
            campaigns.append(c)
        campaigns.sort(key=lambda x: (x.is_active_now, x.start_date.toordinal()), reverse=True)
        return campaigns

    async def list_active_campaigns(self) -> List[CampaignResponse]:
        query = "SELECT id FROM campaigns"
        async with self.db.execute(query) as cursor:
            rows = await cursor.fetchall()
        campaigns = []
        for r in rows:
            c = await self.get_campaign(r["id"])
            if c.is_active_now: campaigns.append(c)
        campaigns.sort(key=lambda x: x.start_date.toordinal(), reverse=True)
        return campaigns

    async def delete_campaign(self, campaign_id: str) -> bool:
        # Cascade-delete all posts linked to this campaign first
        await self.db.execute("DELETE FROM posts WHERE campaign_id = ?", (campaign_id,))
        # Then delete the campaign itself
        await self.db.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
        await self.db.commit()
        return True
