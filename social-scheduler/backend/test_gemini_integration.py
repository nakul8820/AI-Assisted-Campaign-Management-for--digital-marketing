"""Live integration test for Google Gemini API services.

Performs genuine async calls to the Gemini 2.0 Flash model to verify configuration,
response formatting, and JSON parsing.
"""
import os
import asyncio
import logging
from dotenv import load_dotenv

# Setup Python logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Load variables
load_dotenv()

# Insert current dir into sys.path
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.gemini import GeminiService
from prompts.brand_prompts import get_brand_summary_prompt, get_industry_template_prompt

async def run_integration_tests():
    logger.info("Initializing live Gemini integration test...")
    
    # Instantiate service
    try:
        service = GeminiService()
    except Exception as e:
        logger.error("Failed to initialize Gemini service. Is GEMINI_API_KEY set? Error: %s", str(e))
        return
        
    # Test 1: Generate industry template defaults (JSON)
    logger.info("--- TEST 1: Generate Industry Template (JSON) ---")
    industry = "Specialty Coffee Shop"
    city = "Ahmedabad"
    state = "Gujarat"
    name = "Roast & Brew Cafe"
    
    prompt_template = get_industry_template_prompt(industry, city, state, name)
    try:
        template_res = await service.generate_json(prompt_template)
        logger.info("Successfully fetched template from Gemini!")
        logger.info("Recommended Pillars: %s", template_res.get("recommended_pillars"))
        logger.info("Voice Defaults: %s", template_res.get("voice_defaults"))
        logger.info("Suggested Adjectives: %s", template_res.get("suggested_adjectives"))
    except Exception as e:
        logger.error("Test 1 failed: %s", str(e), exc_info=True)
        return

    # Test 2: Generate brand summary briefing (Dense Paragraph)
    logger.info("--- TEST 2: Generate Brand Summary (Text Paragraph) ---")
    mock_brand_data = {
        "name": name,
        "industry": industry,
        "sub_industry": "Artisan Roastery",
        "city": city,
        "state": state,
        "size": "1-10 employees",
        "tagline": "Bringing global coffee culture to Ahmedabad.",
        "audience_ideal_customer": "Young professionals, remote developers, and coffee connoisseurs aged 20-35",
        "audience_primary_language": "English",
        "audience_secondary_language": "Gujarati",
        "voice_adjectives": ["warm", "passionate", "knowledgeable"],
        "voice_formality": 4,
        "voice_humor": 6,
        "voice_boldness": 5,
        "voice_emotionality": 5,
        "voice_phrases_always_use": "Freshly roasted in Ahmedabad, artisan pour-over, direct-trade beans",
        "voice_words_never_use": "best café, cheap coffee, energy drink",
        "content_pillars": "Brew guides, behind the beans, barista stories",
        "competitors_overused_topics": "generic morning motivational quotes, aesthetic cup photos without context",
        "competitors_differentiation": "We roast our own micro-lots on-site and offer brewing workshops."
    }
    
    prompt_summary = get_brand_summary_prompt(mock_brand_data)
    try:
        summary_res = await service.generate(prompt_summary)
        logger.info("Successfully generated brand summary paragraph!")
        logger.info("Summary Content (Length: %d characters):\n%s", len(summary_res), summary_res)
    except Exception as e:
        logger.error("Test 2 failed: %s", str(e), exc_info=True)
        return
        
    logger.info("All live integration tests passed successfully!")

if __name__ == "__main__":
    asyncio.run(run_integration_tests())
