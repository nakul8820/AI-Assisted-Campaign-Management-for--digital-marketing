import asyncio
import json
import aiosqlite
import logging
from services.ai_service import AIService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = "scheduler.db"

PROMPT_TEMPLATE = """You are an expert social media strategist. Analyze the given festival and classify its relevance for each of the following 9 target industries:
- Retail
- Food & Beverage
- Software & Tech
- Apparel & Fashion
- Health & Wellness
- Jewelry
- Finance & Real Estate
- Entertainment
- Professional Services

FESTIVAL NAME: {name}

CRITICAL RULES:
1. Generic/Universal Events: If the event is universally relevant and ANY industry could easily make a high-quality post about it (e.g., Independence Day, New Year, Birthday of Sardar Patel), you MUST include the exact string "ALL" in the `high` array.
2. Niche Events: If it's a niche event (e.g., 'National Pizza Day'), put 'Food & Beverage' in `high`, and put unrelated industries in `low`.
3. Strict Vocabulary: Do NOT hallucinate industry names. You may only use the 9 exact strings listed above, plus the word "ALL".

Return EXACTLY a JSON object with this structure:
{{
  "high": ["..."],
  "medium": ["..."],
  "low": ["..."]
}}"""

async def process_batch(db, festivals, ai_service):
    for f in festivals:
        fest_id = f["id"]
        name = f["name"]
        
        prompt = PROMPT_TEMPLATE.format(name=name)
        try:
            result = await ai_service.generate_json(prompt)
            
            high = result.get("high", [])
            medium = result.get("medium", [])
            low = result.get("low", [])
            
            # Update database
            await db.execute(
                """
                UPDATE festivals 
                SET industries_high = ?, industries_medium = ?, industries_low = ?
                WHERE id = ?
                """,
                (json.dumps(high), json.dumps(medium), json.dumps(low), fest_id)
            )
            await db.commit()
            logger.info(f"Processed: {name} -> High: {high}")
        except Exception as e:
            logger.error(f"Error processing {name}: {e}")
        
        # Rate limit delay
        await asyncio.sleep(1.5)

async def main():
    ai_service = AIService()
    
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        
        async with db.execute("SELECT id, name FROM festivals") as cursor:
            festivals = await cursor.fetchall()
            
        logger.info(f"Found {len(festivals)} festivals to reclassify.")
        
        # Process in chunks of 1 to safely respect Groq rate limits (1.5s delay inside)
        await process_batch(db, festivals, ai_service)
            
    logger.info("Finished reclassifying festivals.")

if __name__ == "__main__":
    asyncio.run(main())
