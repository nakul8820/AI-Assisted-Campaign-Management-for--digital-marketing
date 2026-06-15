# AI-Powered Social Media Scheduler SaaS — Project Summary

This document provides a comprehensive technical and product-level summary of Sprints 1 to 6 of the AI-Powered Social Media Scheduler SaaS application.

---

## 🎯 Project Overview
The Social Media Scheduler is a SaaS dashboard designed to automate campaign calendar creation, copywriting, and local marketing workflows for businesses. By integrating a modular FastAPI backend with the **Google Gemini 2.0 Flash** model, the platform learns brand style preferences over time, automatically aligns copy with national and regional festival calendars, translates copy into local languages (e.g., Gujarati, Hindi), and provides a premium, split-pane workflow dashboard for post review and approvals.

---

## 🏗️ System Architecture & Stack

The application is decoupled into an asynchronous Python backend and a vanilla static frontend.

```mermaid
graph TD
    Client[Client Browser / Frontend UI] -->|HTTP Fetch with X-API-Key| Main[main.py]
    Main --> RouterB[routers/brands.py]
    Main --> RouterF[routers/festivals.py]
    Main --> RouterC[routers/calendar.py]
    Main --> RouterCap[routers/captions.py]
    Main --> RouterP[routers/posts.py]
    
    RouterB --> ServiceB[services/brand_service.py]
    RouterF --> ServiceF[services/festival_service.py]
    RouterC --> ServiceC[services/calendar_service.py]
    RouterCap --> ServiceCap[services/caption_service.py]
    RouterP --> ServicePost[services/post_service.py]
    
    ServiceB --> DB[(scheduler.db)]
    ServiceF --> DB
    ServiceC --> DB
    ServiceCap --> DB
    ServicePost --> DB
    
    ServiceB --> Gemini[services/gemini.py]
    ServiceF --> Gemini
    ServiceC --> Gemini
    ServiceCap --> Gemini
    
    Gemini -->|Async API Calls| LLM[Google Gemini 2.0 Flash]
```

### 💻 Technical Stack
*   **FastAPI Backend**: Powered by Python 3.9, Pydantic v2 schemas, and standard async database connections.
*   **Gemini 2.0 Integration**: Uses `google-genai` for structured generation, corrections, and pattern analyses.
*   **SQLite database (`scheduler.db`)**: Async connections managed via `aiosqlite`.
*   **Vanilla Frontend**: Built using pure HTML5, modern HSL-overlaid CSS3, and ES6 JavaScript (No frameworks/bundlers/transpilers).
*   **FullCalendar.js v6**: Renders the calendar scheduling grid directly from CDN.

---

## 🌟 Sprint Milestones

### 🏁 Sprint 1: Brand Onboarding & AI Recommendations
*   Implemented multi-step brand profile onboarding capture.
*   Exposes industry template defaults using Gemini prompts to suggest content pillars, tone voice sliders (Formality, Humor, Boldness, Emotionality), suggested CTAs, and topics to avoid based on industry/region if left blank.
*   Auto-generates a consolidated brand identity summary brief.

### 🏁 Sprint 2: Campaign & Festival Intelligence
*   Curated and seeded **28 key national and regional festivals and international days** in India.
*   Implemented relevance ranking (High, Medium, Low/General) by comparing occasion categories with the brand's industry and location context (e.g. Uttarayan is marked High for Gujarat retail).
*   Gemini generates localized promotional angles and brand avoid-guidelines for each festival.

### 🏁 Sprint 3: Monthly Calendar Generation
*   Generates a full month's post schedule in a single batch, automatically incorporating fatigue rules (1–2 rest days/week), channel caps (e.g. reels limited to 2/week), and peak hours scheduling (e.g. LinkedIn mornings).
*   Implemented **Corrective Retry Logic** to handle validation errors from LLM output formats.
*   Supports interactive rescheduling (drag-and-drop updates) and individual post-concept rewrites.

### 🏁 Sprint 4: AI Caption Generation & Learning Loop
*   Supports bilingual copy generation (Primary English + Regional Gujarati/Hindi translations).
*   Enforces platform-specific guidelines (e.g. Instagram emojis/CTA, LinkedIn professional tone without emojis).
*   Tracks manual copy edits in a revision log and automatically schedules background Gemini pattern analysis on multiples of 10 edits to update brand guidelines with learned human preferences.

### 🏁 Sprint 5: Interactive Calendar Dashboard UI
*   Delivered a premium dark-themed calendar interface.
*   Integrates calendar event views with dynamic platform and status filtering panels.
*   Features a slide-out drawer panel to view post details, toggle between bilingual translation tabs, check character limits, edit details, and trigger AI refinements.

### 🏁 Sprint 6: Approval Queue & Edit History
*   Introduces the workflow approval loop, tracking human modifications of AI output, and allowing bulk operations.
*   Features a standalone split-pane dashboard (`approval.html`):
    *   **Left Column**: List of pending posts with platform filters, collapse reject details, and slide-out removal animations.
    *   **Right Column**: Sticky preview panel detailing visual directions, scoring meters, bilingual editor tabs, and a combined workflow-and-edit audit timeline.
    *   **Bulk Approval**: Fast-track approval of all qualifying queue posts.

---

## 🗃️ Database Schema

The database consists of five SQLite tables:

### 1. `brands`
Stores company profiles, voice configurations, and style settings:
```sql
CREATE TABLE IF NOT EXISTS brands (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    industry TEXT NOT NULL,
    sub_industry TEXT,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    website TEXT,
    size TEXT,
    tagline TEXT,
    audience_age_range TEXT,
    audience_gender_skew TEXT,
    audience_income_level TEXT,
    audience_languages TEXT, -- JSON List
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
    voice_adjectives TEXT, -- JSON List
    voice_words_never_use TEXT, -- JSON List
    voice_phrases_always_use TEXT, -- JSON List
    content_pillars TEXT, -- JSON List of Dicts
    content_post_types TEXT, -- JSON Dict
    content_cta_preferences TEXT, -- JSON List
    content_topics_avoid TEXT, -- JSON List
    posting_frequency TEXT, -- JSON Dict
    competitors_handles TEXT, -- JSON List
    competitors_differentiation TEXT,
    competitors_overused_topics TEXT,
    performance_best_pillar TEXT,
    performance_best_day TEXT,
    performance_best_time TEXT,
    performance_best_language TEXT,
    performance_best_post_type TEXT,
    performance_avg_engagement REAL DEFAULT 0,
    performance_edits_pattern TEXT, -- learned preferences summary string
    brand_summary TEXT,
    industry_template TEXT, -- JSON dict of AI suggestions
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 2. `festivals`
Predefined national and local holidays:
```sql
CREATE TABLE IF NOT EXISTS festivals (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_hindi TEXT,
    name_gujarati TEXT,
    name_tamil TEXT,
    name_marathi TEXT,
    name_bengali TEXT,
    date_type TEXT NOT NULL, -- 'fixed' or 'lunar'
    fixed_month INTEGER,
    fixed_day INTEGER,
    lunar_description TEXT,
    states_primary TEXT, -- JSON List
    states_secondary TEXT, -- JSON List
    industries_high TEXT, -- JSON List
    industries_medium TEXT, -- JSON List
    industries_low TEXT, -- JSON List
    tone TEXT,
    recommended_angles TEXT, -- JSON List
    hooks TEXT, -- JSON List
    avoid TEXT, -- JSON List
    is_national INTEGER DEFAULT 0,
    is_shopping_occasion INTEGER DEFAULT 0,
    is_gifting_occasion INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 3. `calendars`
Tracks generation runs and scheduled months:
```sql
CREATE TABLE IF NOT EXISTS calendars (
    id TEXT PRIMARY KEY,
    brand_id TEXT NOT NULL,
    month INTEGER NOT NULL,
    year INTEGER NOT NULL,
    status TEXT DEFAULT 'generating', -- 'generating', 'ready'
    total_posts INTEGER DEFAULT 0,
    generated_at TIMESTAMP,
    FOREIGN KEY (brand_id) REFERENCES brands(id)
);
```

### 4. `posts`
Individual social scheduling entries:
```sql
CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    calendar_id TEXT NOT NULL,
    brand_id TEXT NOT NULL,
    scheduled_date DATE NOT NULL,
    scheduled_time TIME,
    day_of_week TEXT,
    platform TEXT NOT NULL, -- 'Instagram', 'LinkedIn', 'Facebook'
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
    hashtags_tier1 TEXT, -- JSON List
    hashtags_tier2 TEXT, -- JSON List
    hashtags_tier3 TEXT, -- JSON List
    cta TEXT,
    character_count INTEGER,
    engagement_score TEXT, -- JSON Dict of ratings
    improvement_tip TEXT,
    status TEXT DEFAULT 'draft', -- 'draft', 'approved', 'scheduled', 'published'
    edit_count INTEGER DEFAULT 0,
    original_caption TEXT,
    user_notes TEXT, -- change requests / updates
    published_at TIMESTAMP,
    actual_likes INTEGER DEFAULT 0,
    actual_comments INTEGER DEFAULT 0,
    actual_shares INTEGER DEFAULT 0,
    actual_reach INTEGER DEFAULT 0,
    actual_engagement_rate REAL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (calendar_id) REFERENCES calendars(id)
);
```

### 5. `post_edits`
Tracks audit modifications of AI captions:
```sql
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
);
```

### 6. `approval_actions`
Append-only log of workflow status changes:
```sql
CREATE TABLE IF NOT EXISTS approval_actions (
    id TEXT PRIMARY KEY,
    post_id TEXT NOT NULL,
    brand_id TEXT NOT NULL,
    action TEXT NOT NULL, -- 'approve', 'reject', 'request_changes', 'edit'
    previous_status TEXT,
    new_status TEXT,
    notes TEXT, -- change request / approval annotations
    actioned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (post_id) REFERENCES posts(id)
);
```

---

## 📂 Project Structure

```text
social-scheduler/
├── backend/
│   ├── main.py                    # App configuration, lifecycle events, and middleware
│   ├── database.py                # Table schemas, initialization, and JSON mapping helpers
│   ├── config.py                  # API tokens and connection properties
│   ├── test_api.py                # 30 API integration tests
│   ├── requirements.txt           # Python dependency specifications
│   ├── models/
│   │   ├── brand.py               # Pydantic schemas for Brands
│   │   ├── festival.py            # Pydantic schemas for Festivals
│   │   ├── calendar.py            # Pydantic schemas for Calendars
│   │   ├── caption.py             # Pydantic schemas for Captions
│   │   └── post.py                # Pydantic schemas for Approval workflow
│   ├── routers/
│   │   ├── brands.py              # Brand routers
│   │   ├── festivals.py           # Festival and Occasion routers
│   │   ├── calendar.py            # Calendar scheduling routers
│   │   ├── captions.py            # Caption generation and learning routers
│   │   └── posts.py               # Workflow approval routers
│   ├── services/
│   │   ├── gemini.py              # Gemini client connection wrapper
│   │   ├── brand_service.py       # Brand business logic handler
│   │   ├── festival_service.py    # Festival scoring algorithms
│   │   ├── calendar_service.py    # Calendar scheduling mechanics & timeouts
│   │   ├── caption_service.py     # AI copywriting and background learning queues
│   │   └── post_service.py        # Approvals, audits, and metrics aggregator
│   ├── prompts/
│   │   ├── brand_prompts.py       # Templates for summaries and templates
│   │   ├── festival_prompts.py    # Templates for festive angles
│   │   ├── calendar_prompts.py    # Guidelines for scheduling distributions
│   │   └── caption_prompts.py     # Copywriting rules and learn-loop analysis prompts
│   └── scripts/
│       ├── seed_festivals.py      # Indian holiday seeder script
│       └── seed_demo_brand.py     # Communication Crafts demo dataset seeder
│
└── frontend/
    ├── index.html                 # Landing dashboard / Brand selection panel
    ├── onboarding.html            # Stepper Wizard for brand profiles creation
    ├── calendar.html              # Core scheduler view (FullCalendar.js grid)
    ├── approval.html              # Split-pane approval queue page
    ├── css/
    │   ├── style.css              # Global styles, variables, typography, and loaders
    │   ├── onboarding.css         # Onboarding wizard layouts
    │   ├── calendar.css           # Grid styles, side drawers, filters, and charts
    │   └── approval.css           # Double column splits, cards, and timelines
    └── js/
        ├── api.js                 # Unified Fetch client wrapper for backend API calls
        ├── state.js               # Global state publisher / alerts notifier
        ├── onboarding.js          # Onboarding validations and dynamic chip lists
        ├── calendar.js            # Calendar layout filters, drags, and generation mod
        └── post-panel.js          # Slide-out details inspector, bilingual tabs
```

---

## 🚀 Running & Testing

### 1. Launch Backend Server
```bash
cd social-scheduler/backend
./venv/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```
*   **Documentation URL**: Open http://127.0.0.1:8000/docs for the Swagger interface.
*   *Note: On startup, the server automatically seeds database tables and loads the **Communication Crafts** demo brand dataset.*

### 2. Verify Backend Tests
Execute the 30 automated integration test cases:
```bash
cd social-scheduler/backend
./venv/bin/python -m unittest test_api.py
```

### 3. Open Frontend Interface
Use Python to run a simple, lightweight server to host the static resources:
```bash
cd social-scheduler/frontend
python3 -m http.server 3000
```
Open **[http://localhost:3000](http://localhost:3000)** in your web browser. A pre-generated calendar for **Communication Crafts** is available in **July 2026** with a fully active approval queue dashboard ready for testing.
