import asyncio
import aiosqlite
from backend.services.festival_service import FestivalService

async def main():
    async with aiosqlite.connect("backend/scheduler.db") as db:
        service = FestivalService(db)
        fests = await service.get_festivals_for_month(2026, 8, "Fashion", "Gujarat")
        for f in fests:
            print(f["name"], f.get("fixed_month"), f["relevance_score"], 1 if f.get("fixed_month") == 8 else 0)

asyncio.run(main())
