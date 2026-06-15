import sqlite3

def run_migration():
    conn = sqlite3.connect('scheduler.db')
    cursor = conn.cursor()

    # Add context_id to posts
    try:
        cursor.execute("ALTER TABLE posts ADD COLUMN context_id TEXT")
        print("Added context_id to posts")
    except sqlite3.OperationalError:
        print("context_id already exists in posts")

    # Add sequence_number to brand_monthly_contexts
    try:
        cursor.execute("ALTER TABLE brand_monthly_contexts ADD COLUMN sequence_number INTEGER DEFAULT 1")
        print("Added sequence_number to brand_monthly_contexts")
    except sqlite3.OperationalError:
        print("sequence_number already exists in brand_monthly_contexts")

    # To remove UNIQUE constraint, we create a new table and copy data
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS brand_monthly_contexts_new (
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
    cursor.execute("INSERT INTO brand_monthly_contexts_new SELECT id, brand_id, month, year, COALESCE(sequence_number, 1), highlights, campaign_name, campaign_description, max_posts_about_this, created_at, updated_at FROM brand_monthly_contexts")
    cursor.execute("DROP TABLE brand_monthly_contexts")
    cursor.execute("ALTER TABLE brand_monthly_contexts_new RENAME TO brand_monthly_contexts")
    
    # Add campaign_id to posts
    try:
        cursor.execute("ALTER TABLE posts ADD COLUMN campaign_id TEXT")
        print("Added campaign_id to posts")
    except sqlite3.OperationalError:
        print("campaign_id already exists in posts")

    # Create campaign_briefs table
    cursor.execute("""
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
    print("Ensured campaign_briefs table exists")

    conn.commit()
    conn.close()
    print("Migration complete!")

if __name__ == '__main__':
    run_migration()
