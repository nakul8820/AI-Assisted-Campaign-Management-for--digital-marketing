import json

def get_creative_brief_prompt(brand: dict, platform: str, post_type: str, user_idea: str) -> str:
    """Generate a prompt to get AI creative suggestions for a manual post idea."""
    
    brand_voice = (
        f"Formality: {brand.get('voice_formality', 5)}/10, "
        f"Humor: {brand.get('voice_humor', 5)}/10, "
        f"Boldness: {brand.get('voice_boldness', 5)}/10."
    )
    
    return f"""You are an expert social media creative director for the brand "{brand.get('name')}".

BRAND VOICE & IDENTITY:
Industry: {brand.get('industry')}
Audience: {brand.get('audience_ideal_customer')}
Voice Profile: {brand_voice}
Topics to Avoid: {brand.get('content_topics_avoid')}

THE ASSIGNMENT:
The user has provided a raw idea for a new manual post. 
Your job is to act as the creative strategist and elevate this raw idea into a professional creative brief.

Platform: {platform}
Post Type: {post_type}
User's Raw Idea: "{user_idea}"

OUTPUT REQUIREMENTS:
You must provide EXACTLY 3 things:
1. "hook_suggestion": A scroll-stopping opening line tailored to this specific platform and the brand's voice. Must be punchy and immediately capture attention.
2. "visual_direction": A 1-2 sentence instruction for the graphic designer or video editor on what the visual should look like to match this idea.
3. "copywriting_angle": A 2-3 sentence narrative strategy. Don't write the full caption — explain *how* the caption should be written (e.g., "Start by agitating the pain point of X, then position our product as the emotional relief. End with a soft CTA.")

Return a JSON object with EXACTLY these fields:
{{
  "hook_suggestion": "string",
  "visual_direction": "string",
  "copywriting_angle": "string",
  "content_pillar": "string (suggest which of their pillars this fits best, or leave null)"
}}

CRITICAL: Return ONLY the raw JSON object. Do not include markdown formatting or any text outside the JSON.
"""
