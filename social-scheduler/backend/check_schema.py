import asyncio
import os
from dotenv import load_dotenv
from apify_client import ApifyClientAsync

load_dotenv(".env")

async def main():
    client = ApifyClientAsync(os.getenv("APIFY_API_TOKEN"))
    actor = await client.actor("apify/instagram-scraper").get()
    print("Actor definition fetched.")

asyncio.run(main())
