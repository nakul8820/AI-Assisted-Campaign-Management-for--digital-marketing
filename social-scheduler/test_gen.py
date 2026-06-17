import asyncio
import aiosqlite
import sys
import os

sys.path.append(os.path.join(os.getcwd(), "backend"))

from services.calendar_service import CalendarService
from models.calendar import CalendarGenerateRequest

async def main():
    payload = CalendarGenerateRequest(
        brand_id="ba392874-e9c0-42c5-b471-c770690a69f8",
        month=8,
        year=2026,
        target_dates=["2026-08-15"],
        platforms=["LinkedIn"],
        user_instructions="Focus entirely on this topic: Celebrate Independence Day"
    )
    async with aiosqlite.connect("backend/scheduler.db") as db:
        db.row_factory = aiosqlite.Row
        service = CalendarService(db)
        res = await service.generate_calendar(payload)
        print("Success:", res.id)

asyncio.run(main())
