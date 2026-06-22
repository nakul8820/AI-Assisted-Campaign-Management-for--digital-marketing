"""Prompt templates for AI social media caption generation and refinement.

Maintains styling rules and prompt constructors for single captions, 
refinements, batch generations, and edit pattern analysis.
"""
from typing import Dict, List, Optional
from prompts.brand_prompts import SYSTEM_PERSONA

INSTAGRAM_RULES = """
- Ideal length: 150-300 characters for simple posts, up to 500 characters for storytelling posts
- First line must stop the scroll — punchy, surprising, or emotionally immediate
- NEVER start with the brand name
- Use line breaks after every 1-2 sentences — no walls of text
- 8-12 hashtags total: mix broad (2-3), niche (4-5), local+branded (2-3)
- Include 3-5 relevant emojis naturally in the copy
- End with a question or a direct, specific CTA
- For reels: first line must work as a spoken hook as if someone is watching the video
- Never use: "Check out our page", "Link in bio" as the only CTA — be more specific
"""

LINKEDIN_RULES = """
- Ideal length: 150-250 words for thought leadership, under 80 words for announcements
- First line must deliver the key message without needing the reader to click "see more"
- Write in first person as the company voice
- NO emojis in body — maximum 1 for bullet points if absolutely needed
- 2-3 hashtags ONLY at the very end, never in body
- End with a professional open question that invites thoughtful discussion
- Lead with insight, data, or a story — never with a promotional message
- Avoid: "excited to announce", "thrilled to share", "pleased to inform"
- Structure for long posts: hook → story/data → insight → question
"""

FACEBOOK_RULES = """
- Tone: conversational, like a local business owner talking to their community
- Ideal length: 50-150 words
- Ask one direct question in the post to drive comments — make it easy to answer
- Maximum 3 hashtags at end only
- Maximum 3 emojis
- CTA must be specific and local: "Visit us this weekend at [location]", "Call us at [number]", "Drop a comment below"
- Never use vague CTAs like "reach out to us"
- Works best as a conversation starter, not a broadcast
"""

PLATFORM_RULES = {
    "Instagram": INSTAGRAM_RULES,
    "LinkedIn": LINKEDIN_RULES,
    "Facebook": FACEBOOK_RULES
}

def get_caption_generation_prompt(
    brand: dict,
    brand_summary: str,
    post: dict,
    platform: str,
    primary_language: str,
    secondary_language: Optional[str] = None,
    editing_pattern: Optional[str] = None,
    instagram_insights: Optional[dict] = None
) -> str:
    """Build the prompt for generating a social media post caption."""
    editing_pref_section = ""
    if editing_pattern:
        editing_pref_section = f"""LEARNED EDITING PREFERENCES — apply these automatically, they override general rules:
{editing_pattern}"""

    lang_instructions = f"Primary language: {primary_language}\n"
    if secondary_language:
        lang_instructions += f"""Secondary language: {secondary_language}

Write BOTH versions. For the secondary version, write it NATIVELY as a fluent {secondary_language} speaker would write it — NOT as a translation of the primary. The tone, idioms, cultural references, and sentence structure must feel completely natural to a native {secondary_language} reader. A Gujarati speaker reading the Gujarati caption should never feel it was translated from English."""
    else:
        lang_instructions += f"""Write only in {primary_language}.
caption_secondary should be null."""

    post_type = post.get("post_type")
    content_idea = post.get("content_idea")
    hook_suggestion = post.get("hook_suggestion")
    visual_direction = post.get("visual_direction")
    occasion_tie_in = post.get("occasion_tie_in")
    content_pillar = post.get("content_pillar")
    scheduled_date = post.get("scheduled_date")
    day_of_week = post.get("day_of_week")

    platform_rules_text = PLATFORM_RULES.get(platform, "")

    instagram_insights_str = ""
    if instagram_insights:
        tone = instagram_insights.get('text_tone', 'N/A')
        visuals = instagram_insights.get('visual_style', 'N/A')
        tags = instagram_insights.get('top_hashtags', 'N/A')
        instagram_insights_str = f"""INSTAGRAM ANALYTICS INSIGHTS:
- Tone of Voice: {tone}
- Visual Style: {visuals}
- Top Hashtags: {tags}
Use this tone and weave in these hashtags if appropriate.
"""

    return f"""{SYSTEM_PERSONA}

BRAND CONTEXT:
{brand_summary}

{editing_pref_section}

{instagram_insights_str}

POST TO WRITE:
Platform: {platform}
Post type: {post_type}
Content idea: {content_idea}
Hook to use as starting point: {hook_suggestion}
Visual direction: {visual_direction}
Occasion tie-in: {occasion_tie_in or "None"}
Content pillar: {content_pillar}
Date: {scheduled_date} ({day_of_week})

PLATFORM RULES FOR {platform.upper()}:
{platform_rules_text}

LANGUAGE INSTRUCTIONS:
{lang_instructions}

QUALITY STANDARDS:
- Every caption must feel written specifically for this brand, not generically for any business
- The hook must be original — never use "In today's world", "We are excited", "Are you looking for", "Did you know?" as the opening line
- The CTA must match the platform rules exactly
- Engagement scores must be honest — do not score your own output generously

Return ONLY this exact JSON structure.
No explanation. No markdown. No text outside the JSON.
The response must start with {{ and end with }}

{{
  "caption_primary": "full caption text in {primary_language} with correct line breaks using \\n",
  "caption_secondary": "full caption text in {secondary_language} with \\n line breaks, or null",
  "hashtags_tier1": ["2-3 broad hashtags with 500k+ posts — no # symbol, just the word"],
  "hashtags_tier2": ["3-5 niche community hashtags with 10k-500k posts"],
  "hashtags_tier3": ["2-3 brand-specific and city-specific hashtags"],
  "cta": "the exact call to action used in the caption",
  "character_count": <integer — count the primary caption only>,
  "engagement_score": {{
    "hook_strength": <integer 1-10>,
    "readability": <integer 1-10>,
    "local_relevance": <integer 1-10>,
    "cta_clarity": <integer 1-10>,
    "brand_voice_match": <integer 1-10>,
    "overall": <integer 1-10 — average of above, rounded down>
  }},
  "improvement_tip": "ONE specific, actionable, honest suggestion to make this caption stronger — be direct, not encouraging. Reference a specific line or element."
}}"""

def get_caption_refine_prompt(
    brand_summary: str,
    original_caption: str,
    platform: str,
    instruction: str,
    original_score: dict,
    primary_language: str,
    secondary_language: Optional[str] = None
) -> str:
    """Build the prompt for refining/editing an existing caption."""
    lang_info = f"Primary language: {primary_language}"
    if secondary_language:
        lang_info += f"\nSecondary language: {secondary_language}"

    return f"""{SYSTEM_PERSONA}

BRAND CONTEXT:
{brand_summary}

ORIGINAL CAPTION:
{original_caption}

Platform: {platform}
Original engagement score: {original_score}
{lang_info}

USER INSTRUCTION: "{instruction}"

Apply this instruction intelligently. 
Reference guide for common instructions:

"shorter" or "make it shorter":
  → Cut by 35-45%. Keep the hook and CTA. 
    Remove filler sentences and adjectives.
    
"more casual" or "casual":
  → Add conversational language, maybe one emoji,
    use contractions, shorter sentences, 
    remove formal words
    
"more formal" or "professional":
  → Remove emojis, tighten language, 
    remove colloquialisms, use complete sentences
    
"stronger hook" or "better opening":
  → Rewrite ONLY the first line. Make it more 
    surprising, direct, or curiosity-inducing. 
    Keep everything else identical.
    
"different CTA" or "better CTA":
  → Replace only the call to action. Make it 
    more specific and action-oriented.
    
"more local" or "add local touch":
  → Weave in a city-specific reference, 
    local landmark, or regional cultural element. 
    Do not make it the entire focus.
    
"add [festival] angle":
  → Add a natural reference to the festival. 
    Do not make the whole post about the festival — 
    just weave it in organically.
    
"translate to [language]" or "[language] version":
  → Rewrite natively in that language. 
    Do not translate — write fresh.
    
"remove hashtags":
  → Set all hashtag arrays to empty lists.
  
"stronger" or "improve":
  → Address the improvement_tip from the 
    original caption.

Apply the instruction. If the instruction is unclear, 
make the most reasonable interpretation.

Return the improved caption in the EXACT SAME JSON 
format as original caption generation.
Recalculate the engagement score honestly — 
do not just increase all scores by 1.

Return ONLY this exact JSON structure.
No explanation. No markdown. No text outside the JSON.
The response must start with {{ and end with }}

{{
  "caption_primary": "full improved caption with correct line breaks using \\n",
  "caption_secondary": "improved caption in secondary language with \\n line breaks, or null",
  "hashtags_tier1": ["2-3 broad hashtags — no # symbol"],
  "hashtags_tier2": ["3-5 niche community hashtags"],
  "hashtags_tier3": ["2-3 brand-specific and city-specific hashtags"],
  "cta": "the exact call to action used in the caption",
  "character_count": <integer — count the primary caption only>,
  "engagement_score": {{
    "hook_strength": <integer 1-10>,
    "readability": <integer 1-10>,
    "local_relevance": <integer 1-10>,
    "cta_clarity": <integer 1-10>,
    "brand_voice_match": <integer 1-10>,
    "overall": <integer 1-10 — average of above, rounded down>
  }},
  "improvement_tip": "ONE specific, actionable suggestion to make this caption even stronger."
}}"""


def get_batch_caption_prompt(
    brand_summary: str,
    brand: dict,
    posts: List[dict],
    primary_language: str,
    secondary_language: Optional[str] = None,
    instagram_insights: Optional[dict] = None
) -> str:
    """Build the prompt to generate captions for a batch of posts."""
    industry = brand.get("industry", "")
    city = brand.get("city", "")
    formality = brand.get("voice_formality", 5)
    humor = brand.get("voice_humor", 5)
    boldness = brand.get("voice_boldness", 5)
    words_never_use = brand.get("voice_words_never_use") or "None"
    phrases_always_use = brand.get("voice_phrases_always_use") or "None"

    lang_desc = f"PRIMARY LANGUAGE: {primary_language}\n"
    if secondary_language:
        lang_desc += f"SECONDARY LANGUAGE: {secondary_language}\nWrite both versions natively — not as translations."
    else:
        lang_desc += "No secondary language."

    posts_desc = []
    for idx, p in enumerate(posts):
        posts_desc.append(f"""---
POST {idx + 1}:
post_id: {p.get('id')}
Platform: {p.get('platform')}
Type: {p.get('post_type')}
Pillar: {p.get('content_pillar')}
Date: {p.get('scheduled_date')} ({p.get('day_of_week')})
Idea: {p.get('content_idea')}
Hook: {p.get('hook_suggestion')}
Occasion: {p.get('occasion_tie_in') or 'None'}
---""")
    posts_str = "\n".join(posts_desc)

    instagram_insights_str = ""
    if instagram_insights:
        tone = instagram_insights.get('text_tone', 'N/A')
        visuals = instagram_insights.get('visual_style', 'N/A')
        tags = instagram_insights.get('top_hashtags', 'N/A')
        instagram_insights_str = f"""INSTAGRAM ANALYTICS INSIGHTS:
- Tone of Voice: {tone}
- Visual Style: {visuals}
- Top Hashtags: {tags}
Use this tone and weave in these hashtags if appropriate.
"""

    return f"""{SYSTEM_PERSONA}

BRAND CONTEXT:
{brand_summary}

{instagram_insights_str}

You are generating captions for {len(posts)} social media posts in one batch.

BRAND VOICE SUMMARY:
Industry: {industry} | City: {city}
Formality: {formality}/10 | Humor: {humor}/10
Boldness: {boldness}/10
Never say: {words_never_use}
Always include: {phrases_always_use}

{lang_desc}

PLATFORM RULES SUMMARY:
Instagram: punchy hook, 8-12 hashtags, 3-5 emojis, question CTA
LinkedIn:  insight-led, 2-3 hashtags at end only, no emojis, professional question
Facebook:  conversational, 1-3 hashtags, community-focused, specific CTA

POSTS TO CAPTION:
{posts_str}

Generate a caption for EVERY post listed above.

Return a JSON array with exactly {len(posts)} objects.
Each object must have exactly these fields:
[
  {{
    "post_id": "the post_id from the input",
    "caption_primary": "full caption with \\n line breaks",
    "caption_secondary": "native {secondary_language} caption or null",
    "hashtags_tier1": ["2-3 broad hashtags"],
    "hashtags_tier2": ["3-5 niche hashtags"],
    "hashtags_tier3": ["2-3 local/brand hashtags"],
    "cta": "the call to action used",
    "character_count": <integer>,
    "engagement_score": {{
      "overall": <integer 1-10>
    }}
  }}
]

CRITICAL:
- Return ONLY the raw JSON array
- Every post_id in the output must match a post_id from the input exactly
- Array length must equal {len(posts)}
- No markdown. No explanation.
- Response starts with [ and ends with ]"""

def get_edit_pattern_analysis_prompt(
    brand_name: str,
    industry: str,
    city: str,
    edit_pairs: List[dict]
) -> str:
    """Build the prompt to analyze caption edits and output learning directives."""
    edits_desc = []
    for idx, pair in enumerate(edit_pairs):
        edits_desc.append(f"""EDIT {idx + 1}:
Platform: {pair.get('platform')}
Length change: {pair.get('length_change', 0):+d} characters
AI ORIGINAL:
{pair.get('original_caption')}

HUMAN EDITED:
{pair.get('edited_caption')}

---""")
    edits_str = "\n".join(edits_desc)

    return f"""{SYSTEM_PERSONA}

You are analysing how a human editor consistently modifies AI-generated social media captions for {brand_name}, a {industry} brand in {city}.

Below are {len(edit_pairs)} pairs of AI-generated captions and their human-edited versions.

{edits_str}

Study every change made across ALL edits.
Identify consistent patterns in:
1. TONE — more/less formal, casual, emotional, direct?
2. LENGTH — consistently shorter or longer by how much?
3. STRUCTURE — CTA placement, line breaks, emoji usage?
4. WORDS — specific words always removed or added?
5. HOOKS — does the human rewrite opening lines? How?
6. HASHTAGS — any tier consistently removed or changed?

Write a 4-6 sentence instruction paragraph for the AI.
Use IMPERATIVE form: "Always...", "Never...", "Keep captions under...", "Move the CTA to..."

Be SPECIFIC — reference actual patterns from the data.
Do NOT be vague: 
BAD: "Write in a more casual style"
GOOD: "Keep captions under 100 words. Never use exclamation marks. Always end with a question. Remove adjectives like 'amazing', 'incredible', 'stunning' — this brand prefers understated confidence."

This text will be injected directly into future prompts, so write it as constraints, not observations.

Return ONLY the instruction paragraph.
No JSON. No title. No explanation."""
