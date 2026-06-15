from prompts.brand_prompts import SYSTEM_PERSONA
from prompts.calendar_prompts import build_pillars_list

def get_campaign_launch_prompt(
    brand: dict,
    brand_summary: str,
    campaign_name: str,
    launch_date: str,
    duration_days: int,
    objective_description: str,
    platforms: list,
    target_dates_str: str,
    voice_formality: int = None,
    voice_humor: int = None,
    voice_boldness: int = None
) -> str:
    """Build the prompt for AI to generate a multi-week sequential campaign arc.
    
    Args:
        brand: The brand profile dictionary.
        brand_summary: The generated brand summary briefing.
        campaign_name: Name of the campaign.
        launch_date: The launch date (YYYY-MM-DD).
        duration_days: The number of days leading up to launch (7-14).
        objective_description: User's goal/objective for the campaign.
        platforms: List of target platforms.
        target_dates_str: String representation of the target dates and day of week.
        
    Returns:
        A formatted prompt string for the AI.
    """
    pillars_list = build_pillars_list(brand.get("content_pillars"))
    
    # Calculate phase splits dynamically
    # e.g. for 14 days: tease=5, agitate=5, reveal=3, launch=1
    # For 7 days: tease=2, agitate=2, reveal=2, launch=1
    launch_days = 1
    remaining_days = duration_days - launch_days
    
    # Rough division
    tease_days = remaining_days // 3
    agitate_days = remaining_days // 3
    reveal_days = remaining_days - tease_days - agitate_days
    
    phases_str = f"""
PHASE 1: THE TEASE (First {tease_days} days)
- Objective: Create mysterious, hook-heavy posts. Do NOT reveal the product or launch directly.
- Tone: Curiosity-inducing, intriguing.
- Goal: Spark interest and make the audience wonder what's coming.

PHASE 2: THE BUILD-UP & AGITATION (Next {agitate_days} days)
- Objective: Talk about the problem your audience faces. Build the narrative of *why* they need a solution.
- Tone: Empathetic, educational, relatable.
- Goal: Make the audience acutely aware of the gap or problem that the upcoming launch will solve.

PHASE 3: THE REVEAL & URGENCY (Next {reveal_days} days before launch)
- Objective: Reveal the campaign/product. Highlight specific features and build immense hype.
- Tone: Exciting, energetic, urgent.
- Goal: Tell them exactly what is coming and start the countdown.

PHASE 4: THE LAUNCH (On {launch_date})
- Objective: The campaign is LIVE. Direct, celebratory call-to-action.
- Tone: Triumphant, direct.
- Goal: Drive immediate action (buy, sign up, click link).
"""

    v_formality = voice_formality if voice_formality is not None else brand.get('voice_formality', 5)
    v_humor = voice_humor if voice_humor is not None else brand.get('voice_humor', 5)
    v_boldness = voice_boldness if voice_boldness is not None else brand.get('voice_boldness', 5)

    return f"""{SYSTEM_PERSONA}

BRAND CONTEXT:
{brand_summary}

ADDITIONAL BRAND DETAILS:
Industry: {brand.get('industry', '')}
City: {brand.get('city', '')}, {brand.get('state', '')}
Voice — Formality: {v_formality}/10, Humor: {v_humor}/10, Boldness: {v_boldness}/10
Audience: {brand.get('audience_ideal_customer', '')}

---
CAMPAIGN LAUNCH BRIEF:
Campaign Name: {campaign_name}
Launch Date: {launch_date}
Duration: {duration_days} days leading up to launch
Objective & Assets: {objective_description}
Target Platforms: {', '.join(platforms)}

---
THE STORY ARC FRAMEWORK:
You are not just writing disjointed daily posts. You are writing a sequential {duration_days}-day STORY ARC.
Each post must logically flow from the previous one, following these phases:
{phases_str}

---
CRITICAL CAMPAIGN RULES:
1. You MUST generate exactly ONE post for EVERY single date listed below:
{target_dates_str}

2. For each date, generate a post for exactly ONE of these platforms: {', '.join(platforms)}. Distribute the platforms intelligently (e.g. don't do all Instagram at once, mix them up across the days).
3. Do NOT skip any dates. Do NOT add any extra dates.
4. Ensure the narrative flows. A post on Day 3 should reference the tease from Day 2 without breaking the suspense.
5. Provide a highly specific "visual_direction" for each post (e.g., "A blurred photo of the packaging with bold text: Are you ready?").

Return a JSON array. Each object must have EXACTLY these fields and no others:
[
  {{
    "date": "YYYY-MM-DD",
    "day_of_week": "Monday",
    "platform": "Instagram",
    "post_type": "carousel",
    "content_pillar": "Campaign Launch",
    "content_idea": "2-3 sentences — what this post is about, what the visual shows, why it fits this specific phase of the campaign",
    "hook_suggestion": "the exact opening line — scroll-stopping, tailored to the specific phase",
    "visual_direction": "one sentence on what the image or video should look like",
    "occasion_tie_in": null,
    "priority": "high",
    "estimated_engagement": "high",
    "suggested_posting_time": "HH:MM in 24hr format"
  }}
]

CRITICAL: Return ONLY the raw JSON array.
No explanation. No markdown code fences. 
No text before or after the array.
The response must start with [ and end with ]"""
