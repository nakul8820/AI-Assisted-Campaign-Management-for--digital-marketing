import asyncio
import aiosqlite
import json

DB_PATH = "scheduler.db"

fixes = [
    # Rate limit failures
    ("ad676cb4-4f73-4aed-94fe-0730fdb00280", ["Health & Wellness", "Software & Tech"]),
    ("46449903-b853-4d41-9cee-83a8a4dce0e3", ["Health & Wellness", "Software & Tech"]),
    ("ff009f5a-eb29-4237-a5aa-318481433787", ["Software & Tech", "Professional Services"]),
    ("1f053881-90e2-489e-9121-53a24c97d591", ["Software & Tech", "Professional Services"]),
    ("f1a4f112-2bb2-4424-bf6f-faa2c293f13b", ["Professional Services"]),
    
    # LLM Hallucinations
    ("3e69ef96-e8fc-4c28-b8b4-eb7556cab717", ["ALL", "Professional Services"]),
    ("bd6d89f8-9326-4842-8842-fa722a2ebe51", ["ALL", "Professional Services"]),
    ("1380638b-fed5-4658-9f96-7cca752f2dc8", ["Retail", "Apparel & Fashion", "Software & Tech", "Professional Services"])
]

async def main():
    async with aiosqlite.connect(DB_PATH) as db:
        for fest_id, high_arr in fixes:
            await db.execute(
                "UPDATE festivals SET industries_high = ?, industries_medium = '[]', industries_low = '[]' WHERE id = ?",
                (json.dumps(high_arr), fest_id)
            )
        await db.commit()
        print(f"Fixed {len(fixes)} festivals.")

if __name__ == "__main__":
    asyncio.run(main())
