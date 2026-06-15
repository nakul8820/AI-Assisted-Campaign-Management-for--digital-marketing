from typing import Any, Dict

def get_context_generation_prompt(
    brand: Dict[str, Any],
    brand_summary: str,
    month: int,
    year: int,
    context: Dict[str, Any],
    total_posts: int
) -> str:
    """Generate a prompt to create specifically targeted posts for a single context brief."""
    
    from prompts.brand_prompts import SYSTEM_PERSONA
    
    prompt = f"""{SYSTEM_PERSONA}

You are generating {total_posts} new social media post(s) to add to the existing calendar for {month}/{year}.
These posts MUST focus EXCLUSIVELY on the following new brand context:

--- NEW CONTEXT ---
Highlights/Updates: {context.get('highlights') or 'N/A'}
Campaign Name: {context.get('campaign_name') or 'N/A'}
Campaign Description: {context.get('campaign_description') or 'N/A'}
-------------------

BRAND PROFILE:
Name: {brand.get('name')}
Industry: {brand.get('industry')}
Summary: {brand_summary}
Target Audience: {brand.get('audience_age_range')}, {brand.get('audience_gender_skew')}, {brand.get('audience_ideal_customer')}
Brand Voice: {brand.get('voice_adjectives')}
Avoid Topics: {brand.get('content_topics_avoid')}

Task: Create exactly {total_posts} posts that communicate the New Context. 

Output format requirements:
Return ONLY a valid JSON array of {total_posts} objects. Do not include markdown codeblocks or explanatory text outside the JSON.
Each object must have:
- "date": Date within {year}-{month:02d} (YYYY-MM-DD). Distribute them logically.
- "platform": One of the primary platforms (e.g. Instagram, LinkedIn).
- "post_type": (e.g., static, carousel, reel)
- "content_pillar": Relate this to the campaign/update.
- "content_idea": Clear 2-3 sentence description of the visual and core message.
- "hook_suggestion": An engaging first line or caption hook.
- "visual_direction": Brief description of what the user/designer should create.
- "occasion_tie_in": Describe how it ties to the context update (or leave null).
- "priority": "high" or "medium".
"""
    return prompt
