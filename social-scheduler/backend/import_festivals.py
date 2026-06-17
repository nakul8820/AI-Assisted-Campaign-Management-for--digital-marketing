import asyncio
import json
import uuid
import aiosqlite
import os

DB_PATH = "scheduler.db"
JSON_PATH = "../backend_1/data/rich_events.json"

async def import_festivals():
    print(f"Loading {JSON_PATH}...")
    try:
        with open(JSON_PATH, "r") as f:
            events = json.load(f)
    except Exception as e:
        print(f"Error reading JSON: {e}")
        return

    print(f"Connecting to {DB_PATH}...")
    async with aiosqlite.connect(DB_PATH) as db:
        # Delete existing events
        print("Clearing existing festivals table...")
        await db.execute("DELETE FROM festivals;")
        await db.commit()

        print(f"Importing {len(events)} events...")
        count = 0
        for event in events:
            # Parse date
            date_str = event.get("date")
            if not date_str or "-" not in date_str:
                continue
            
            parts = date_str.split("-")
            try:
                fixed_month = int(parts[0])
                fixed_day = int(parts[1])
            except ValueError:
                continue

            # Parse rel into industries
            rel = event.get("rel", {})
            industries_high = []
            industries_medium = []
            industries_low = []
            
            for ind, level in rel.items():
                if level == "high":
                    industries_high.append(ind)
                elif level == "medium":
                    industries_medium.append(ind)
                elif level == "low":
                    industries_low.append(ind)
                    
            # Parse notes into hooks
            notes = event.get("notes")
            hooks = [notes] if notes else []
            
            fest_id = str(uuid.uuid4())
            name = event.get("name", "Unknown Event")
            
            # Map standard festival properties
            is_national = 1 if "India" in name or "National" in name else 0
            
            query = """
                INSERT INTO festivals (
                    id, name, date_type, fixed_month, fixed_day,
                    industries_high, industries_medium, industries_low,
                    hooks, is_national, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            params = (
                fest_id,
                name,
                "fixed",
                fixed_month,
                fixed_day,
                json.dumps(industries_high),
                json.dumps(industries_medium),
                json.dumps(industries_low),
                json.dumps(hooks),
                is_national,
                1
            )
            
            await db.execute(query, params)
            count += 1
            
        await db.commit()
        print(f"Successfully imported {count} events into the database.")

if __name__ == "__main__":
    asyncio.run(import_festivals())
