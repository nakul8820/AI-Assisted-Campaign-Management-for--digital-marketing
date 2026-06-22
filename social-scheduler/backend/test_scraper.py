import asyncio
from config import settings
from services.instagram_scraper_service import InstagramScraperService
import logging

logging.basicConfig(level=logging.INFO)

async def main():
    service = InstagramScraperService()
    brand_id = "27566646-4748-4b3f-b0e6-2f73679cbd4a" # Atul Bakery
    instagram_username = "atulbakery" # or whatever the username is

    print("Analyzing...", brand_id, instagram_username)
    insights = await service.analyze_brand_instagram(brand_id, instagram_username)
    print("Insights:", insights)

if __name__ == "__main__":
    asyncio.run(main())
