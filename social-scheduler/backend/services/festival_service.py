"""Festival service module.

Coordinates database operations for festivals, including scoring relevance for monthly
calendars, and querying Gemini to generate custom campaign angles for brands.
"""
import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
import aiosqlite
from fastapi import HTTPException

from database import get_db_path, from_json
from models.festival import FestivalResponse, FestivalWithAngle
from services.ai_service import AIService

logger = logging.getLogger(__name__)

class FestivalService:
    """Service class for coordinating campaign festival settings and AI angles."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        """Initialize with active database connection and Gemini service.
        
        Args:
            db: The async aiosqlite Connection object.
        """
        self.db = db
        self.gemini = AIService()

    async def get_festivals_for_month(
        self, year: int, month: int, industry: str, state: str
    ) -> List[dict]:
        """Fetch active festivals for a given month and rank them by relevance to the industry.
        
        Args:
            year: Current calendar year.
            month: Calendar month (1-12).
            industry: Brand's industry category.
            state: Brand's state location in India.
            
        Returns:
            A list of festival dictionaries sorted by relevance score descending (max 8).
        """
        logger.info("Fetching festivals for month=%d, industry=%s, state=%s", month, industry, state)
        
        # Query active festivals that are fixed for this month or are lunar
        query = """
            SELECT * FROM festivals 
            WHERE is_active = 1 
            AND ((date_type = 'fixed' AND fixed_month = ?) OR date_type = 'lunar')
        """
        async with self.db.execute(query, (month,)) as cursor:
            rows = await cursor.fetchall()
            
        industry_norm = industry.strip().lower()
        state_norm = state.strip().lower()
        
        scored_festivals = []
        for row in rows:
            f = dict(row)
            
            # Deserialize JSON columns
            for k in [
                "states_primary", "states_secondary", "industries_high", 
                "industries_medium", "industries_low", "recommended_angles", 
                "hooks", "avoid"
            ]:
                if k in f:
                    f[k] = from_json(f[k])
            
            # Normalize list items for comparisons
            high_list = [i.lower() for i in (f.get("industries_high") or [])]
            med_list = [i.lower() for i in (f.get("industries_medium") or [])]
            low_list = [i.lower() for i in (f.get("industries_low") or [])]
            primary_states = [s.lower() for s in (f.get("states_primary") or [])]
            secondary_states = [s.lower() for s in (f.get("states_secondary") or [])]
            
            # Regional state check: filter out festivals that are specific to a different region
            state_matched = True
            if primary_states:
                state_matched = (
                    (state_norm in primary_states) or 
                    (state_norm in secondary_states) or 
                    (f.get("is_national") == 1)
                )
                
            if not state_matched:
                continue
                
            # Compute relevance score:
            # 3 = industry in industries_high (or 'ALL' is in industries_high)
            # 2 = industry in industries_medium (or 'ALL' is in industries_medium)
            # 1 = industry in industries_low (or 'ALL' is in industries_low) or is_national
            # 0 = no match (exclude)
            score = 0
            if industry_norm == "all":
                score = 3
            elif "all" in high_list or industry_norm in high_list:
                score = 3
            elif "all" in med_list or industry_norm in med_list:
                score = 2
            elif "all" in low_list or industry_norm in low_list or f.get("is_national") == 1:
                score = 1
            elif f.get("is_national") == 1:
                score = 1
                
            if score > 0:
                f["relevance_score"] = score
                scored_festivals.append(f)
                
        # Sort by:
        # 1. relevance_score desc
        # 2. matches queried month desc (to prioritize target-month events over other lunar events)
        # 3. is_national desc
        scored_festivals.sort(
            key=lambda x: (
                x["relevance_score"],
                1 if str(x.get("fixed_month")) == str(month) else 0,
                x.get("is_national", 0)
            ),
            reverse=True
        )
        
        # Return top 8 festivals max
        return scored_festivals[:8]

    async def get_festival_angles_for_brand(
        self, brand_id: str, festival_ids: List[str]
    ) -> List[dict]:
        """Fetch a brand profile and call Gemini concurrently to generate custom campaign angles.
        
        Args:
            brand_id: The UUID of the brand.
            festival_ids: A list of festival UUIDs to generate angles for.
            
        Returns:
            A list of dictionary objects matching the FestivalWithAngle schema.
        """
        logger.info("Generating campaign angles for brand %s, festivals=%s", brand_id, festival_ids)
        
        # 1. Fetch brand profile details
        from services.brand_service import BrandService
        brand_service = BrandService(self.db)
        brand_response = await brand_service.get_brand(brand_id)
        brand = brand_response.model_dump()
        brand_summary = brand.get("brand_summary", "")
        
        # 2. Fetch festival entities from database
        festivals = []
        for fid in festival_ids:
            query = "SELECT * FROM festivals WHERE id = ? AND is_active = 1"
            async with self.db.execute(query, (fid,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    f = dict(row)
                    for k in [
                        "states_primary", "states_secondary", "industries_high", 
                        "industries_medium", "industries_low", "recommended_angles", 
                        "hooks", "avoid"
                    ]:
                        if k in f:
                            f[k] = from_json(f[k])
                    festivals.append(f)
                    
        # 3. Setup prompt worker function for concurrent executions
        from prompts.festival_prompts import get_festival_angle_prompt
        
        async def process_festival(f: dict) -> dict:
            # Recompute relevance score for the prompt formatting
            high_list = [i.lower() for i in (f.get("industries_high") or [])]
            med_list = [i.lower() for i in (f.get("industries_medium") or [])]
            low_list = [i.lower() for i in (f.get("industries_low") or [])]
            industry_norm = brand.get("industry", "").lower()
            
            score = 1
            if "all" in high_list or industry_norm in high_list:
                score = 3
            elif "all" in med_list or industry_norm in med_list:
                score = 2
            elif "all" in low_list or industry_norm in low_list:
                score = 1
            f["relevance_score"] = score
            
            prompt = get_festival_angle_prompt(brand_summary, brand, f)
            try:
                # Query Gemini JSON
                gemini_res = await self.gemini.generate_json(prompt)
                
                # Assemble return structure
                res = dict(f)
                res["should_post"] = gemini_res.get("should_post", True)
                res["relevance_reason"] = gemini_res.get("relevance_reason", "")
                res["recommended_angle"] = gemini_res.get("recommended_angle", "")
                res["content_ideas"] = gemini_res.get("content_ideas", [])
                res["offer_opportunity"] = gemini_res.get("offer_opportunity", False)
                res["offer_suggestion"] = gemini_res.get("offer_suggestion")
                res["what_competitors_will_do"] = gemini_res.get("what_competitors_will_do", "")
                
                # Format datetime
                if isinstance(res.get("created_at"), str):
                    res["created_at"] = datetime.fromisoformat(res["created_at"].replace("Z", "+00:00"))
                elif res.get("created_at") is None:
                    res["created_at"] = datetime.utcnow()
                    
                # Convert SQLite flags to bool
                res["is_national"] = bool(res.get("is_national", 0))
                res["is_shopping_occasion"] = bool(res.get("is_shopping_occasion", 0))
                res["is_gifting_occasion"] = bool(res.get("is_gifting_occasion", 0))
                res["is_active"] = bool(res.get("is_active", 1))
                
                return res
            except Exception as e:
                logger.error("Error generating campaign angle for festival %s: %s", f.get("name"), str(e))
                # Fallback implementation on model failure
                res = dict(f)
                res["should_post"] = False
                res["relevance_reason"] = f"Failed to generate custom angle: {str(e)}"
                res["recommended_angle"] = f"Celebrate {f.get('name')}!"
                res["content_ideas"] = []
                res["offer_opportunity"] = False
                res["offer_suggestion"] = None
                res["what_competitors_will_do"] = ""
                
                if isinstance(res.get("created_at"), str):
                    res["created_at"] = datetime.fromisoformat(res["created_at"].replace("Z", "+00:00"))
                elif res.get("created_at") is None:
                    res["created_at"] = datetime.utcnow()
                    
                res["is_national"] = bool(res.get("is_national", 0))
                res["is_shopping_occasion"] = bool(res.get("is_shopping_occasion", 0))
                res["is_gifting_occasion"] = bool(res.get("is_gifting_occasion", 0))
                res["is_active"] = bool(res.get("is_active", 1))
                return res

        # Run sequentially to avoid hitting Groq API free tier rate limits
        results = []
        for f in festivals:
            res = await process_festival(f)
            results.append(res)
            # Add a short delay between requests to protect token limits
            await asyncio.sleep(1.5)
            
        return results
