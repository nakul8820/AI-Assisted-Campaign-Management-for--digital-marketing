# AI-Powered Campaign Management Platform 🚀

An intelligent, full-stack platform focused on managing end-to-end digital marketing campaigns. It automates campaign calendar creation, copywriting, and local marketing workflows to keep your brand's messaging consistent and data-driven.

## 🌟 Key Features
- **Smart Campaign Calendars**: Generates a full month's post schedule in a single batch, avoiding fatigue and capping channel frequencies.
- **Multilingual AI Copywriting**: Supports primary English + Regional languages (Gujarati/Hindi), adhering to platform-specific guidelines.
- **Continuous Learning Loop**: Tracks manual copy edits and uses background AI analysis to learn brand voice preferences over time.
- **Instagram Deep Analytics Integration**: Scrapes a brand's Instagram profile using **Apify** and analyzes top posts with **Google Gemini Vision** to automatically extract hex color palettes, visual composition, and exact text tone to drive generation!
- **Interactive UI & Workflow Approvals**: Split-pane workflow dashboard for post review, bulk approvals, drag-and-drop calendar scheduling, and more.

## 🔮 Coming Soon (Roadmap)
- **Social Media Competitor Analysis**: Automated tracking and breakdown of competitor strategies and engagement metrics.
- **Deep LinkedIn Stats Analysis**: Insight generation based on detailed LinkedIn profile and page analytics.

## 🏗️ Tech Stack
- **Backend**: Python 3.9, FastAPI, `aiosqlite`
- **Frontend**: Vanilla HTML5, CSS3, ES6 JavaScript, FullCalendar.js
- **AI Integration**: Groq (Text/Analysis) & Google Gemini 2.0 Vision (Images)
- **Scraping**: Apify Instagram Scraper

## 🚀 Quick Start

1. **Clone the repository**:
   ```bash
   git clone https://github.com/nakul8820/AI-Assisted-Campaign-Management-for--digital-marketing.git
   cd AI-Assisted-Campaign-Management-for--digital-marketing/social-scheduler
   ```

2. **Backend Setup**:
   ```bash
   cd backend
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
   Create a `.env` file and add your `GROQ_API_KEY`, `GEMINI_API_KEY`, and `APIFY_API_TOKEN`.
   Run the backend:
   ```bash
   uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```

3. **Frontend Setup**:
   ```bash
   cd ../frontend
   python3 -m http.server 3000
   ```
   Open `http://localhost:3000` in your browser.
