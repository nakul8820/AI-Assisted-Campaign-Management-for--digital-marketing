"""Integration and unit tests for the Social Media Scheduler backend.

Validates settings, database tables, JSON helpers, Gemini service, BrandService logic,
and API routes using FastAPI's TestClient.
"""
import os
import asyncio
import json
import unittest
from datetime import datetime
from unittest.mock import patch, AsyncMock
import aiosqlite

# Ensure correct working directory/pythonpath
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from database import to_json, from_json, init_db, get_db_path
from models.brand import BrandCreate, BrandUpdate, BrandResponse
from services.ai_service import AIService
from services.brand_service import BrandService
from main import app

class TestAIServiceProvider(unittest.IsolatedAsyncioTestCase):
    @patch("services.ai_service.settings")
    @patch("google.genai.Client")
    @patch("groq.AsyncGroq")
    def test_provider_initialization_gemini(self, mock_groq, mock_genai, mock_settings):
        mock_settings.AI_PROVIDER = "gemini"
        mock_settings.GEMINI_API_KEY = "test_key"
        mock_settings.GEMINI_MODEL = "gemini-model"
        
        service = AIService()
        self.assertEqual(service.provider, "gemini")
        self.assertEqual(service.model_name, "gemini-model")
        mock_genai.assert_called_once_with(api_key="test_key")
        mock_groq.assert_not_called()

    @patch("services.ai_service.settings")
    @patch("google.genai.Client")
    @patch("groq.AsyncGroq")
    def test_provider_initialization_groq(self, mock_groq, mock_genai, mock_settings):
        mock_settings.AI_PROVIDER = "groq"
        mock_settings.GROQ_API_KEY = "test_key"
        mock_settings.GROQ_MODEL = "groq-model"
        
        service = AIService()
        self.assertEqual(service.provider, "groq")
        self.assertEqual(service.model_name, "groq-model")
        mock_groq.assert_called_once_with(api_key="test_key")
        mock_genai.assert_not_called()

class TestDatabaseHelpers(unittest.TestCase):
    """Test standard database JSON serialization and deserialization helpers."""
    
    def test_to_json(self):
        self.assertIsNone(to_json(None))
        self.assertEqual(to_json([1, 2, 3]), "[1, 2, 3]")
        self.assertEqual(to_json({"a": 1}), '{"a": 1}')
        
    def test_from_json(self):
        self.assertIsNone(from_json(None))
        self.assertEqual(from_json("[1, 2, 3]"), [1, 2, 3])
        self.assertEqual(from_json('{"a": 1}'), {"a": 1})
        # Graceful fallback for non-json
        self.assertEqual(from_json("plain text"), "plain text")

class TestBrandSetupCompletion(unittest.TestCase):
    """Test calculations for profile setup completion percentage."""
    
    def test_setup_completion_calculation(self):
        # Create an instance with a dummy db connection
        service = BrandService(None)
        
        # Test 0% completion
        brand_0 = {}
        self.assertEqual(service.calculate_setup_completion(brand_0), 0)
        
        # Test partial completion (e.g. tagline and website present -> 2/10 fields = 20%)
        brand_20 = {
            "tagline": "A cool tagline",
            "website": "https://example.com"
        }
        self.assertEqual(service.calculate_setup_completion(brand_20), 20)
        
        # Test list fields and dict fields non-empty check
        brand_50 = {
            "tagline": "Tagline",
            "website": "https://example.com",
            "audience_ideal_customer": "SMEs in India",
            "voice_adjectives": ["bold", "friendly"],
            "content_pillars": [{"name": "Pillar 1", "description": "Desc"}]
        }
        self.assertEqual(service.calculate_setup_completion(brand_50), 50)
        
        # Test empty list and empty dict are not counted as filled
        brand_empty_lists = {
            "tagline": "Tagline",
            "voice_adjectives": [],
            "content_pillars": None,
            "posting_frequency": {}
        }
        self.assertEqual(service.calculate_setup_completion(brand_empty_lists), 10)

class TestAsyncServices(unittest.IsolatedAsyncioTestCase):
    """Test database tables and service layer operations asynchronously."""
    
    async def asyncSetUp(self):
        # Use an in-memory or temporary SQLite test database
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_scheduler.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        self.service = BrandService(self.db)
        
    async def asyncTearDown(self):
        await self.db.close()
        # Clean up test DB file
        path = get_db_path()
        if os.path.exists(path):
            os.remove(path)

    @patch("services.ai_service.AIService.generate")
    @patch("services.ai_service.AIService.generate_json")
    async def test_create_brand_with_pillars(self, mock_gen_json, mock_gen):
        # Stub Gemini summary generation
        mock_gen.return_value = "This brand is a premium shoe seller. Their audience is young urban runners."
        
        create_payload = BrandCreate(
            name="Urban Runners",
            industry="Retail",
            city="Pune",
            state="Maharashtra",
            tagline="Run free",
            content_pillars=[{"name": "Products", "description": "Show products", "frequency_per_month": 4, "best_platforms": ["Instagram"]}]
        )
        
        brand = await self.service.create_brand(create_payload)
        
        self.assertEqual(brand.name, "Urban Runners")
        self.assertEqual(brand.city, "Pune")
        self.assertEqual(brand.brand_summary, "This brand is a premium shoe seller. Their audience is young urban runners.")
        # Setup completion percent check: tagline (yes), website (no), audience_ideal_customer (no), voice_adjectives (no),
        # content_pillars (yes), competitors_handles (no), audience_secondary_language (no), voice_words_never_use (no),
        # voice_phrases_always_use (no), posting_frequency (no) -> 2/10 = 20%
        self.assertEqual(brand.setup_completion_percent, 20)
        
        # Verify it exists in database
        fetched = await self.service.get_brand(brand.id)
        self.assertEqual(fetched.name, "Urban Runners")
        self.assertEqual(fetched.setup_completion_percent, 20)

    @patch("services.ai_service.AIService.generate")
    @patch("services.ai_service.AIService.generate_json")
    async def test_create_brand_no_pillars_populates_defaults(self, mock_gen_json, mock_gen):
        # Stub templates from Gemini
        mock_template = {
            "recommended_pillars": [{"name": "Tech Tips", "description": "Educational tips", "frequency_per_month": 8, "best_platforms": ["LinkedIn"]}],
            "recommended_post_frequency": {"Instagram": 2, "LinkedIn": 3, "Facebook": 1},
            "recommended_post_types": {"Instagram": ["carousel"], "LinkedIn": ["text"], "Facebook": ["static"]},
            "voice_defaults": {"formality": 8, "humor": 2, "boldness": 6, "emotionality": 3},
            "suggested_adjectives": ["professional", "insightful"],
            "suggested_ctas": ["Learn more"],
            "topics_to_avoid": ["politics"],
            "industry_specific_tips": ["Post on weekdays"]
        }
        mock_gen_json.return_value = mock_template
        mock_gen.return_value = "This brand is a B2B SaaS startup. Their audience is CTOs in Bangalore."
        
        create_payload = BrandCreate(
            name="SaaSify",
            industry="Software",
            city="Bangalore",
            state="Karnataka"
        )
        
        brand = await self.service.create_brand(create_payload)
        
        # Should have run template query since content_pillars was empty
        mock_gen_json.assert_called_once()
        
        self.assertEqual(brand.name, "SaaSify")
        self.assertEqual(brand.content_pillars, mock_template["recommended_pillars"])
        self.assertEqual(brand.posting_frequency, mock_template["recommended_post_frequency"])
        self.assertEqual(brand.voice_formality, 8)
        self.assertEqual(brand.voice_adjectives, ["professional", "insightful"])
        self.assertEqual(brand.brand_summary, "This brand is a B2B SaaS startup. Their audience is CTOs in Bangalore.")
        
        # Setup completion percent: tagline (no), website (no), audience_ideal_customer (no),
        # voice_adjectives (yes), content_pillars (yes), competitors_handles (no),
        # audience_secondary_language (no), voice_words_never_use (no), voice_phrases_always_use (no),
        # posting_frequency (yes) -> 3/10 = 30%
        self.assertEqual(brand.setup_completion_percent, 30)

    @patch("services.ai_service.AIService.generate")
    async def test_update_brand_trigger_summary_regeneration(self, mock_gen):
        mock_gen.return_value = "Updated summary briefing."
        
        # Insert a raw brand
        brand_id = "test-uuid"
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "INSERT INTO brands (id, name, industry, city, state, created_at, updated_at, brand_summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (brand_id, "Old Name", "Old Industry", "Old City", "Old State", now, now, "Old Summary")
        )
        await self.db.commit()
        
        # Perform update changing the name (brand-defining)
        update_payload = BrandUpdate(name="New Name")
        updated_brand = await self.service.update_brand(brand_id, update_payload)
        
        self.assertEqual(updated_brand.name, "New Name")
        self.assertEqual(updated_brand.brand_summary, "Updated summary briefing.")
        mock_gen.assert_called_once()

    @patch("services.ai_service.AIService.generate")
    async def test_update_brand_no_regeneration_on_non_defining_fields(self, mock_gen):
        # Insert a raw brand
        brand_id = "test-uuid-2"
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "INSERT INTO brands (id, name, industry, city, state, website, created_at, updated_at, brand_summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (brand_id, "Same Name", "Same Industry", "Same City", "Same State", "https://old.com", now, now, "Same Summary")
        )
        await self.db.commit()
        
        # Perform update changing website (non-defining)
        update_payload = BrandUpdate(website="https://new.com")
        updated_brand = await self.service.update_brand(brand_id, update_payload)
        
        self.assertEqual(updated_brand.website, "https://new.com")
        self.assertEqual(updated_brand.brand_summary, "Same Summary")
        mock_gen.assert_not_called()

class TestAPIEndpoints(unittest.IsolatedAsyncioTestCase):
    """Test all API routes using FastAPI's TestClient."""
    
    async def asyncSetUp(self):
        # Ensure database is clean
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_api_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_api_scheduler.db"
        await init_db()
        # Install httpx locally or use test client
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        # Clean up database
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    def test_health_check(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "version": "1.0.0"})
        
    def test_api_key_header_missing(self):
        response = self.client.get("/brands")
        self.assertEqual(response.status_code, 401)
        self.assertIn("Invalid or missing API Key", response.json()["detail"])

    @patch("services.brand_service.BrandService.create_brand")
    def test_create_brand_endpoint(self, mock_create):
        # Mock responses
        now = datetime.utcnow()
        mock_create.return_value = BrandResponse(
            id="test-uuid",
            name="Brand X",
            industry="Apparel",
            city="Mumbai",
            state="Maharashtra",
            created_at=now,
            updated_at=now,
            setup_completion_percent=10,
            brand_summary="Summary"
        )
        
        headers = {"X-API-Key": "poc-key-2024"}
        payload = {
            "name": "Brand X",
            "industry": "Apparel",
            "city": "Mumbai",
            "state": "Maharashtra"
        }
        
        response = self.client.post("/brands", json=payload, headers=headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["name"], "Brand X")
        self.assertEqual(response.json()["id"], "test-uuid")

from services.festival_service import FestivalService

class TestFestivalService(unittest.IsolatedAsyncioTestCase):
    """Test festival ranking, filtering, and campaign angle generation."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_scheduler.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        self.service = FestivalService(self.db)
        
        # Automatically seed the database
        from scripts.seed_festivals import seed_festivals
        await seed_festivals()
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    async def test_seed_festivals_count(self):
        # We expect 28 records seeded
        async with self.db.execute("SELECT COUNT(*) as count FROM festivals") as cursor:
            row = await cursor.fetchone()
            self.assertEqual(row["count"], 28)

    async def test_get_festivals_for_month_filtering(self):
        # Test January festivals (Republic Day, Makar Sankranti, Pongal, New Year)
        results = self.service.get_festivals_for_month(
            year=2026, month=1, industry="Retail", state="Maharashtra"
        )
        # Should return some festivals
        results_list = await results
        self.assertTrue(len(results_list) > 0)
        
        # Verify Republic Day is returned and is national
        rep_day = next((f for f in results_list if f["name"] == "Republic Day"), None)
        self.assertIsNotNone(rep_day)
        self.assertEqual(rep_day["is_national"], 1)
        self.assertEqual(rep_day["relevance_score"], 3) # Retail is part of "ALL", so score 3
        
    async def test_regional_exclusion(self):
        # Onam has states_primary = ["Kerala"] and is_national = 0
        # If we query for Kerala: Onam should be included
        kerala_results = await self.service.get_festivals_for_month(
            year=2026, month=8, industry="Retail", state="Kerala"
        )
        onam_kerala = next((f for f in kerala_results if f["name"] == "Onam"), None)
        self.assertIsNotNone(onam_kerala)
        
        # If we query for Maharashtra: Onam should be excluded
        mah_results = await self.service.get_festivals_for_month(
            year=2026, month=8, industry="Retail", state="Maharashtra"
        )
        onam_mah = next((f for f in mah_results if f["name"] == "Onam"), None)
        self.assertIsNone(onam_mah)

class TestFestivalAPIEndpoints(unittest.IsolatedAsyncioTestCase):
    """Test all festival API routes."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_api_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_api_scheduler.db"
        await init_db()
        from scripts.seed_festivals import seed_festivals
        await seed_festivals()
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    def test_get_festivals_listing(self):
        headers = {"X-API-Key": "poc-key-2024"}
        response = self.client.get("/festivals?month=1", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(len(response.json()) > 0)
        
    def test_get_festivals_month_preview(self):
        headers = {"X-API-Key": "poc-key-2024"}
        response = self.client.get("/festivals/month/2026/1?industry=Retail&state=Maharashtra", headers=headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["month"], 1)
        self.assertEqual(data["industry"], "Retail")
        self.assertTrue(data["total_count"] > 0)

from services.calendar_service import CalendarService
from models.calendar import CalendarGenerateRequest, PostRescheduleRequest
from datetime import date, time

class TestCalendarService(unittest.IsolatedAsyncioTestCase):
    """Test calendar generation rules, validation, and reschedule actions."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_scheduler.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        self.service = CalendarService(self.db)
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    @patch("services.ai_service.AIService.generate_json")
    async def test_generate_calendar_success(self, mock_gen_json):
        # Insert a dummy brand
        brand_id = "brand-uuid-1"
        now = datetime.utcnow().isoformat()
        await self.db.execute(
            "INSERT INTO brands (id, name, industry, city, state, posting_frequency, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (brand_id, "Retailer", "Retail", "Mumbai", "Maharashtra", '{"Instagram": 3}', now, now)
        )
        
        # Insert a default campaign for it
        campaign_id = "camp-uuid-1"
        await self.db.execute(
            "INSERT INTO campaigns (id, brand_id, name, campaign_type, goals, start_date, end_date, status, created_by, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (campaign_id, brand_id, "Always On Test", "always_on", '["awareness"]', now[:10], None, "active", "admin", now, now)
        )
        await self.db.commit()
        
        # Stub Gemini posts response
        mock_gen_json.return_value = [
            {
                "date": "2026-06-01",
                "day_of_week": "Monday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Product",
                "content_idea": "Idea 1",
                "hook_suggestion": "Hook 1",
                "visual_direction": "Visual 1",
                "occasion_tie_in": None,
                "priority": "medium",
                "estimated_engagement": "medium",
                "suggested_posting_time": "09:00"
            },
            {
                "date": "2026-06-02",
                "day_of_week": "Tuesday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Product",
                "content_idea": "Idea 2",
                "hook_suggestion": "Hook 2",
                "visual_direction": "Visual 2",
                "occasion_tie_in": None,
                "priority": "medium",
                "estimated_engagement": "medium",
                "suggested_posting_time": "09:00"
            },
            {
                "date": "2026-06-03",
                "day_of_week": "Tuesday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Product",
                "content_idea": "Idea 3",
                "hook_suggestion": "Hook 3",
                "visual_direction": "Visual 3",
                "occasion_tie_in": None,
                "priority": "medium",
                "estimated_engagement": "medium",
                "suggested_posting_time": "09:00"
            },
            {
                "date": "2026-06-04",
                "day_of_week": "Tuesday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Product",
                "content_idea": "Idea 4",
                "hook_suggestion": "Hook 4",
                "visual_direction": "Visual 4",
                "occasion_tie_in": None,
                "priority": "medium",
                "estimated_engagement": "medium",
                "suggested_posting_time": "09:00"
            }
        ]
        
        request = CalendarGenerateRequest(
            brand_id=brand_id,
            month=6,
            year=2026,
            platforms=["Instagram"]
        )
        
        res = await self.service.generate_calendar(request)
        self.assertEqual(res.status, "ready")
        self.assertEqual(res.total_posts, 4)
        self.assertEqual(len(res.posts), 4)
        self.assertEqual(res.posts[0].platform, "Instagram")

    async def test_reschedule_post(self):
        # Insert a dummy post
        post_id = "post-uuid-1"
        calendar_id = "cal-uuid-1"
        brand_id = "brand-uuid-1"
        now = datetime.utcnow().isoformat()
        
        await self.db.execute(
            "INSERT INTO posts (id, calendar_id, brand_id, scheduled_date, platform, post_type, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (post_id, calendar_id, brand_id, "2026-06-01", "Instagram", "static", now, now)
        )
        await self.db.commit()
        
        req = PostRescheduleRequest(
            new_date=date(2026, 6, 15),
            new_time=time(14, 30)
        )
        
        res = await self.service.reschedule_post(post_id, req)
        self.assertEqual(res.scheduled_date, date(2026, 6, 15))
        self.assertEqual(res.scheduled_time, time(14, 30))
        self.assertEqual(res.day_of_week, "Monday") # June 15, 2026 is Monday!

class TestCalendarAPIEndpoints(unittest.IsolatedAsyncioTestCase):
    """Test all calendar API routes."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_api_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_api_scheduler.db"
        await init_db()
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    def test_list_brand_calendars_empty(self):
        headers = {"X-API-Key": "poc-key-2024"}
        response = self.client.get("/calendar/brand/brand-uuid", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

from fastapi import BackgroundTasks
from services.caption_service import CaptionService
from models.caption import (
    CaptionGenerateRequest,
    CaptionRefineRequest,
    CaptionBatchGenerateRequest,
    CaptionResponse,
    EngagementScore
)

class TestCaptionServiceAndRouter(unittest.IsolatedAsyncioTestCase):
    """Test caption generation, refinement, batch generation, and pattern learning."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_scheduler.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        self.service = CaptionService(self.db)
        
        # Insert a dummy brand
        self.brand_id = "test-brand-s4"
        self.now_str = datetime.utcnow().isoformat()
        await self.db.execute(
            """INSERT INTO brands (
                id, name, industry, city, state, audience_primary_language, audience_secondary_language, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.brand_id, "Specialty Coffee Ahmedabad", "Retail", "Ahmedabad", "Gujarat", "English", "Gujarati", self.now_str, self.now_str)
        )
        
        # Insert a dummy calendar
        self.calendar_id = "test-cal-s4"
        await self.db.execute(
            "INSERT INTO calendars (id, brand_id, month, year, status) VALUES (?, ?, ?, ?, 'ready')",
            (self.calendar_id, self.brand_id, 6, 2026)
        )
        
        # Insert a dummy post
        self.post_id = "test-post-s4"
        await self.db.execute(
            """INSERT INTO posts (
                id, calendar_id, brand_id, scheduled_date, platform, post_type, content_pillar, content_idea, hook_suggestion, visual_direction, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (self.post_id, self.calendar_id, self.brand_id, "2026-06-01", "Instagram", "static", "Product Showcase", "Showcasing manual brew methods", "Brewing magic in Ahmedabad.", "Close up of v60 brew", self.now_str, self.now_str)
        )
        await self.db.commit()
        
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    @patch("services.ai_service.AIService.generate_json")
    async def test_generate_caption_success(self, mock_gen_json):
        mock_gen_json.return_value = {
            "caption_primary": "This is our primary caption text.",
            "caption_secondary": "This is our secondary caption natively written.",
            "hashtags_tier1": ["coffee", "brew"],
            "hashtags_tier2": ["ahmedabadfoodie", "specialtycoffee"],
            "hashtags_tier3": ["mycafename"],
            "cta": "Visit us today!",
            "character_count": 30,
            "engagement_score": {
                "hook_strength": 8,
                "readability": 9,
                "local_relevance": 7,
                "cta_clarity": 8,
                "brand_voice_match": 9,
                "overall": 8
            },
            "improvement_tip": "Add an emoji."
        }
        
        req = CaptionGenerateRequest(post_id=self.post_id)
        res = await self.service.generate_caption(req)
        
        self.assertEqual(res.post_id, self.post_id)
        self.assertEqual(res.caption_primary, "This is our primary caption text.")
        self.assertEqual(res.caption_secondary, "This is our secondary caption natively written.")
        self.assertEqual(res.all_hashtags, ["coffee", "brew", "ahmedabadfoodie", "specialtycoffee", "mycafename"])
        self.assertEqual(res.engagement_score.overall, 8)
        
        # Verify it updated in database
        async with self.db.execute("SELECT caption_primary, cta FROM posts WHERE id = ?", (self.post_id,)) as cursor:
            row = await cursor.fetchone()
            self.assertEqual(row["caption_primary"], "This is our primary caption text.")
            self.assertEqual(row["cta"], "Visit us today!")

    @patch("services.ai_service.AIService.generate_json")
    async def test_refine_caption_and_background_analysis(self, mock_gen_json):
        # Setup initial caption in post
        await self.db.execute(
            "UPDATE posts SET caption_primary = 'Initial caption', engagement_score = '{\"overall\": 5}' WHERE id = ?",
            (self.post_id,)
        )
        await self.db.commit()
        
        mock_gen_json.return_value = {
            "caption_primary": "Refined caption text.",
            "caption_secondary": None,
            "hashtags_tier1": ["ref1"],
            "hashtags_tier2": ["ref2"],
            "hashtags_tier3": ["ref3"],
            "cta": "New CTA",
            "character_count": 20,
            "engagement_score": {
                "hook_strength": 9,
                "readability": 9,
                "local_relevance": 8,
                "cta_clarity": 9,
                "brand_voice_match": 9,
                "overall": 9
            },
            "improvement_tip": "None."
        }
        
        # Setup background tasks reference
        bg_tasks = BackgroundTasks()
        req = CaptionRefineRequest(post_id=self.post_id, instruction="make it refinement")
        
        # Call service
        res = await self.service.refine_caption(req, bg_tasks)
        
        self.assertEqual(res.caption_primary, "Refined caption text.")
        
        # Verify post_edits record was added
        async with self.db.execute("SELECT * FROM post_edits WHERE post_id = ?", (self.post_id,)) as cursor:
            rows = await cursor.fetchall()
            self.assertEqual(len(rows), 1)
            edit = dict(rows[0])
            self.assertEqual(edit["original_caption"], "Initial caption")
            self.assertEqual(edit["edited_caption"], "Refined caption text.")
            self.assertEqual(edit["edit_instruction"], "make it refinement")
            
        # Verify edit_count was incremented
        async with self.db.execute("SELECT edit_count FROM posts WHERE id = ?", (self.post_id,)) as cursor:
            row = await cursor.fetchone()
            self.assertEqual(row["edit_count"], 1)

    @patch("services.ai_service.AIService.generate_json")
    async def test_batch_generate_captions(self, mock_gen_json):
        mock_gen_json.return_value = [
            {
                "post_id": self.post_id,
                "caption_primary": "Batch generated primary caption.",
                "caption_secondary": None,
                "hashtags_tier1": ["batch1"],
                "hashtags_tier2": ["batch2"],
                "hashtags_tier3": ["batch3"],
                "cta": "Batch CTA",
                "character_count": 31,
                "engagement_score": {
                    "overall": 7
                },
                "improvement_tip": "Solid batch post."
            }
        ]
        
        req = CaptionBatchGenerateRequest(calendar_id=self.calendar_id)
        res = await self.service.batch_generate_captions(req)
        
        self.assertEqual(res.calendar_id, self.calendar_id)
        self.assertEqual(res.captions_generated, 1)
        self.assertEqual(len(res.results), 1)
        self.assertEqual(res.results[0].caption_primary, "Batch generated primary caption.")

    @patch("services.ai_service.AIService.generate")
    async def test_analyse_edit_patterns_with_data(self, mock_gen):
        mock_gen.return_value = "Always write under 100 characters. Never say 'stunning'."
        
        # Insert 6 edit records to satisfy the >= 5 edits requirement
        for i in range(6):
            await self.db.execute(
                """INSERT INTO post_edits (
                    id, post_id, brand_id, original_caption, edited_caption, original_length, edited_length, length_change, platform
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (f"edit-uuid-{i}", self.post_id, self.brand_id, f"Original {i}", f"Edited {i}", 10, 8, -2, "Instagram")
            )
        await self.db.commit()
        
        res = await self.service.analyse_edit_patterns(self.brand_id)
        
        self.assertEqual(res.brand_id, self.brand_id)
        self.assertEqual(res.edits_analysed, 6)
        self.assertEqual(res.pattern_summary, "Always write under 100 characters. Never say 'stunning'.")
        
        # Verify brand profile has been updated
        async with self.db.execute("SELECT performance_edits_pattern FROM brands WHERE id = ?", (self.brand_id,)) as cursor:
            row = await cursor.fetchone()
            self.assertEqual(row["performance_edits_pattern"], "Always write under 100 characters. Never say 'stunning'.")

    def test_router_generate_endpoint(self):
        headers = {"X-API-Key": "poc-key-2024"}
        payload = {
            "post_id": self.post_id,
            "force_regenerate": True
        }
        
        with patch("services.caption_service.CaptionService.generate_caption") as mock_service_call:
            now = datetime.utcnow()
            mock_service_call.return_value = CaptionResponse(
                post_id=self.post_id,
                platform="Instagram",
                caption_primary="Router caption primary",
                cta="Router CTA",
                character_count=22,
                engagement_score=EngagementScore(
                    hook_strength=7, readability=8, local_relevance=8, cta_clarity=7, brand_voice_match=8, overall=7
                ),
                improvement_tip="None",
                language_primary="English",
                generated_at=now
            )
            
            response = self.client.post("/captions/generate", json=payload, headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["caption_primary"], "Router caption primary")

    def test_router_get_history_endpoint(self):
        headers = {"X-API-Key": "poc-key-2024"}
        
        response = self.client.get(f"/captions/edit-history/{self.post_id}", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

class TestPostsWorkflow(unittest.IsolatedAsyncioTestCase):
    """Test post approval, rejection, editing, and histories for Sprint 6 workflow."""

    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_scheduler.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_scheduler.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        
        self.post_id = "test-post-workflow-id"
        self.calendar_id = "test-cal-workflow-id"
        self.brand_id = "test-brand-workflow-id"
        self.now_str = datetime.utcnow().isoformat()
        
        # Insert dummy structures
        await self.db.execute(
            """INSERT INTO brands (
                id, name, industry, city, state, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (self.brand_id, "Workflow Brand", "Software", "Bangalore", "Karnataka", self.now_str, self.now_str)
        )
        await self.db.execute(
            "INSERT INTO calendars (id, brand_id, month, year, status) VALUES (?, ?, ?, ?, 'ready')",
            (self.calendar_id, self.brand_id, 6, 2026)
        )
        await self.db.execute(
            """INSERT INTO posts (
                id, calendar_id, brand_id, scheduled_date, platform, post_type, content_pillar, content_idea, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)""",
            (self.post_id, self.calendar_id, self.brand_id, "2026-06-01", "Instagram", "static", "Product", "Original Idea", self.now_str, self.now_str)
        )
        await self.db.commit()
        
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    def test_get_approval_queue_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        # Total pending should be 0 because caption_primary is NULL
        response = self.client.get(f"/posts/{self.brand_id}/queue", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_pending"], 0)

        # Set caption_primary
        import asyncio
        async def set_caption():
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute("UPDATE posts SET caption_primary = 'My Caption' WHERE id = ?", (self.post_id,))
                await db.commit()
        asyncio.run(set_caption())

        response = self.client.get(f"/posts/{self.brand_id}/queue", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_pending"], 1)

    def test_approve_post_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        # Approve without caption should raise 400
        response = self.client.post(f"/posts/{self.post_id}/approve", json={}, headers=headers)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Cannot approve post without a caption", response.json()["detail"])

        # Set caption_primary
        import asyncio
        async def set_caption():
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute("UPDATE posts SET caption_primary = 'My Caption' WHERE id = ?", (self.post_id,))
                await db.commit()
        asyncio.run(set_caption())

        response = self.client.post(f"/posts/{self.post_id}/approve", json={"notes": "looks good"}, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "approved")

    def test_reject_post_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        # Set to approved first (with caption)
        import asyncio
        async def set_approved():
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute("UPDATE posts SET caption_primary = 'My Caption', status = 'approved' WHERE id = ?", (self.post_id,))
                await db.commit()
        asyncio.run(set_approved())

        response = self.client.post(f"/posts/{self.post_id}/reject", json={"notes": "reverted"}, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "draft")

    def test_edit_post_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        import asyncio
        async def set_approved():
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute("UPDATE posts SET caption_primary = 'Initial Caption', status = 'approved' WHERE id = ?", (self.post_id,))
                await db.commit()
        asyncio.run(set_approved())

        payload = {
            "caption_primary": "New Caption via API",
            "cta": "Click Here"
        }
        response = self.client.put(f"/posts/{self.post_id}/edit", json=payload, headers=headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["caption_primary"], "New Caption via API")
        self.assertEqual(data["cta"], "Click Here")
        # Edit of approved post should revert status back to draft
        self.assertEqual(data["status"], "draft")

        # Verify edit history logged
        response = self.client.get(f"/posts/{self.post_id}/history", headers=headers)
        self.assertEqual(response.status_code, 200)
        history = response.json()
        self.assertEqual(len(history["caption_edits"]), 1)
        self.assertEqual(history["caption_edits"][0]["original_caption"], "Initial Caption")
        self.assertEqual(history["caption_edits"][0]["edited_caption"], "New Caption via API")

    def test_request_changes_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        payload = {
            "changes_requested": "Fix typos please"
        }
        response = self.client.post(f"/posts/{self.post_id}/request-changes", json=payload, headers=headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["user_notes"], "Fix typos please")
        self.assertEqual(data["status"], "draft")

    def test_bulk_approve_api(self):
        headers = {"X-API-Key": "poc-key-2024"}
        
        # Approve without caption should fail
        payload = {
            "post_ids": [self.post_id]
        }
        response = self.client.post(f"/posts/{self.brand_id}/bulk-approve", json=payload, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["success_count"], 0)
        self.assertEqual(response.json()["failed_count"], 1)

        # Set caption
        import asyncio
        async def set_caption():
            async with aiosqlite.connect(get_db_path()) as db:
                await db.execute("UPDATE posts SET caption_primary = 'My Caption' WHERE id = ?", (self.post_id,))
                await db.commit()
        asyncio.run(set_caption())

        response = self.client.post(f"/posts/{self.brand_id}/bulk-approve", json=payload, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["success_count"], 1)
        self.assertEqual(response.json()["failed_count"], 0)

class TestCampaignManagement(unittest.IsolatedAsyncioTestCase):
    """Test Campaign Management and Agency Pivot Features."""
    
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_campaigns_api.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_campaigns_api.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    @patch("services.ai_service.AIService.generate")
    def test_create_account_manager(self, mock_gen):
        mock_gen.return_value = "summary"
        headers = {"X-API-Key": "poc-key-2024"}
        payload = {"name": "Alice Agency", "email": "alice@agency.local", "role": "account_manager"}
        response = self.client.post("/account-managers", json=payload, headers=headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["name"], "Alice Agency")

    @patch("services.ai_service.AIService.generate_json")
    @patch("services.ai_service.AIService.generate")
    def test_client_meta_lifecycle(self, mock_gen, mock_gen_json):
        mock_gen.return_value = "summary"
        mock_gen_json.return_value = {"recommended_pillars": []}
        headers = {"X-API-Key": "poc-key-2024"}
        
        # Create brand
        brand_payload = {
            "name": "Test Brand CM", 
            "industry": "Retail", 
            "city": "Pune", 
            "state": "MH"
        }
        res = self.client.post("/brands", json=brand_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        brand_id = res.json()["id"]

        # POST /clients/{brand_id}/meta
        meta_payload = {"client_approval_required": False, "retainer_type": "project_based"}
        res = self.client.post(f"/clients/{brand_id}/meta", json=meta_payload, headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["client_approval_required"])

        # GET /clients
        res = self.client.get("/clients", headers=headers)
        self.assertEqual(res.status_code, 200)
        clients = res.json()
        self.assertTrue(len(clients) > 0)
        my_client = next(c for c in clients if c["brand_id"] == brand_id)
        self.assertEqual(my_client["client_status"], "active")

    @patch("services.ai_service.AIService.generate_json")
    @patch("services.ai_service.AIService.generate")
    def test_campaign_lifecycle(self, mock_gen, mock_gen_json):
        mock_gen.return_value = "summary"
        mock_gen_json.return_value = {"recommended_pillars": []}
        headers = {"X-API-Key": "poc-key-2024"}
        
        # Create brand
        res = self.client.post("/brands", json={
            "name": "C Brand", 
            "industry": "A", 
            "city": "B", 
            "state": "C"
        }, headers=headers)
        self.assertEqual(res.status_code, 201)
        brand_id = res.json()["id"]

        # Create campaign
        camp_payload = {
            "brand_id": brand_id,
            "name": "Summer Blast",
            "campaign_type": "always_on",
            "start_date": "2026-06-01",
            "end_date": "2026-08-31",
            "goals": ["awareness"]
        }
        res = self.client.post("/campaigns", json=camp_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        camp_id = res.json()["id"]
        
        # GET /campaigns/active
        res = self.client.get("/campaigns/active", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(any(c["id"] == camp_id for c in res.json()))
        
        # GET /campaigns/client/{brand_id}
        res = self.client.get(f"/campaigns/client/{brand_id}", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(any(c["id"] == camp_id for c in res.json()))

class TestCampaignAwareCalendar(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_campaign_cal.db"
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test_campaign_cal.db"
        await init_db()
        self.db = await aiosqlite.connect(get_db_path())
        self.db.row_factory = aiosqlite.Row
        from fastapi.testclient import TestClient
        self.client = TestClient(app)
        
    async def asyncTearDown(self):
        await self.db.close()
        path = get_db_path()
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    @patch("services.ai_service.AIService.generate_json_array")
    @patch("services.ai_service.AIService.generate_json")
    @patch("services.ai_service.AIService.generate")
    def test_campaign_aware_generation(self, mock_gen, mock_gen_json, mock_gen_array):
        mock_gen.return_value = "summary"
        mock_gen_json.return_value = {"recommended_pillars": []}
        
        # Valid JSON array response for posts
        mock_gen_array.return_value = [
            {
                "date": "2026-06-15",
                "day_of_week": "Monday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Community",
                "content_idea": "Test idea",
                "hook_suggestion": "Test hook",
                "visual_direction": "Test visual",
                "occasion_tie_in": None,
                "priority": "medium",
                "estimated_engagement": "medium",
                "suggested_posting_time": "09:00"
            }
        ]
        
        headers = {"X-API-Key": "poc-key-2024"}
        
        # 1. Create Brand
        res = self.client.post("/brands", json={
            "name": "CC Test", 
            "industry": "Agency", 
            "city": "Ahmedabad", 
            "state": "Gujarat",
            "posting_frequency": {"Instagram": 3}
        }, headers=headers)
        self.assertEqual(res.status_code, 201)
        brand_id = res.json()["id"]

        # 2. Create always_on campaign
        camp_payload = {
            "brand_id": brand_id,
            "name": "CC Always On",
            "campaign_type": "always_on",
            "start_date": "2026-06-01"
        }
        res = self.client.post("/campaigns", json=camp_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        always_on_id = res.json()["id"]
        
        # Generate calendar
        cal_payload = {"brand_id": brand_id, "month": 6, "year": 2026}
        res = self.client.post("/calendar/generate", json=cal_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        cal_data = res.json()
        self.assertEqual(cal_data["campaign_id"], always_on_id)
        self.assertEqual(cal_data["campaign_type"], "always_on")
        self.assertEqual(cal_data["campaign_name"], "CC Always On")
        
        # Test GET /calendar/campaign/{campaign_id}
        res = self.client.get(f"/calendar/campaign/{always_on_id}", headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(len(res.json()) > 0)
        self.assertEqual(res.json()[0]["id"], cal_data["id"])

        # 3. Create festival campaign with intensity override
        fest_payload = {
            "brand_id": brand_id,
            "name": "Diwali Push",
            "campaign_type": "festival",
            "start_date": "2026-10-20",
            "end_date": "2026-10-30",
            "intensity_override": {"Instagram": 10, "LinkedIn": 5}
        }
        res = self.client.post("/campaigns", json=fest_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        fest_id = res.json()["id"]
        
        # Mock array so validation passes for generated posts
        mock_gen_array.return_value = [
            {
                "date": "2026-10-25",
                "day_of_week": "Sunday",
                "platform": "Instagram",
                "post_type": "carousel",
                "content_pillar": "Community",
                "content_idea": "Diwali post",
                "hook_suggestion": "Happy Diwali",
                "visual_direction": "Lights",
                "occasion_tie_in": "Diwali",
                "priority": "high",
                "estimated_engagement": "high",
                "suggested_posting_time": "18:00"
            }
        ] * 15 # 10 + 5 posts

        res = self.client.post("/calendar/generate", json={"campaign_id": fest_id, "month": 10, "year": 2026}, headers=headers)
        self.assertEqual(res.status_code, 201)
        fest_cal = res.json()
        self.assertEqual(fest_cal["total_posts"], 15)
        
        # Inspect prompt for festival guidance
        call_args = mock_gen_array.call_args[0][0]
        self.assertIn("FESTIVAL CAMPAIGN tied to specific occasions", call_args)

        # 4. Create product_launch campaign
        launch_payload = {
            "brand_id": brand_id,
            "name": "New App Launch",
            "campaign_type": "product_launch",
            "start_date": "2026-11-01",
            "end_date": "2026-11-30"
        }
        res = self.client.post("/campaigns", json=launch_payload, headers=headers)
        self.assertEqual(res.status_code, 201)
        launch_id = res.json()["id"]
        
        # Mock valid array again to avoid ValueError on empty response
        mock_gen_array.return_value = [
            {
                "date": "2026-11-15",
                "day_of_week": "Sunday",
                "platform": "Instagram",
                "post_type": "static",
                "content_pillar": "Community",
                "content_idea": "App launch",
                "hook_suggestion": "Get the app",
                "visual_direction": "App screenshot",
                "occasion_tie_in": None,
                "priority": "high",
                "estimated_engagement": "high",
                "suggested_posting_time": "12:00"
            }
        ] * 12 # some number
        
        res = self.client.post("/calendar/generate", json={"campaign_id": launch_id, "month": 11, "year": 2026}, headers=headers)
        self.assertEqual(res.status_code, 201)
        
        call_args = mock_gen_array.call_args[0][0]
        self.assertIn("TEASE (first third", call_args)
        
        # 5. Out of bounds date range test
        res = self.client.post("/calendar/generate", json={"campaign_id": launch_id, "month": 12, "year": 2026}, headers=headers)
        self.assertEqual(res.status_code, 400)
        self.assertIn("is not active during", res.json()["detail"])

if __name__ == "__main__":
    unittest.main()
