import asyncio
import os
from dotenv import load_dotenv
from apify_client import ApifyClientAsync

load_dotenv(".env")

async def main():
    client = ApifyClientAsync(os.getenv("APIFY_API_TOKEN"))
    run_input = {
        "directUrls": ["https://www.instagram.com/atul_bakery/"],
        "resultsType": "posts",
        "resultsLimit": 5
    }
    print("Calling actor...")
    run = await client.actor("apify/instagram-scraper").call(run_input=run_input)
    print("Actor finished.", run["defaultDatasetId"])
    dataset_client = client.dataset(run["defaultDatasetId"])
    list_page = await dataset_client.list_items()
    print(f"Items count: {len(list_page.items)}")
    if list_page.items:
        print(list_page.items[0].keys())

asyncio.run(main())
