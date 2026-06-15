import asyncio
import aiosqlite
from datetime import datetime, timedelta

async def rescue_posts():
    db_path = "scheduler.db"
    # Connect to the database
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        print("Connected to database.")

        # Find all posts between June 1st and June 11th 2026
        # Assuming the generated posts were for the year 2026 as per logs.
        cursor = await db.execute(
            "SELECT id, scheduled_date FROM posts WHERE scheduled_date >= '2026-06-01' AND scheduled_date <= '2026-06-11'"
        )
        posts = await cursor.fetchall()
        
        if not posts:
            print("No posts found in the date range (June 1 - June 11).")
            return
            
        print(f"Found {len(posts)} posts to shift to July.")
        
        # Shift them to July. If date is June X, make it July X+10 or something to spread them.
        # Simple shift: Add 30 days to each post date
        for post in posts:
            old_date_str = post["scheduled_date"]
            if "T" in old_date_str:
                date_part = old_date_str.split("T")[0]
            else:
                date_part = old_date_str
                
            old_date = datetime.strptime(date_part, "%Y-%m-%d").date()
            new_date = old_date + timedelta(days=35) # e.g. June 1 + 35 days = July 6
            
            # Ensure it stays in July (if it overflows to August, cap it)
            if new_date.month > 7:
                new_date = new_date.replace(month=7, day=28)
                
            new_date_str = new_date.isoformat()
            
            await db.execute(
                "UPDATE posts SET scheduled_date = ? WHERE id = ?",
                (new_date_str, post["id"])
            )
            print(f"Post {post['id']}: Shifted from {old_date_str} to {new_date_str}")
            
        await db.commit()
        print("Data rescue complete! All past June posts shifted to July.")

if __name__ == "__main__":
    asyncio.run(rescue_posts())
