# Walkthrough - AI-Powered Social Media Scheduler SaaS Backend (Sprints 1, 2, 3, 4, 5, and 6 Combined)

This document provides a comprehensive overview of the design, database schemas, API routers, service layers, validation rules, and frontend interfaces built across:
*   **Sprint 1**: Onboarding & Brand Profiles
*   **Sprint 2**: Campaign & Festival Intelligence
*   **Sprint 3**: Monthly Calendar Generation & Post Scheduling
*   **Sprint 4**: AI Caption Generation & Learning Engine
*   **Sprint 5**: Interactive Calendar UI & Workflow Management
*   **Sprint 6**: Approval Queue & Editing Workflow

---

## 🏗️ System Architecture Overview

The system is built as a modular FastAPI-based async backend that integrates directly with Google Gemini (via `google-genai`) to generate personalized marketing materials and learn brand style guides, coupled with a pure HTML, CSS, and Vanilla JavaScript calendar dashboard.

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

---

## 🌟 Sprint 6: Approval Queue & Editing Workflow

Sprint 6 implements the workflow approval loop, tracking human modifications of AI output, and allowing bulk operations.

### 1. Database Additions & Helper Queries ([database.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/database.py))
*   **`approval_actions`**: Tracks historical approvals, rejections, manual edits, and change request instructions inside an append-only table.
*   **`get_posts_by_brand`**: Retrieves posts filtered by brand, status, platform, and date parameters.
*   **`get_posts_pending_approval`**: Retrieves draft posts with generated captions.
*   **`get_post_with_calendar`**: JOIN post with parent calendar details.
*   **`bulk_update_post_status`**: Sets status for list of post IDs in-bulk.
*   **`log_approval_action`**: Appends audit log of workflow transitions.

### 2. Pydantic Models ([models/post.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/models/post.py))
*   `PostApproveRequest` & `PostRejectRequest`
*   `PostEditRequest`
*   `PostRequestChangesRequest`
*   `BulkApproveRequest` & `BulkActionResponse`
*   `ApprovalQueueResponse`
*   `PostHistoryResponse`

### 3. Business Service Layer ([services/post_service.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/services/post_service.py))
*   `get_approval_queue`: Builds metrics count by platform and pillar, and fetches pending posts list.
*   `approve_post`: Checks caption availability, updates status to approved, and logs audit record.
*   `reject_post`: Sets status to draft and logs audit record.
*   `edit_post`: Partially updates fields, logs manual edits to `post_edits` tracking table, reverts status back to draft, and runs edit pattern analysis in background if edit count reaches a multiple of 10.
*   `request_changes`: Updates status to draft and logs requested changes note.
*   `bulk_approve`: Validates brand ownership and caption presence, updates post statuses in bulk, and logs actions.
*   `get_post_history`: Returns combined log timeline of approval actions and caption edits.

### 4. API Endpoints ([routers/posts.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/routers/posts.py))
Exposes API routes prefixed with `/posts`:
*   `GET /posts/{brand_id}/queue` - Fetch approval queue list and metrics.
*   `GET /posts/{brand_id}` - Filter posts.
*   `GET /posts/single/{post_id}` - Fetch details of one post.
*   `POST /posts/{post_id}/approve` - Approve a single post.
*   `POST /posts/{post_id}/reject` - Reject a single post.
*   `PUT /posts/{post_id}/edit` - Update a post.
*   `POST /posts/{post_id}/request-changes` - Request revisions.
*   `POST /posts/{brand_id}/bulk-approve` - Bulk approve multiple post IDs.
*   `GET /posts/{post_id}/history` - Fetch revision history log timeline.

### 5. Standalone Approval View ([frontend/approval.html](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/frontend/approval.html))
Provides a professional split-pane layout:
*   **Left Column**: Interactive list of pending posts (collapsible reject forms, slide-out animation removal, platform filters).
*   **Right Column**: Sticky preview panel (primary/secondary language tabs, inline edit toggle with word/char limit indicators, dynamic scoring trackers, request revisions form, and audit timeline logs).
*   **Bulk Approval**: Top bar button with breakdown stats counts and confirmation overlay before execution.

---

---

## 🌟 Sprint 4: AI Caption Generation & Learning Engine

Sprint 4 introduces single and batch social media copywriting, refinement updates, edit history logs, and automatic edit pattern analysis to adapt AI outputs to human modifications.

### 1. Database Schema Extensions ([database.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/database.py))
*   Added the `post_edits` table to `init_db()` to track historical human modifications of AI captions.
*   Implemented `update_post_caption(post_id: str, caption_data: dict) -> None` helper to cleanly update caption-related post fields and format lists/dictionaries as serialized JSON strings.

### 2. Pydantic Models ([models/caption.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/models/caption.py))
*   **`CaptionGenerateRequest`**: Handles single post caption generation with `force_regenerate` options.
*   **`CaptionRefineRequest`**: Models natural language refinement requests (e.g. "make shorter").
*   **`CaptionBatchGenerateRequest`**: Handles calendar-wide batch generation requests with platform filter controls.
*   **`CaptionResponse`**: Structured caption result containing primary/secondary language translations, multi-tier hashtags, CTAs, and computed `all_hashtags` fields.
*   **`BatchCaptionResponse` & `EditPatternResponse`**: Return aggregate metrics for background analysis and bulk executions.

### 3. Prompt Management ([prompts/caption_prompts.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/prompts/caption_prompts.py))
*   **`PLATFORM_RULES`**: Defines distinct copywriting constraints for social platforms (Instagram punchy hook/emojis/CTA, LinkedIn professional structure/no emojis, Facebook community conversational tone).
*   **`get_caption_generation_prompt(...)`**: Assembles brand guidelines, learned preferences, post details, platform rules, and native language instructions.
*   **`get_caption_refine_prompt(...)`**: Assembles instructions to guide revision actions (formality shifts, CTA tweaks, festival tie-ins, length reduction).
*   **`get_batch_caption_prompt(...)` & `get_edit_pattern_analysis_prompt(...)`**: Orchestrates bulk updates and human-edit analysis guidelines.

### 4. Learning & Generation Engine ([services/caption_service.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/services/caption_service.py))
*   **`generate_caption`**: Resolves post details and brand summaries, queries Gemini, validates structures, and caches initial versions.
*   **`refine_caption`**: Logs current caption parameters in `post_edits`, performs refinement queries, increments edit counters, and automatically schedules pattern analysis via `FastAPI`'s `BackgroundTasks` once the brand accumulates a multiple of 10 edits.
*   **`batch_generate_captions`**: Groups calendar posts into sub-chunks of 10, executing batch generation and updating posts in-bulk.
*   **`analyse_edit_patterns`**: Pulls the last 20 edit records. If 5 or more are present, synthesizes a 4–6 sentence imperative guide and saves it in the brand's `performance_edits_pattern`.

### 5. API Endpoints ([routers/captions.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/routers/captions.py))
All routes are prefixed with `/captions` and protected by API key header verification:
*   `POST /captions/generate` - Generate single post caption.
*   `POST /captions/refine` - Refine caption (runs background pattern analysis if edit threshold is met).
*   `POST /captions/batch-generate` - Chunk-based calendar caption generation.
*   `GET /captions/post/{post_id}` - Retrieve caption details.
*   `POST /captions/analyse-patterns/{brand_id}` - Manually trigger edit pattern analysis.
*   `GET /captions/edit-history/{post_id}` - Get list of human edit modifications.

---

## 🌟 Sprint 3: Monthly Calendar Generation & Post Scheduling

Sprint 3 integrated brand configurations and campaign intelligence into a complete automated monthly scheduling calendar.

### 1. Database Tables
*   `calendars`: Tracks month, year, generation status (`generating` -> `ready`), and count targets.
*   `posts`: Details individual scheduling times, dates, platform channels, hook text, visual instructions, CTA tags, and actual engagement indicators.

### 2. Pydantic Models ([models/calendar.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/models/calendar.py))
*   `CalendarGenerateRequest`: Captures month, year, platform list, and weekly posting overrides.
*   `PostResponse`: Comprehensive post details with a computed `is_festival_post` flag.
*   `CalendarResponse`: Full calendar metadata, list of posts, and computed breakdown statistics (by platform counts, status counts, and content pillar counts).

### 3. Strategic Prompting Framework ([prompts/calendar_prompts.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/prompts/calendar_prompts.py))
Builds instructions that guide Gemini to adhere to strict professional marketing guidelines:
*   **Fatigue Mitigation**: Leaves 1-2 days per week without posts.
*   **Platform Limits**: Caps high-effort content types (e.g., reels, carousels) at a maximum of 2 per week.
*   **Peak Timings**: Restricts LinkedIn postings to Tuesday-Thursday morning or lunch hours.
*   **Pillar Diversity**: Ensures content pillars are distributed evenly.

### 4. Robust Execution Engine ([services/calendar_service.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/services/calendar_service.py))
*   **40-Second Timeouts**: Uses `asyncio.wait_for` to guarantee prompt resolution within 40 seconds. On timeout or general exceptions, pending database records are removed to prevent state corruption.
*   **Validation Retry Logic**: Validates date boundaries, platform limits, and fields. If the LLM generates incorrect fields, it feeds the validation errors into a corrective retry prompt.
*   **Interactive Editing**:
    *   `reschedule_post`: Moves a post's date/time and updates the day name.
    *   `regenerate_single_post`: Re-queries Gemini with user styling instructions (e.g., "make it more humorous") to rewrite a single post draft.

---

## 🌟 Sprint 2: Campaign & Festival Intelligence

Implemented campaign tracking and scored occasion suggestions:

1. **Database Schema**: Added `festivals` table storing fixed/lunar occasions.
2. **Scoring Logic**: Filters events matching the brand's state and ranks relevance (High=3, Medium=2, Low/General=1).
3. **Seed Script**: Seeder script seeded 28 key occasions in India, including traditional festivals and days (e.g. **International Yoga Day**, **International Men's Day**, **International Women's Day**).
4. **LLM Angles**: Issues concurrent Gemini requests to generate tailored post angles/avoid-guidance.

---

## 🌟 Sprint 1: Brand Onboarding & AI Recommendations

Sprint 1 laid the foundational framework for managing brand settings, automatic industry profile recommendations, and dense context summaries.

1. **Database Table**: The `brands` table in [database.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/database.py) captures detailed profile dimensions.
2. **Pydantic Models**: Defines [models/brand.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/models/brand.py) schemas (onboarding, responses, default recommendations).
3. **Onboarding Intelligence**: Proposes defaults for content pillars and voice criteria based on the industry and location when onboarding without pillars. Updates `brand_summary` briefs when identity fields change.
4. **API key verification**: Protects endpoints via header checks (`X-API-Key: poc-key-2024`).

---

## 🌟 Sprint 5: Interactive Calendar UI & Workflow Management

Sprint 5 completes the scheduler by delivering a stunning premium dark-themed calendar interface built using pure HTML, CSS, and vanilla JS, connected to the backend Sprints 1–4. It also introduces backend native support for post-workflow updates.

### 1. Backend Workflow Endpoints ([routers/posts.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/routers/posts.py))
*   `POST /posts/{post_id}/approve`: Sets a post's status to `'approved'` in the database.
*   `POST /posts/{post_id}/reject`: Sets a post's status to `'draft'` in the database.
*   `PUT /posts/{post_id}/edit`: Partially updates a post's fields (content idea, hook, visual creative brief, captions, etc.) dynamically.

### 2. Frontend Structure & Styling ([social-scheduler/frontend/](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/frontend))
*   **`index.html`**: Brand selector panel with setup completion meters, cards grid, and empty-state placeholders.
*   **`onboarding.html`**: 4-step stepper onboarding wizard containing sliders (1-10) for brand voice, demographic options, and tag inputs.
*   **`calendar.html`**: The scheduling dashboard containing the calendar grid (FullCalendar v6), platform/status toggle panels, loading skeleton screens, and AI modals.
*   **`css/`**: Styled using modern typography (Google Font Inter), curated HSL palette overrides, smooth transition states, and responsive breakpoints.

### 3. Client Scripts & Application State Manager ([js/](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/frontend/js))
*   **`api.js`**: An async `fetch` layer containing mapped endpoints for Brands, Festivals, Calendars, Captions, and Posts. Authorized using `X-API-Key: poc-key-2024`.
*   **`state.js`**: Observer-pattern global stores (`AppStore`) to emit changes dynamically and trigger floating color-coded notifications (success, error, info).
*   **`onboarding.js`**: Controls step routes, validations, chip list behaviors, and onboarding data mapping.
*   **`calendar.js`**: Controls FullCalendar integration, programmatically sets month navigation, manages filters selection, handles event drag-rescheduling, and triggers AI calendar generation blocks.
*   **`post-panel.js`**: Drawer panel slider that renders details, edits content details, supports tabbed bilingual captions (Primary vs. Local), displays character limits, maps score indicators, and manages approvals.

---

## 🧪 Verification & Automated Testing

All endpoints, validations, and database structures are validated under a suite of **30 automated integration tests** in [test_api.py](file:///Users/nakulpatel/Desktop/automated_seo_analysis_calender/social-scheduler/backend/test_api.py).

```bash
./venv/bin/python -m unittest test_api.py
```

### Verification Logs Output
```text
Ran 30 tests in 0.849s

OK
```

---

## 🎨 Demo Brand: Communication Crafts
A complete pre-packaged demo dataset has been seeded for the agency **Communication Crafts** based in **Ahmedabad, Gujarat**:
*   **Brand Profile**: Custom tagline, voice metrics, adjectives, and localized language preferences (Gujarati & English).
*   **Calendar**: A ready-to-test July 2026 scheduling calendar containing 5 posts:
    1.  `cc-post-1`: Approved LinkedIn post.
    2.  `cc-post-2`: Draft Instagram post in queue (containing primary English caption and local Gujarati translation).
    3.  `cc-post-3`: Empty draft LinkedIn post (ready for AI caption generation testing).
    4.  `cc-post-4`: Draft Facebook post with change requests logged (visible in history timeline).
    5.  `cc-post-5`: Approved Instagram post.
