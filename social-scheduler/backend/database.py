"""Database module for the Social Media Scheduler.

Handles async SQLite connection setup, table initialization, and JSON serialization helpers.
"""
import json
import logging
import uuid
import aiosqlite
from datetime import datetime
from typing import Any, Optional, AsyncGenerator, List, Union
from config import settings

logger = logging.getLogger(__name__)

# Set of columns in the database that store JSON data
JSON_FIELDS = {
    "audience_languages",
    "voice_adjectives",
    "voice_words_never_use",
    "voice_phrases_always_use",
    "content_pillars",
    "content_post_types",
    "content_cta_preferences",
    "content_topics_avoid",
    "posting_frequency",
    "competitors_handles",
    "industry_template",
    # Festival JSON columns
    "states_primary",
    "states_secondary",
    "industries_high",
    "industries_medium",
    "industries_low",
    "recommended_angles",
    "hooks",
    "avoid",
    # Post JSON columns
    "hashtags_tier1",
    "hashtags_tier2",
    "hashtags_tier3",
    "engagement_score"
}

def to_json(val: Any) -> Optional[str]:
    """Serialize a Python object (list or dict) to a JSON string.
    
    Args:
        val: The Python object to serialize.
        
    Returns:
        The JSON string representation, or None if input is None.
    """
    if val is None:
        return None
    return json.dumps(val)

def from_json(val: Optional[str]) -> Any:
    """Deserialize a JSON string to a Python object.
    
    Args:
        val: The JSON string to deserialize.
        
    Returns:
        The deserialized Python object, or the original value if it's not a JSON string.
    """
    if val is None:
        return None
    try:
        return json.loads(val)
    except (json.JSONDecodeError, TypeError):
        return val

def get_db_path() -> str:
    """Extract and return the filesystem path from the DATABASE_URL.
    
    Returns:
        A string representing the path to the SQLite file.
    """
    url = settings.DATABASE_URL
    if url.startswith("sqlite+aiosqlite:///"):
        return url.replace("sqlite+aiosqlite:///", "", 1)
    elif url.startswith("sqlite:///"):
        return url.replace("sqlite:///", "", 1)
    return url

async def migrate_calendars_table(db: aiosqlite.Connection) -> None:
    """Add campaign_id to calendars table if it doesn't exist."""
    async with db.execute("PRAGMA table_info(calendars)") as cursor:
        columns = await cursor.fetchall()
        # PRAGMA table_info returns tuples: (cid, name, type, notnull, dflt_value, pk)
        column_names = [col[1] for col in columns]
        
    if "campaign_id" not in column_names:
        logger.info("Adding campaign_id column to calendars table.")
        await db.execute("ALTER TABLE calendars ADD COLUMN campaign_id TEXT REFERENCES campaigns(id)")
        await db.commit()

async def init_db() -> None:
    """Initialize the database by creating all required tables."""
    db_path = get_db_path()
    logger.info("Initializing database at %s", db_path)
    async with aiosqlite.connect(db_path) as db:
        # Create brands table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS brands (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                industry TEXT NOT NULL,
                sub_industry TEXT,
                city TEXT NOT NULL,
                state TEXT NOT NULL,
                website TEXT,
                size TEXT,
                description TEXT,
                tagline TEXT,
                audience_age_range TEXT,
                audience_gender_skew TEXT,
                audience_income_level TEXT,
                audience_languages TEXT,
                audience_primary_language TEXT,
                audience_secondary_language TEXT,
                audience_location_scope TEXT,
                audience_ideal_customer TEXT,
                voice_formality INTEGER DEFAULT 5,
                voice_humor INTEGER DEFAULT 5,
                voice_boldness INTEGER DEFAULT 5,
                voice_emotionality INTEGER DEFAULT 5,
                voice_educational_entertaining INTEGER DEFAULT 5,
                voice_local_aspirational INTEGER DEFAULT 5,
                voice_adjectives TEXT,
                voice_words_never_use TEXT,
                voice_phrases_always_use TEXT,
                content_pillars TEXT,
                content_post_types TEXT,
                content_cta_preferences TEXT,
                content_topics_avoid TEXT,
                posting_frequency TEXT,
                competitors_handles TEXT,
                competitors_differentiation TEXT,
                competitors_overused_topics TEXT,
                performance_best_pillar TEXT,
                performance_best_day TEXT,
                performance_best_time TEXT,
                performance_best_language TEXT,
                performance_best_post_type TEXT,
                performance_avg_engagement REAL DEFAULT 0,
                performance_edits_pattern TEXT,
                brand_summary TEXT,
                industry_template TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create festivals table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS festivals (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                name_hindi TEXT,
                name_gujarati TEXT,
                name_tamil TEXT,
                name_marathi TEXT,
                name_bengali TEXT,
                date_type TEXT NOT NULL,
                fixed_month INTEGER,
                fixed_day INTEGER,
                lunar_description TEXT,
                states_primary TEXT,
                states_secondary TEXT,
                industries_high TEXT,
                industries_medium TEXT,
                industries_low TEXT,
                tone TEXT,
                recommended_angles TEXT,
                hooks TEXT,
                avoid TEXT,
                is_national INTEGER DEFAULT 0,
                is_shopping_occasion INTEGER DEFAULT 0,
                is_gifting_occasion INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create calendars table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS calendars (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                status TEXT DEFAULT 'generating',
                total_posts INTEGER DEFAULT 0,
                generated_at TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id)
            )
        """)
        
        # Create posts table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id TEXT PRIMARY KEY,
                calendar_id TEXT NOT NULL,
                brand_id TEXT NOT NULL,
                scheduled_date DATE NOT NULL,
                scheduled_time TIME,
                day_of_week TEXT,
                platform TEXT NOT NULL,
                post_type TEXT NOT NULL,
                content_pillar TEXT,
                content_idea TEXT,
                hook_suggestion TEXT,
                visual_direction TEXT,
                occasion_tie_in TEXT,
                priority TEXT DEFAULT 'medium',
                estimated_engagement TEXT DEFAULT 'medium',
                caption_primary TEXT,
                caption_secondary TEXT,
                hashtags_tier1 TEXT,
                hashtags_tier2 TEXT,
                hashtags_tier3 TEXT,
                cta TEXT,
                character_count INTEGER,
                engagement_score TEXT,
                improvement_tip TEXT,
                status TEXT DEFAULT 'draft',
                edit_count INTEGER DEFAULT 0,
                original_caption TEXT,
                user_notes TEXT,
                published_at TIMESTAMP,
                actual_likes INTEGER DEFAULT 0,
                actual_comments INTEGER DEFAULT 0,
                actual_shares INTEGER DEFAULT 0,
                actual_reach INTEGER DEFAULT 0,
                actual_engagement_rate REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                context_id TEXT,
                campaign_id TEXT,
                FOREIGN KEY (calendar_id) REFERENCES calendars(id),
                FOREIGN KEY (context_id) REFERENCES brand_monthly_contexts(id),
                FOREIGN KEY (campaign_id) REFERENCES campaign_briefs(id)
            )
        """)
        
        # Create post_edits table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS post_edits (
                id TEXT PRIMARY KEY,
                post_id TEXT NOT NULL,
                brand_id TEXT NOT NULL,
                original_caption TEXT,
                edited_caption TEXT,
                original_length INTEGER,
                edited_length INTEGER,
                length_change INTEGER,
                platform TEXT,
                edit_instruction TEXT,
                edit_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (post_id) REFERENCES posts(id)
            )
        """)

        # Create approval_actions table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS approval_actions (
                id TEXT PRIMARY KEY,
                post_id TEXT NOT NULL,
                brand_id TEXT NOT NULL,
                action TEXT NOT NULL,
                previous_status TEXT,
                new_status TEXT,
                notes TEXT,
                actioned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (post_id) REFERENCES posts(id)
            )
        """)
        
        # Create brand_monthly_contexts table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS brand_monthly_contexts (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                sequence_number INTEGER DEFAULT 1,
                highlights TEXT,
                campaign_name TEXT,
                campaign_description TEXT,
                max_posts_about_this INTEGER DEFAULT 2,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id)
            )
        """)

        # Create brand_monthly_context_history table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS brand_monthly_context_history (
                id TEXT PRIMARY KEY,
                context_id TEXT NOT NULL,
                brand_id TEXT NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                highlights_snapshot TEXT,
                campaign_name_snapshot TEXT,
                campaign_description_snapshot TEXT,
                max_posts_about_this_snapshot INTEGER,
                note TEXT,
                saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (context_id) REFERENCES brand_monthly_contexts(id)
            )
        """)

        # Create brand_key_dates table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS brand_key_dates (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                date_type TEXT NOT NULL,
                month INTEGER NOT NULL,
                day INTEGER NOT NULL,
                year INTEGER,
                founding_year INTEGER,
                importance TEXT DEFAULT 'medium',
                auto_schedule INTEGER DEFAULT 0,
                post_type_hint TEXT,
                content_angle TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id)
            )
        """)

        # Create campaign_briefs table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS campaign_briefs (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                name TEXT NOT NULL,
                launch_date DATE NOT NULL,
                duration_days INTEGER DEFAULT 14,
                objective_description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id)
            )
        """)

        # Create account_managers table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS account_managers (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT,
                role TEXT DEFAULT 'account_manager',
                is_active INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create client_meta table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS client_meta (
                brand_id TEXT PRIMARY KEY,
                client_status TEXT DEFAULT 'active',
                account_manager_id TEXT,
                contract_start_date DATE,
                contract_end_date DATE,
                retainer_type TEXT DEFAULT 'always_on',
                primary_contact_name TEXT,
                primary_contact_email TEXT,
                primary_contact_phone TEXT,
                client_approval_required INTEGER DEFAULT 1,
                internal_notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id),
                FOREIGN KEY (account_manager_id) REFERENCES account_managers(id)
            )
        """)

        # Create campaigns table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS campaigns (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                name TEXT NOT NULL,
                campaign_type TEXT NOT NULL,
                goals TEXT,
                start_date DATE NOT NULL,
                end_date DATE,
                status TEXT DEFAULT 'active',
                intensity_override TEXT,
                tone_override TEXT,
                budget_context TEXT,
                client_approval_required INTEGER,
                created_by TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id),
                FOREIGN KEY (created_by) REFERENCES account_managers(id)
            )
        """)

        # Create client_insights table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS client_insights (
                id TEXT PRIMARY KEY,
                brand_id TEXT NOT NULL,
                visual_style TEXT,
                text_tone TEXT,
                successful_campaign_themes TEXT,
                top_hashtags TEXT,
                optimal_times TEXT,
                guiding_principles TEXT,
                last_scraped_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (brand_id) REFERENCES brands(id)
            )
        """)

        await db.commit()
        
        await migrate_calendars_table(db)

        logger.info("Database initialized successfully.")


async def get_db() -> AsyncGenerator[aiosqlite.Connection, None]:
    """Dependency generator that provides a database connection.
    
    Yields:
        An active aiosqlite Connection object with row_factory set to Row.
    """
    db_path = get_db_path()
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        yield db

async def update_post_caption(post_id: str, caption_data: dict) -> None:
    """Update caption-related fields on a post in the database.
    
    Args:
        post_id: The UUID of the post.
        caption_data: A dictionary containing the caption fields to update.
    """
    db_path = get_db_path()
    
    def ensure_json(val: Any) -> Optional[str]:
        if val is None:
            return None
        if isinstance(val, str):
            return val
        return to_json(val)
        
    query = """
        UPDATE posts
        SET caption_primary = :caption_primary,
            caption_secondary = :caption_secondary,
            hashtags_tier1 = :hashtags_tier1,
            hashtags_tier2 = :hashtags_tier2,
            hashtags_tier3 = :hashtags_tier3,
            cta = :cta,
            character_count = :character_count,
            engagement_score = :engagement_score,
            improvement_tip = :improvement_tip,
            updated_at = :updated_at,
            edit_count = :edit_count
        WHERE id = :post_id
    """
    params = {
        "caption_primary": caption_data.get("caption_primary"),
        "caption_secondary": caption_data.get("caption_secondary"),
        "hashtags_tier1": ensure_json(caption_data.get("hashtags_tier1")),
        "hashtags_tier2": ensure_json(caption_data.get("hashtags_tier2")),
        "hashtags_tier3": ensure_json(caption_data.get("hashtags_tier3")),
        "cta": caption_data.get("cta"),
        "character_count": caption_data.get("character_count"),
        "engagement_score": ensure_json(caption_data.get("engagement_score")),
        "improvement_tip": caption_data.get("improvement_tip"),
        "updated_at": caption_data.get("updated_at") or datetime.utcnow().isoformat(),
        "edit_count": caption_data.get("edit_count", 0),
        "post_id": post_id
    }
    
    async with aiosqlite.connect(db_path) as db:
        await db.execute(query, params)
        await db.commit()

def deserialize_post_row(row: aiosqlite.Row) -> dict:
    """Deserialize JSON columns of a post row dynamically."""
    p = dict(row)
    for col in JSON_FIELDS:
        if col in p:
            p[col] = from_json(p[col])
            if col.startswith("hashtags_") and p[col] is None:
                p[col] = []
    return p

async def get_posts_by_brand(
    brand_id: str, 
    status: Optional[str] = None,
    platform: Optional[str] = None,
    month: Optional[int] = None,
    year: Optional[int] = None
) -> List[dict]:
    """Query posts table with optional filters."""
    db_path = get_db_path()
    query = "SELECT * FROM posts WHERE brand_id = ?"
    params = [brand_id]
    if status:
        query += " AND status = ?"
        params.append(status)
    if platform:
        query += " AND platform = ?"
        params.append(platform)
    if month is not None and year is not None:
        query += " AND strftime('%Y', scheduled_date) = ? AND CAST(strftime('%m', scheduled_date) AS INTEGER) = ?"
        params.extend([str(year), month])
    elif month is not None:
        query += " AND CAST(strftime('%m', scheduled_date) AS INTEGER) = ?"
        params.append(month)
    elif year is not None:
        query += " AND strftime('%Y', scheduled_date) = ?"
        params.append(str(year))
        
    query += " ORDER BY scheduled_date ASC, scheduled_time ASC"
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
    return [deserialize_post_row(r) for r in rows]

async def get_posts_pending_approval(
    brand_id: str
) -> List[dict]:
    """Return all posts for brand where status = 'draft' and caption_primary IS NOT NULL."""
    db_path = get_db_path()
    query = """
        SELECT * FROM posts 
        WHERE brand_id = ? AND status = 'draft' AND caption_primary IS NOT NULL
        ORDER BY scheduled_date ASC, scheduled_time ASC
    """
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(query, (brand_id,)) as cursor:
            rows = await cursor.fetchall()
    return [deserialize_post_row(r) for r in rows]

async def get_post_with_calendar(
    post_id: str
) -> Optional[dict]:
    """JOIN posts with calendars on calendar_id."""
    db_path = get_db_path()
    query = """
        SELECT p.*, c.month, c.year, c.status as calendar_status, c.generated_at as calendar_generated_at
        FROM posts p
        INNER JOIN calendars c ON p.calendar_id = c.id
        WHERE p.id = ?
    """
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(query, (post_id,)) as cursor:
            row = await cursor.fetchone()
    if not row:
        return None
    return deserialize_post_row(row)

async def bulk_update_post_status(
    post_ids: List[str], 
    new_status: str
) -> int:
    """UPDATE posts SET status = new_status, updated_at = CURRENT_TIMESTAMP WHERE id IN (post_ids)."""
    if not post_ids:
        return 0
    db_path = get_db_path()
    placeholders = ",".join("?" for _ in post_ids)
    query = f"""
        UPDATE posts 
        SET status = ?, updated_at = ?
        WHERE id IN ({placeholders})
    """
    now = datetime.utcnow().isoformat()
    params = [new_status, now] + post_ids
    async with aiosqlite.connect(db_path) as db:
        async with db.execute(query, params) as cursor:
            count = cursor.rowcount
        await db.commit()
    return count

async def log_approval_action(
    post_id: str,
    brand_id: str,
    action: str,
    previous_status: str,
    new_status: str,
    notes: Optional[str] = None
) -> None:
    """Insert into approval_actions table."""
    db_path = get_db_path()
    action_id = str(uuid.uuid4())
    query = """
        INSERT INTO approval_actions (id, post_id, brand_id, action, previous_status, new_status, notes, actioned_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    now = datetime.utcnow().isoformat()
    async with aiosqlite.connect(db_path) as db:
        await db.execute(query, (action_id, post_id, brand_id, action, previous_status, new_status, notes, now))
        await db.commit()
