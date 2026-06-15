"""Prompts module for festival posting strategy generation.

Formats prompt templates for Gemini to generate brand-specific festival angles and posts.
"""
from prompts.brand_prompts import SYSTEM_PERSONA

def get_festival_angle_prompt(
    brand_summary: str,
    brand: dict,
    festival: dict
) -> str:
    """Generate the prompt to get a custom brand-specific posting strategy for a festival.
    
    Args:
        brand_summary: The paragraph summary briefing of the brand's identity.
        brand: The brand profile dictionary.
        festival: The festival details dictionary.
        
    Returns:
        A formatted prompt string for Gemini.
    """
    month_names = [
        "", "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    
    # Format the festival date nicely for the prompt
    if festival.get("date_type") == "fixed":
        m = festival.get("fixed_month", 0)
        d = festival.get("fixed_day", 0)
        month_name = month_names[m] if 1 <= m <= 12 else ""
        festival_date = f"{d} {month_name}"
    else:
        lunar_desc = festival.get("lunar_description") or ""
        m = festival.get("fixed_month", 0)
        approx_month = f" (approx. {month_names[m]})" if 1 <= m <= 12 else ""
        festival_date = f"Lunar Date: {lunar_desc}{approx_month}"

    # Format relevance score to descriptive text
    score = festival.get("relevance_score", 1)
    relevance_map = {3: "High", 2: "Medium", 1: "Low / General"}
    relevance_level = relevance_map.get(score, "Low")
    
    return f"""{SYSTEM_PERSONA}

A {brand.get('industry', 'business')} business in {brand.get('city', 'India')}, {brand.get('state', '')} wants to post about {festival.get('name', 'this occasion')} on {festival_date}.

BRAND CONTEXT:
{brand_summary}

FESTIVAL DETAILS:
Name: {festival.get('name', '')}
Tone: {festival.get('tone', 'celebratory')}
This festival's relevance to {brand.get('industry', 'business')}: {relevance_level}
Common hooks for this festival: {festival.get('hooks', [])}
What to avoid: {festival.get('avoid', [])}

Generate a specific posting strategy for THIS brand for this festival. Do not give generic advice.

Return ONLY this exact JSON:
{{
  "should_post": <true or false>,
  "relevance_reason": "one sentence explaining why this festival is or isn't relevant for this specific brand",
  "recommended_angle": "specific angle for THIS brand — not a generic greeting. How does this festival connect to what this brand sells or stands for?",
  "content_ideas": [
    {{
      "idea": "specific post concept — what to show, what to say",
      "platform": "Instagram or LinkedIn or Facebook",
      "post_type": "static or reel or carousel or story or text",
      "hook": "exact opening line for this post"
    }}
  ],
  "offer_opportunity": <true or false>,
  "offer_suggestion": "if offer_opportunity is true, suggest a specific promotional angle. If false, return null",
  "what_competitors_will_do": "what generic thing most competitors will post — so this brand can do something different"
}}

Return ONLY valid JSON. No explanation. No markdown."""
