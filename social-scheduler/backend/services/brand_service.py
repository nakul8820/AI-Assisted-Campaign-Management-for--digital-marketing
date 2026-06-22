"""Brand service module.

Coordinates all operations on Brand records including creation, database insertion,
updates, setup completion audits, template queries, and summary generation via Gemini.
"""
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
import aiosqlite
from fastapi import HTTPException

from config import settings
from database import to_json, from_json, JSON_FIELDS
from models.brand import BrandCreate, BrandUpdate, BrandResponse
from models.key_date import BrandKeyDateCreate, BrandKeyDateResponse
from services.ai_service import AIService

logger = logging.getLogger(__name__)

class BrandService:
    """Service class encapsulating business logic for brand operations."""
    
    def __init__(self, db: aiosqlite.Connection) -> None:
        """Initialize the BrandService with database connection and Gemini service.
        
        Args:
            db: The async aiosqlite Connection object.
        """
        self.db = db
        self.gemini = AIService()

    def calculate_setup_completion(self, brand: dict) -> int:
        """Calculate the percentage of optional profile setup fields completed.
        
        Evaluates 10 specific optional setup fields.
        
        Args:
            brand: A dictionary containing the brand profile data.
            
        Returns:
            An integer percentage from 0 to 100.
        """
        fields_to_check = [
            "tagline",
            "website",
            "audience_ideal_customer",
            "voice_adjectives",
            "content_pillars",
            "competitors_handles",
            "audience_secondary_language",
            "voice_words_never_use",
            "voice_phrases_always_use",
            "posting_frequency"
        ]
        filled_count = 0
        for field in fields_to_check:
            val = brand.get(field)
            if val is None:
                continue
            
            # For strings, ensure it's not empty, whitespace, or empty JSON structures
            if isinstance(val, str):
                val_stripped = val.strip()
                if val_stripped not in ("", "[]", "{}"):
                    filled_count += 1
            # For collections, ensure they contain at least one element
            elif isinstance(val, (list, dict)):
                if len(val) > 0:
                    filled_count += 1
            # Any other truthy/non-None values
            else:
                filled_count += 1
                
        return int((filled_count / len(fields_to_check)) * 100)

    async def get_brand(self, brand_id: str) -> BrandResponse:
        """Retrieve a brand by its unique identifier.
        
        Args:
            brand_id: The UUID of the brand.
            
        Returns:
            A populated BrandResponse model.
            
        Raises:
            HTTPException: If the brand does not exist.
        """
        logger.info("Retrieving brand %s", brand_id)
        query = "SELECT * FROM brands WHERE id = ?"
        async with self.db.execute(query, (brand_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                logger.warning("Brand %s not found.", brand_id)
                raise HTTPException(status_code=404, detail="Brand not found")
                
            brand_dict = dict(row)
            
            # Deserialize JSON fields
            for k in JSON_FIELDS:
                if k in brand_dict:
                    brand_dict[k] = from_json(brand_dict[k])
            
            # Parse datetime fields
            for field in ("created_at", "updated_at"):
                if brand_dict.get(field):
                    val = brand_dict[field]
                    if isinstance(val, str):
                        try:
                            brand_dict[field] = datetime.fromisoformat(val.replace("Z", "+00:00"))
                        except ValueError:
                            brand_dict[field] = datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
                            
            # Fetch instagram insights if available
            async with self.db.execute("SELECT * FROM client_insights WHERE brand_id = ?", (brand_id,)) as insights_cursor:
                insights_row = await insights_cursor.fetchone()
                if insights_row:
                    brand_dict["instagram_insights"] = dict(insights_row)
            
            completion = self.calculate_setup_completion(brand_dict)
            brand_dict["setup_completion_percent"] = completion
            return BrandResponse(**brand_dict)

    async def create_brand(self, data: BrandCreate) -> BrandResponse:
        """Create a new brand profile.
        
        Generates an ID, resolves template defaults if pillars are not provided,
        saves the profile to the database, generates a summary, and returns the response.
        
        Args:
            data: The validated BrandCreate request payload.
            
        Returns:
            The newly created BrandResponse.
        """
        brand_id = str(uuid.uuid4())
        logger.info("Creating brand with generated ID: %s", brand_id)
        brand_dict = data.model_dump()
        
        # Determine if content pillars were provided
        pillars_provided = False
        if brand_dict.get("content_pillars") is not None:
            if isinstance(brand_dict["content_pillars"], list) and len(brand_dict["content_pillars"]) > 0:
                pillars_provided = True
                
        # If pillars not provided, fetch default industry template recommendations from Gemini
        if not pillars_provided:
            logger.info("Content pillars not provided. Querying industry template recommendations from Gemini.")
            template = await self.get_industry_template(
                industry=data.industry,
                city=data.city,
                state=data.state,
                name=data.name
            )
            brand_dict["industry_template"] = template
            
            # Apply defaults from the recommended template
            brand_dict["content_pillars"] = template.get("recommended_pillars")
            brand_dict["posting_frequency"] = template.get("recommended_post_frequency")
            brand_dict["content_post_types"] = template.get("recommended_post_types")
            
            voice_defaults = template.get("voice_defaults", {})
            brand_dict["voice_formality"] = voice_defaults.get("formality", 5)
            brand_dict["voice_humor"] = voice_defaults.get("humor", 5)
            brand_dict["voice_boldness"] = voice_defaults.get("boldness", 5)
            brand_dict["voice_emotionality"] = voice_defaults.get("emotionality", 5)
            
            brand_dict["voice_adjectives"] = template.get("suggested_adjectives")
            brand_dict["content_cta_preferences"] = template.get("suggested_ctas")
            brand_dict["content_topics_avoid"] = template.get("topics_to_avoid")
            
        # Set audit fields
        now = datetime.utcnow()
        brand_dict["id"] = brand_id
        brand_dict["created_at"] = now
        brand_dict["updated_at"] = now
        brand_dict["brand_summary"] = None  # To be generated after insertion
        
        # Serialize fields for database query
        db_data = {}
        for k, v in brand_dict.items():
            if k in JSON_FIELDS:
                db_data[k] = to_json(v)
            elif isinstance(v, datetime):
                db_data[k] = v.isoformat()
            else:
                db_data[k] = v
                
        columns = ", ".join(db_data.keys())
        placeholders = ", ".join([f":{k}" for k in db_data.keys()])
        query = f"INSERT INTO brands ({columns}) VALUES ({placeholders})"
        
        await self.db.execute(query, db_data)
        await self.db.commit()
        
        # Call regenerate_summary to populate the brand summary
        summary = await self.regenerate_summary(brand_id)
        brand_dict["brand_summary"] = summary
        
        # Return full response
        completion = self.calculate_setup_completion(brand_dict)
        brand_dict["setup_completion_percent"] = completion
        return BrandResponse(**brand_dict)

    async def update_brand(self, brand_id: str, data: BrandUpdate) -> BrandResponse:
        """Perform a partial update on a brand.
        
        Regenerates the summary automatically if any brand-defining field has changed.
        
        Args:
            brand_id: The UUID of the brand.
            data: The BrandUpdate payload containing fields to update.
            
        Returns:
            The updated BrandResponse.
        """
        logger.info("Updating brand %s", brand_id)
        # Verify brand exists first
        existing = await self.get_brand(brand_id)
        existing_dict = existing.model_dump()
        
        update_dict = data.model_dump(exclude_unset=True)
        if not update_dict:
            return existing
            
        # Define fields that impact brand identity and trigger summary regeneration
        brand_defining_fields = ["name", "industry", "city", "state", "description", "tagline"]
        should_regenerate = False
        
        for k, v in update_dict.items():
            # If field is brand-defining, starts with audience_ or voice_, and its value changed
            if k in brand_defining_fields or k.startswith("audience_") or k.startswith("voice_"):
                if existing_dict.get(k) != v:
                    should_regenerate = True
                    break
                    
        # If user explicitly updated the summary, do not auto-regenerate it
        if "brand_summary" in update_dict and update_dict["brand_summary"] != existing_dict.get("brand_summary"):
            should_regenerate = False
            
        # Apply the current timestamp
        now = datetime.utcnow()
        update_dict["updated_at"] = now
        
        # Serialize fields for database query
        db_update = {}
        for k, v in update_dict.items():
            if k in JSON_FIELDS:
                db_update[k] = to_json(v)
            elif isinstance(v, datetime):
                db_update[k] = v.isoformat()
            else:
                db_update[k] = v
                
        set_clause = ", ".join([f"{k} = :{k}" for k in db_update.keys()])
        query = f"UPDATE brands SET {set_clause} WHERE id = :target_id"
        db_update["target_id"] = brand_id
        
        await self.db.execute(query, db_update)
        await self.db.commit()
        
        if should_regenerate:
            logger.info("Brand-defining field changed. Regenerating brand summary.")
            await self.regenerate_summary(brand_id)
            
        return await self.get_brand(brand_id)

    async def regenerate_summary(self, brand_id: str) -> str:
        """Call Gemini to recreate the brand summary briefing and save it to the DB.
        
        Args:
            brand_id: The UUID of the brand.
            
        Returns:
            The new generated brand summary string.
        """
        logger.info("Regenerating brand summary for %s", brand_id)
        brand = await self.get_brand(brand_id)
        brand_dict = brand.model_dump()
        
        from prompts.brand_prompts import get_brand_summary_prompt
        prompt = get_brand_summary_prompt(brand_dict)
        
        summary = await self.gemini.generate(prompt)
        summary = summary.strip()
        
        now = datetime.utcnow()
        await self.db.execute(
            "UPDATE brands SET brand_summary = ?, updated_at = ? WHERE id = ?",
            (summary, now.isoformat(), brand_id)
        )
        await self.db.commit()
        logger.info("Brand summary successfully regenerated and saved.")
        return summary

    async def get_industry_template(
        self, industry: str, city: str, state: str, name: str
    ) -> dict:
        """Query Gemini to generate suggested default configurations based on industry and location.
        
        Args:
            industry: Brand's industry.
            city: Brand's city.
            state: Brand's state.
            name: Brand's name.
            
        Returns:
            A dictionary conforming to the IndustryTemplateResponse schema.
        """
        logger.info("Fetching industry template recommendations from Gemini for industry '%s'", industry)
        from prompts.brand_prompts import get_industry_template_prompt
        prompt = get_industry_template_prompt(industry, city, state, name)
        return await self.gemini.generate_json(prompt)

    async def list_brands(self) -> List[dict]:
        """Fetch a summary listing of all brands in the system.
        
        Returns:
            A list of brand dictionaries containing list-dashboard attributes.
        """
        logger.info("Fetching all brands listing.")
        query = "SELECT * FROM brands"
        async with self.db.execute(query) as cursor:
            rows = await cursor.fetchall()
            brands = []
            for row in rows:
                brand_dict = dict(row)
                
                # Deserialize JSON fields
                for k in JSON_FIELDS:
                    if k in brand_dict:
                        brand_dict[k] = from_json(brand_dict[k])
                        
                completion = self.calculate_setup_completion(brand_dict)
                brand_dict["setup_completion_percent"] = completion
                brands.append(brand_dict)
            return brands

    async def get_key_dates(self, brand_id: str) -> List[BrandKeyDateResponse]:
        """Fetch all key dates for a brand."""
        query = "SELECT * FROM brand_key_dates WHERE brand_id = ? ORDER BY month, day"
        async with self.db.execute(query, (brand_id,)) as cursor:
            rows = await cursor.fetchall()
            dates = []
            for row in rows:
                d = dict(row)
                if isinstance(d.get("created_at"), str):
                    try:
                        d["created_at"] = datetime.fromisoformat(d["created_at"].replace("Z", "+00:00"))
                    except ValueError:
                        d["created_at"] = datetime.strptime(d["created_at"], "%Y-%m-%d %H:%M:%S")
                dates.append(BrandKeyDateResponse(**d))
            return dates

    async def create_key_date(self, brand_id: str, data: BrandKeyDateCreate) -> BrandKeyDateResponse:
        """Create a new key date for a brand."""
        date_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        db_data = data.model_dump()
        db_data["id"] = date_id
        db_data["brand_id"] = brand_id
        db_data["created_at"] = now.isoformat()
        
        columns = ", ".join(db_data.keys())
        placeholders = ", ".join([f":{k}" for k in db_data.keys()])
        query = f"INSERT INTO brand_key_dates ({columns}) VALUES ({placeholders})"
        
        await self.db.execute(query, db_data)
        await self.db.commit()
        
        db_data["created_at"] = now
        return BrandKeyDateResponse(**db_data)

    async def delete_key_date(self, brand_id: str, date_id: str) -> bool:
        """Delete a key date."""
        await self.db.execute("DELETE FROM brand_key_dates WHERE id = ? AND brand_id = ?", (date_id, brand_id))
        await self.db.commit()
        return True
