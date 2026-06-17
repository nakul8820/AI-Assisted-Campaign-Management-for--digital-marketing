"""One-time idempotent migration script to migrate to campaigns layer."""
import os
import sys
import asyncio
import uuid
import aiosqlite
from datetime import datetime

# Ensure we can import from backend
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import init_db, get_db_path

async def migrate_to_campaigns():
    await init_db()
    db_path = get_db_path()
    
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        
        # 1. Create one default account_manager if table is empty
        async with db.execute("SELECT COUNT(*) as count FROM account_managers") as cursor:
            row = await cursor.fetchone()
            count = row["count"]
            
        am_id = None
        if count == 0:
            am_id = str(uuid.uuid4())
            now = datetime.utcnow().isoformat()
            await db.execute(
                "INSERT INTO account_managers (id, name, email, role, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (am_id, "Default Account Manager", "admin@agency.local", "admin", 1, now)
            )
            await db.commit()
            print(f"Created default account manager: {am_id}")
        else:
            async with db.execute("SELECT id FROM account_managers ORDER BY created_at ASC LIMIT 1") as cursor:
                row = await cursor.fetchone()
                am_id = row["id"]
            print(f"Account managers table already populated. Using ID: {am_id}")
            
        # 2. Iterate brands
        clients_migrated = 0
        default_campaigns_created = 0
        calendars_linked = 0
        
        cc_campaign_id = None
        cc_calendar_ids = []
        
        async with db.execute("SELECT id, name, created_at FROM brands") as cursor:
            brands = await cursor.fetchall()
            
        for brand in brands:
            brand_id = brand["id"]
            b_name = brand["name"]
            
            # Check client_meta
            async with db.execute("SELECT brand_id FROM client_meta WHERE brand_id = ?", (brand_id,)) as cursor:
                if not await cursor.fetchone():
                    now = datetime.utcnow().isoformat()
                    await db.execute(
                        """INSERT INTO client_meta (
                            brand_id, client_status, account_manager_id, retainer_type, client_approval_required, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (brand_id, 'active', am_id, 'always_on', 1, now, now)
                    )
                    clients_migrated += 1
                    
            # Check always_on campaign
            async with db.execute("SELECT id FROM campaigns WHERE brand_id = ? AND campaign_type = 'always_on'", (brand_id,)) as cursor:
                camp_row = await cursor.fetchone()
                camp_id = None
                if not camp_row:
                    camp_id = str(uuid.uuid4())
                    now = datetime.utcnow().isoformat()
                    start_date = brand["created_at"]
                    if start_date:
                        if len(start_date) > 10:
                            start_date = start_date[:10]
                    else:
                        start_date = datetime.now().strftime("%Y-%m-%d")
                        
                    await db.execute(
                        """INSERT INTO campaigns (
                            id, brand_id, name, campaign_type, goals, start_date, end_date, status, created_by, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (camp_id, brand_id, f"{b_name} - Always-On Content", 'always_on', '["engagement","brand_awareness"]', start_date, None, 'active', am_id, now, now)
                    )
                    default_campaigns_created += 1
                else:
                    camp_id = camp_row["id"]
                    
            if b_name == "Communication Crafts":
                cc_campaign_id = camp_id
                
            # Update calendars
            async with db.execute("SELECT id FROM calendars WHERE brand_id = ? AND campaign_id IS NULL", (brand_id,)) as cursor:
                cals = await cursor.fetchall()
                for c in cals:
                    await db.execute("UPDATE calendars SET campaign_id = ? WHERE id = ?", (camp_id, c["id"]))
                    calendars_linked += 1
                    if b_name == "Communication Crafts":
                        cc_calendar_ids.append(c["id"])
                        
        await db.commit()
        
        async with db.execute("SELECT COUNT(*) as count FROM account_managers") as cursor:
            am_total = (await cursor.fetchone())["count"]
            
        print("\n=== MIGRATION SUMMARY ===")
        print(f"Account managers: {am_total} (created: 1 if empty)")
        print(f"Clients migrated: {clients_migrated}")
        print(f"Default campaigns created: {default_campaigns_created}")
        print(f"Calendars linked to campaigns: {calendars_linked}")
        print("=========================")
        
        if cc_campaign_id:
            print("\nCommunication Crafts demo brand info:")
            print(f"  Campaign ID: {cc_campaign_id}")
            print(f"  Linked Calendar IDs: {cc_calendar_ids}")

if __name__ == "__main__":
    asyncio.run(migrate_to_campaigns())
