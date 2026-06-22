import asyncio
import logging
import base64
import io
import requests
from typing import List, Dict, Any, Optional
from datetime import datetime
from PIL import Image
from apify_client import ApifyClientAsync
from google import genai
from google.genai import types

from config import settings
from database import get_db_path
import aiosqlite
from models.insight import LLMInsightResponse
from services.ai_service import AIService
from services.brand_service import BrandService

logger = logging.getLogger(__name__)

class ApifyScraperError(Exception):
    pass

class InstagramScraperService:
    def __init__(self):
        if not settings.APIFY_API_TOKEN:
            raise ApifyScraperError("APIFY_API_TOKEN is not set in .env")
        self.apify_client = ApifyClientAsync(settings.APIFY_API_TOKEN)
        
        self.ai_service = AIService()
        # Ensure we have a Vision capable client (Gemini)
        if not getattr(self.ai_service, 'vision_client', None):
            raise ApifyScraperError("GEMINI_API_KEY is required for the Vision Map phase.")
        self.vision_client = self.ai_service.vision_client

    async def scrape_posts(self, username: str, scrape_days: Optional[int] = None, oldest_post_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Scrape the latest posts for a given Instagram username based on days or date."""
        logger.info(f"Starting Apify scrape for {username}")
        
        # Calculate oldestPostDate if scrape_days is provided
        from datetime import datetime, timedelta
        
        target_date = None
        if oldest_post_date:
            target_date = oldest_post_date
        elif scrape_days:
            target_date = (datetime.now() - timedelta(days=scrape_days)).strftime("%Y-%m-%d")
            
        run_input = {
            "directUrls": [f"https://www.instagram.com/{username}/"],
            "resultsType": "posts"
        }
        
        if target_date:
            # Apify actors sometimes ignore date limits, so we calculate a safe limit
            # Assuming max 1-2 posts per day on average, plus a buffer
            safe_limit = 40
            if scrape_days:
                safe_limit = max(40, scrape_days * 2)
            run_input["resultsLimit"] = safe_limit
            # We still pass oldestPostDate just in case the actor supports it
            run_input["oldestPostDate"] = target_date
        else:
            run_input["resultsLimit"] = 40 # fallback
        
        # We use apify/instagram-scraper
        run = await self.apify_client.actor("apify/instagram-scraper").call(run_input=run_input)
        
        dataset_id = run["defaultDatasetId"]
        items = []
        # Fetch items from dataset
        dataset_client = self.apify_client.dataset(dataset_id)
        list_page = await dataset_client.list_items()
        
        for item in list_page.items:
            timestamp_str = item.get("timestamp")
            
            # Manually enforce date filter locally to be absolutely certain
            if target_date and timestamp_str:
                # Compare YYYY-MM-DD
                post_date = timestamp_str[:10]
                if post_date < target_date:
                    continue
                    
            # We care about timestamp, caption, likes, comments, and image URL (displayUrl)
            items.append({
                "id": item.get("id"),
                "timestamp": timestamp_str,
                "caption": item.get("caption", ""),
                "likes": item.get("likesCount", 0),
                "comments": item.get("commentsCount", 0),
                "display_url": item.get("displayUrl")
            })
            
        logger.info(f"Filtered to {len(items)} posts from {username}")
        return items

    def _download_images(self, image_urls: List[str]):
        """Download images and return a list of PIL Image objects."""
        images = []
        for url in image_urls:
            if not url:
                continue
            try:
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    img = Image.open(io.BytesIO(response.content)).convert("RGB")
                    # Resize to a reasonable square to save memory
                    img = img.resize((400, 400))
                    images.append(img)
            except Exception as e:
                logger.warning(f"Failed to fetch image {url}: {e}")
        return images

    def _create_collage_base64(self, images) -> str:
        """Stitch PIL images into a single grid collage, return base64."""

        if not images:
            return ""

        import math
        # Create a grid collage
        cols = 5 # max 5 columns
        rows = math.ceil(len(images) / cols)
        
        img_width = 400
        img_height = 400
        
        total_width = cols * img_width
        total_height = rows * img_height
        
        collage = Image.new('RGB', (total_width, total_height), (255, 255, 255))
        
        for idx, img in enumerate(images):
            col = idx % cols
            row = idx // cols
            collage.paste(img, (col * img_width, row * img_height))
            
        buffer = io.BytesIO()
        collage.save(buffer, format="JPEG", quality=85)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')

    async def _analyze_chunk_vision(self, chunk: List[Dict[str, Any]], month_label: str) -> str:
        """Map Phase: Analyze a single chunk of posts using Gemini Vision."""
        if not chunk:
            return f"{month_label}: No posts found."

        # Sort chunk by engagement (likes + comments) and pick top 15
        sorted_chunk = sorted(chunk, key=lambda x: x["likes"] + x["comments"], reverse=True)
        top_posts = sorted_chunk[:15]
        
        image_urls = [p["display_url"] for p in top_posts if p.get("display_url")]
        captions = [p["caption"] for p in top_posts if p.get("caption")]
        
        # Download images
        images = self._download_images(image_urls)
        logger.info(f"[{month_label}] Successfully downloaded {len(images)} images out of {len(image_urls)} top posts.")
        
        # Create collage (for DB storage)
        collage_b64 = self._create_collage_base64(images)
        
        prompt = (
            f"Here are the top {len(top_posts)} posts from {month_label}. "
            f"Captions: {' | '.join(captions)}. "
            "Analyze the visual composition, specific color palettes, and text-on-image styles in the attached individual images. "
            "Pay special attention to the dominant color palette and font colors, especially if there is a consistent theme across the images. "
            "Output a short summary of the visual and thematic trends that drove engagement this month. "
            "CRITICAL: You MUST explicitly list the EXACT Hex color codes (e.g., #FFFFFF, #FF5733) for both the dominant brand colors and the font colors used in the images."
        )

        import asyncio
        for attempt in range(3):
            try:
                # For Gemini with genai SDK, we pass Base64 directly using types.Part
                contents = [prompt]
                
                logger.info(f"[{month_label}] Preparing to send {len(images)} separate images to Gemini Vision...")
                
                # Append each image individually to Gemini
                for img in images:
                    buffer = io.BytesIO()
                    img.save(buffer, format="JPEG", quality=85)
                    img_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
                    contents.append(
                        types.Part.from_bytes(
                            data=base64.b64decode(img_b64),
                            mime_type="image/jpeg"
                        )
                    )

                # Use async generate content
                response = await self.vision_client.aio.models.generate_content(
                    model='gemini-2.5-flash',
                    contents=contents,
                )
                logger.info(f"[{month_label}] Received successful response from Gemini Vision.")
                return f"[{month_label}] Trends: {response.text}", collage_b64
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    logger.warning(f"Rate limit hit for vision analysis of {month_label}. Retrying in 20s... (Attempt {attempt+1}/3)")
                    await asyncio.sleep(20)
                    continue
                logger.error(f"Vision analysis failed for {month_label}: {e}")
                break
                
        return f"[{month_label}] Analysis failed.", collage_b64

    async def run_map_phase(self, posts: List[Dict[str, Any]]) -> List[str]:
        """Divide posts into 4 chronological chunks and analyze them in parallel."""
        # Sort posts oldest to newest
        posts.sort(key=lambda x: x.get("timestamp", ""))
        
        if not posts:
            return []

        # Split into 4 chunks
        chunk_size = max(1, len(posts) // 4)
        chunks = [posts[i:i + chunk_size] for i in range(0, len(posts), chunk_size)][:4]
        
        logger.info(f"Divided {len(posts)} posts into {len(chunks)} chunks for parallel Vision Map Phase.")
        
        tasks = []
        for i, chunk in enumerate(chunks):
            month_label = f"Chunk {i+1}"
            tasks.append(self._analyze_chunk_vision(chunk, month_label))
            
        # Run vision analysis in parallel
        results = await asyncio.gather(*tasks)
        monthly_summaries = [res[0] for res in results]
        collages = [res[1] for res in results if res[1]]
        return monthly_summaries, collages

    async def run_reduce_phase(self, brand_id: str, monthly_summaries: List[str]) -> Dict[str, Any]:
        """Reduce Phase: Synthesize the monthly summaries into structured JSON."""
        db_path = get_db_path()
        brand = None
        async with aiosqlite.connect(db_path) as db:
            db.row_factory = aiosqlite.Row
            service = BrandService(db)
            brand_model = await service.get_brand(brand_id)
            brand = brand_model.model_dump()
            
        if not brand:
            raise ValueError(f"Brand {brand_id} not found")
            
        enrolling_data = (
            f"Industry: {brand['industry']}\n"
            f"Target Audience: {brand['audience_age_range']}, {brand['audience_gender_skew']}, {brand['audience_income_level']}\n"
            f"Ideal Customer: {brand['audience_ideal_customer']}\n"
            f"Content Pillars: {brand['content_pillars']}\n"
            f"Competitors: {brand['competitors_handles']}"
        )
        
        summaries_text = "\n\n".join(monthly_summaries)
        
        prompt = f"""
        You are an expert Instagram Brand Analyst. 
        Here is the client's original enrolling data (goals and target audience):
        {enrolling_data}
        
        Here are 4 monthly trend summaries showing what actually worked over the last 4 months:
        {summaries_text}
        
        Synthesize these trends. Analyze how the strategy evolved month-by-month. 
        Provide a final set of guiding principles on how to blend their brand identity with these successful strategies.
        
        You MUST output your response as a strictly formatted JSON object matching this exact schema:
        {{
          "visual_style": "A detailed description of the brand's visual aesthetics (colors, composition, subjects)",
          "text_tone": "The exact tone of voice used in successful captions",
          "successful_campaign_themes": "The topics/campaigns that resonated most",
          "top_hashtags": "The best performing hashtags as a comma separated string",
          "optimal_times": "The best posting windows based on the data",
          "guiding_principles": "Overall strategic advice"
        }}
        """
        
        # Use existing ai_service to generate JSON (this will use Groq or Gemini depending on config)
        result_json = await self.ai_service.generate_json(prompt)
        
        return result_json
        
    async def _save_insights(self, brand_id: str, insights: Dict[str, Any]):
        db_path = get_db_path()
        import uuid
        insight_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        query = """
            INSERT INTO client_insights (
                id, brand_id, visual_style, text_tone, successful_campaign_themes,
                top_hashtags, optimal_times, guiding_principles, posts_scraped_count, collages, last_scraped_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO NOTHING
        """
        
        # Note: In a real scenario, we might UPSERT based on brand_id, but here we just insert a new record
        # Let's change it to UPSERT based on brand_id by doing a delete first, or just insert new ones and get latest.
        # Simple UPSERT for sqlite if we had unique constraint on brand_id.
        # Let's just delete old insights for this brand and insert new.
        import json
        async with aiosqlite.connect(db_path) as db:
            await db.execute("DELETE FROM client_insights WHERE brand_id = ?", (brand_id,))
            await db.execute(query, (
                insight_id,
                brand_id,
                insights.get("visual_style"),
                insights.get("text_tone"),
                insights.get("successful_campaign_themes"),
                insights.get("top_hashtags"),
                insights.get("optimal_times"),
                insights.get("guiding_principles"),
                insights.get("posts_scraped_count", 0),
                json.dumps(insights.get("collages", [])),
                now, now, now
            ))
            await db.commit()

    async def analyze_brand_instagram(self, brand_id: str, instagram_username: str, scrape_days: Optional[int] = None, oldest_post_date: Optional[str] = None) -> Dict[str, Any]:
        """Main orchestrator function for the Two-Phase process."""
        # 1. Scrape
        posts = await self.scrape_posts(instagram_username, scrape_days, oldest_post_date)
        posts_count = len(posts)
        
        # 2. Map Phase
        monthly_summaries, collages = await self.run_map_phase(posts)
        
        # 3. Reduce Phase
        final_insights = await self.run_reduce_phase(brand_id, monthly_summaries)
        
        # Add the scraped count so we can save and return it
        final_insights["posts_scraped_count"] = posts_count
        final_insights["collages"] = collages
        
        # Save to DB
        await self._save_insights(brand_id, final_insights)
        
        return final_insights
