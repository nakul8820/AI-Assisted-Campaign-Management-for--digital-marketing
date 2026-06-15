"""Prompts module for calendar generation.

Provides prompt formatting utilities for creating full-month campaign schedules.
"""
import json
from typing import Optional
from prompts.brand_prompts import SYSTEM_PERSONA

def get_month_name(month: int) -> str:
    """Get the English name of a month from its number.
    
    Args:
        month: Month number (1-12).
        
    Returns:
        The string name of the month.
    """
    month_names = [
        "", "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    if 1 <= month <= 12:
        return month_names[month]
    return str(month)

def build_pillars_list(pillars) -> str:
    """Parse and format content pillars as a numbered list.
    
    Args:
        pillars: Content pillars, either as a JSON-serialized string or parsed collection.
        
    Returns:
        A formatted numbered list string.
    """
    if not pillars:
        return "None"
        
    # If string representation, try to parse
    if isinstance(pillars, str):
        try:
            pillars = json.loads(pillars)
        except Exception:
            return pillars
            
    if not isinstance(pillars, list):
        return str(pillars)
        
    lines = []
    for idx, item in enumerate(pillars, 1):
        if isinstance(item, dict):
            name = item.get("name", "")
            desc = item.get("description", "")
            if name:
                desc_str = f" - {desc}" if desc else ""
                lines.append(f"{idx}. {name}{desc_str}")
        else:
            lines.append(f"{idx}. {item}")
            
    return "\n".join(lines) if lines else "None"

def get_calendar_generation_prompt(
    brand: dict,
    brand_summary: str,
    month: int,
    year: int,
    total_posts: int,
    platform_counts: dict,
    festivals: list,
    performance_data: Optional[dict],
    monthly_context: Optional[dict] = None,
    company_key_dates: Optional[list] = None,
    retained_posts: Optional[list] = None,
    start_date: str = "",
    duration_days: int = 30,
    target_dates: Optional[list] = None
) -> str:
    """Build the prompt for AI to generate a monthly social media calendar.
    
    Args:
        brand: The brand profile dictionary.
        brand_summary: The generated brand summary briefing.
        month: Calendar month (1-12).
        year: Calendar year.
        total_posts: Total number of posts to generate.
        platform_counts: Dictionary mapping platform name to monthly post counts.
        festivals: List of festivals scored for this month/industry/state.
        performance_data: Dictionary of performance metrics (or None).
        monthly_context: Optional dict with highlights, campaign_name,
            campaign_description, and max_posts_about_this.
        company_key_dates: Optional list of company-specific milestones.
        
    Returns:
        A formatted prompt string for the AI.
    """
    month_name = get_month_name(month)
    pillars_list = build_pillars_list(brand.get("content_pillars"))
    
    # Format platform targets string
    platform_targets = []
    for platform, count in platform_counts.items():
        platform_targets.append(f"Platform: {platform} - {count} posts this month")
    platform_targets_str = "\n".join(platform_targets)
    
    # Format festivals details
    festival_details_list = []
    if festivals:
        for f in festivals:
            # Check date format
            month_names = [
                "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
            ]
            if f.get("date_type") == "fixed":
                date_desc = f"{f.get('fixed_day')} {month_names[f.get('fixed_month', 0)]}"
            else:
                date_desc = f.get("lunar_description") or "lunar"
                
            relevance_map = {3: "HIGH", 2: "MEDIUM", 1: "LOW / GENERAL"}
            relevance_level = relevance_map.get(f.get("relevance_score", 1), "LOW")
            
            # Use defaults if campaign values are not present
            angle = f.get("recommended_angle", f"Celebrate {f.get('name')}!")
            hook = f.get("hooks", [""])[0] if f.get("hooks") else ""
            offer = "yes" if f.get("is_shopping_occasion") or f.get("is_gifting_occasion") else "no"
            
            festival_details_list.append(
                f"- {f.get('name')} ({date_desc}):\n"
                f"    Brand relevance: {relevance_level}\n"
                f"    Recommended angle for this brand: {angle}\n"
                f"    Suggested hook: {hook}\n"
                f"    Offer opportunity: {offer}"
            )
        festivals_str = "\n".join(festival_details_list)
    else:
        festivals_str = "No major festivals this month — focus on evergreen content."

    # Format performance intelligence data
    if performance_data:
        best_pillar = performance_data.get("best_pillar", "N/A")
        best_day = performance_data.get("best_day", "N/A")
        best_type = performance_data.get("best_type", "N/A")
        avg_rate = performance_data.get("avg_rate", "0.0")
        confidence_note = performance_data.get("confidence_note", "Distribute evenly.")
        
        perf_str = (
            f"PAST PERFORMANCE INTELLIGENCE:\n"
            f" Best performing pillar: {best_pillar} — increase its frequency this month\n"
            f" Best performing day: {best_day} — schedule high-priority posts here\n"
            f" Best performing post type: {best_type} — prioritise this type for key posts\n"
            f" Average engagement rate: {avg_rate}%\n"
            f" Note: {confidence_note}"
        )
    else:
        perf_str = "PERFORMANCE INTELLIGENCE: No data yet. Distribute pillars evenly. Use industry benchmarks for timing."

    # Format monthly company context if provided
    if monthly_context:
        max_ref = monthly_context.get("max_posts_about_this", 2)
        ctx_lines = []
        if monthly_context.get("highlights"):
            ctx_lines.append(f"Company highlights this month: {monthly_context['highlights']}")
        if monthly_context.get("campaign_name"):
            ctx_lines.append(f"Active campaign: {monthly_context['campaign_name']}")
        if monthly_context.get("campaign_description"):
            ctx_lines.append(f"Campaign details: {monthly_context['campaign_description']}")
        monthly_context_str = (
            f"COMPANY MONTHLY CONTEXT — {month_name} {year}:\n"
            + "\n".join(f"  {line}" for line in ctx_lines)
            + f"\n  "
            f"BALANCE RULE: Reference this context in a MAXIMUM of {max_ref} posts "
            f"out of the {total_posts} total. The rest must follow normal pillar distribution. "
            f"Do NOT make the whole calendar about this campaign. "
            f"When referencing it, weave it naturally — not as an advertisement."
        )
    else:
        monthly_context_str = ""

    # Format retained posts
    retained_posts_str = ""
    if retained_posts:
        lines = []
        for p in retained_posts:
            # handle both generated json keys and DB schema keys
            p_date = p.get("date") or p.get("scheduled_date", "")
            if isinstance(p_date, str) and "T" in p_date:
                p_date = p_date.split("T")[0]
            lines.append(f"- {p_date} on {p.get('platform', '')}: {p.get('content_idea', '')}")
        retained_posts_str = (
            f"RETAINED POSTS CONTEXT:\n"
            f"The following posts are already scheduled for this month and MUST NOT be duplicated. "
            f"Do NOT generate these posts again. Ensure your new {total_posts} posts complement these:\n"
            + "\n".join(lines)
        )

    # Format company key dates
    if company_key_dates:
        kd_lines = []
        for kd in company_key_dates:
            title = kd.get("title", "")
            if kd.get("calculated_ordinal"):
                title = f"{kd['calculated_ordinal']}{'th' if 11<=kd['calculated_ordinal']%100<=13 else {1:'st',2:'nd',3:'rd'}.get(kd['calculated_ordinal']%10, 'th')} {title}"
            
            day = kd.get("day")
            imp = str(kd.get("importance", "medium")).upper()
            angle = kd.get("content_angle") or "Celebrate this milestone."
            
            kd_lines.append(f"- {title} (on {month_name} {day}):")
            kd_lines.append(f"    Importance: {imp}")
            kd_lines.append(f"    Content Angle: {angle}")
            if kd.get("auto_schedule"):
                kd_lines.append(f"    Rule: MUST schedule a post on this exact date.")
        
        company_key_dates_str = (
            f"COMPANY MILESTONES & KEY DATES:\n"
            + "\n".join(kd_lines)
            + f"\n  "
            f"CONFLICT RESOLUTION: If a Company Key Date and a National Festival occur within 2 days of each other, "
            f"prioritize the Company Key Date or merge the themes intelligently."
        )
    else:
        company_key_dates_str = ""

    # Format target dates rules
    if target_dates:
        target_dates_str = f"CRITICAL TARGET DATE RULE: You MUST ONLY generate posts for exactly the following dates: {target_dates}. Each date string includes the day of the week to help you align the content type. Do not generate posts for any other dates."
        duration_rule_str = ""
    else:
        target_dates_str = f"10. CRITICAL DATE RULE: All generated dates MUST be on or after {start_date}. Do NOT schedule any posts in the past."
        duration_rule_str = f"11. DURATION RULE: Spread the posts across the next {duration_days} days starting from {start_date}."

    return f"""{SYSTEM_PERSONA}

BRAND CONTEXT:
{brand_summary}

ADDITIONAL BRAND DETAILS:
Industry: {brand.get('industry', '')}
City: {brand.get('city', '')}, {brand.get('state', '')}
Primary language: {brand.get('audience_primary_language', '')}
Secondary language: {brand.get('audience_secondary_language') or "None"}
Content pillars:
{pillars_list}
Voice — Formality: {brand.get('voice_formality', 5)}/10, Humor: {brand.get('voice_humor', 5)}/10, Boldness: {brand.get('voice_boldness', 5)}/10
Audience: {brand.get('audience_ideal_customer', '')}
Topics to avoid: {brand.get('content_topics_avoid', '')}
Competitor overused topics: {brand.get('competitors_overused_topics', '')}

PLATFORMS AND MONTHLY POST TARGETS:
{platform_targets_str}

POST TYPE DISTRIBUTION GUIDANCE:
Instagram: 40% static, 30% reel, 20% carousel, 10% story
LinkedIn: 60% text, 30% carousel, 10% static
Facebook: 50% static, 30% text, 20% video
Adjust based on brand's enabled post types.

FESTIVALS AND OCCASIONS IN {month_name.upper()} {year}:
{festivals_str}

{company_key_dates_str}

{perf_str}
{monthly_context_str}

{retained_posts_str}

CALENDAR RULES — follow these strictly:
1. Distribute content pillars evenly — no single pillar more than twice in one week
2. Never schedule two posts for the same platform on the same day
3. High priority posts (festivals, product angles) go on Tuesday, Wednesday, or Thursday
4. Vary post types — never the same type back to back on the same platform
5. If a festival is marked HIGH relevance, schedule a post on that exact date
6. Leave at least 1-2 days per week with no posts to prevent audience fatigue
7. Reels and carousels are high-effort — maximum 2 per week per platform
8. Story posts work best Thursday-Sunday
9. LinkedIn posts perform best Tuesday-Thursday, 8-10am or 12-1pm
{target_dates_str}
{duration_rule_str}

Generate exactly {total_posts} posts.

Return a JSON array. Each object must have EXACTLY these fields and no others:
[
  {{
    "date": "YYYY-MM-DD",
    "day_of_week": "Monday",
    "platform": "Instagram",
    "post_type": "carousel",
    "content_pillar": "string matching one of the brand pillars exactly",
    "content_idea": "2-3 sentences — what this post is about, what the visual shows, why it will resonate with this specific audience",
    "hook_suggestion": "the exact opening line — scroll-stopping, specific to this brand, never generic",
    "visual_direction": "one sentence on what the image or video should look like",
    "occasion_tie_in": "festival name if this post ties to a festival, otherwise null",
    "priority": "high or medium or low",
    "estimated_engagement": "high or medium or low",
    "suggested_posting_time": "HH:MM in 24hr format"
  }}
]

CRITICAL: Return ONLY the raw JSON array.
No explanation. No markdown code fences. 
No text before or after the array.
The response must start with [ and end with ]"""
