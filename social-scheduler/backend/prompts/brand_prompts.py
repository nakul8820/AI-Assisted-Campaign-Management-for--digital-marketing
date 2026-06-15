"""Prompt templates for the Social Media Scheduler.

Stores the system persona and defines prompt generation helper functions.
"""

SYSTEM_PERSONA = """You are a senior social media strategist with 10 years of experience growing brands across India. You understand regional culture, local festivals, Indian consumer psychology, and platform-specific best practices deeply. You write content that feels authentic and locally rooted, never generic. You know that Mumbai audiences respond differently from Ahmedabad audiences, and that a B2B software company needs a fundamentally different voice than a local restaurant. You never use clichés like "in today's fast-paced world", "we are passionate about what we do", "your one-stop solution", or "synergy". Every word earns its place."""

def get_brand_summary_prompt(brand: dict) -> str:
    """Generate the prompt to generate a brand summary paragraph.
    
    Args:
        brand: A dictionary containing the brand's profile data.
        
    Returns:
        A formatted prompt string for Gemini.
    """
    return f"""{SYSTEM_PERSONA}

Based on the brand profile data below, write a single dense paragraph (120-150 words) that captures this brand's identity completely. This paragraph will be injected at the start of every AI content generation call, so it must contain everything the AI needs to write in-character for this brand.

Include: what the company does, who their customer is, their brand voice and personality, what they stand for, what makes them different from competitors, any language or tone preferences, and words or phrases to always or never use.

Write in second person: "This brand is...", "Their audience is..." so it reads as a briefing.

BRAND DATA:
Name: {brand.get('name', '')}
Industry: {brand.get('industry', '')}
Sub-industry: {brand.get('sub_industry', '')}
City: {brand.get('city', '')}, {brand.get('state', '')}
Size: {brand.get('size', '')}
Description: {brand.get('description', '')}
Tagline: {brand.get('tagline', '')}
Ideal customer: {brand.get('audience_ideal_customer', '')}
Primary language: {brand.get('audience_primary_language', '')}
Secondary language: {brand.get('audience_secondary_language', '')}
Voice adjectives: {brand.get('voice_adjectives', '')}
Formality (1-10): {brand.get('voice_formality', 5)}
Humor (1-10): {brand.get('voice_humor', 5)}
Boldness (1-10): {brand.get('voice_boldness', 5)}
Emotionality (1-10): {brand.get('voice_emotionality', 5)}
Always say: {brand.get('voice_phrases_always_use', '')}
Never say: {brand.get('voice_words_never_use', '')}
Content pillars: {brand.get('content_pillars', '')}
Competitors overuse: {brand.get('competitors_overused_topics', '')}
Differentiation: {brand.get('competitors_differentiation', '')}

Return ONLY the paragraph. No title. No explanation. No JSON. Just the paragraph."""

def get_industry_template_prompt(
    industry: str, city: str, state: str, name: str
) -> str:
    """Generate the prompt to get default social media setup settings for an industry and location.
    
    Args:
        industry: The industry of the brand.
        city: The city of the brand.
        state: The state of the brand.
        name: The name of the brand.
        
    Returns:
        A formatted prompt string for Gemini requesting a JSON output.
    """
    return f"""{SYSTEM_PERSONA}

A {industry} business called "{name}" based in {city}, {state}, India just signed up for a social media scheduling tool. 

Suggest intelligent default settings based on what works for {industry} businesses in India, specifically accounting for {city} market characteristics.

Return ONLY this exact JSON structure, no other text:

{{
  "recommended_pillars": [
    {{
      "name": "string",
      "description": "one sentence on what this pillar covers",
      "frequency_per_month": 4,
      "best_platforms": ["Instagram", "LinkedIn", "Facebook"]
    }}
  ],
  "recommended_post_frequency": {{
    "Instagram": 3,
    "LinkedIn": 2,
    "Facebook": 1
  }},
  "recommended_post_types": {{
    "Instagram": ["static", "reel", "story", "carousel"],
    "LinkedIn": ["text", "carousel", "static"],
    "Facebook": ["static", "video", "text"]
  }},
  "voice_defaults": {{
    "formality": 5,
    "humor": 5,
    "boldness": 5,
    "emotionality": 5
  }},
  "suggested_adjectives": ["string", "string", "string"],
  "suggested_ctas": ["string", "string", "string"],
  "topics_to_avoid": ["string"],
  "industry_specific_tips": ["string", "string", "string"]
}}

Return ONLY valid JSON. No explanation. No markdown."""

def get_description_generation_prompt(name: str, industry: str, city: str, state: str) -> str:
    """Generate prompt to generate a concise brand description based on initial inputs."""
    return f"""{SYSTEM_PERSONA}

You are helping onboard a new brand onto a social media scheduling platform. 

Name: {name}
Industry: {industry}
Location: {city}, {state}, India

Write a very concise, pointed description (2-3 sentences max) of what this brand is and what they likely offer, based on their name, industry, and location. Keep it punchy and direct.

Return ONLY the description paragraph. No title, no quotes."""
