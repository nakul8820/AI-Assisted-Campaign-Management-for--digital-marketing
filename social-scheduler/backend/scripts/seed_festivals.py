"""Seed script to populate the festivals table in the SQLite database.

Contains 28 curated festivals and international days in India with custom metadata,
relevance lists, hook lines, and regional contexts.
"""
import os
import sys
import uuid
import asyncio
import aiosqlite

# Add the parent directory of this script to sys.path to resolve imports correctly
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

from database import get_db_path, to_json

FESTIVALS_DATA = [
    # 1. Republic Day
    {
        "name": "Republic Day",
        "name_hindi": "गणतंत्र दिवस",
        "name_gujarati": "પ્રજાસત્તાક દિન",
        "name_tamil": "குடியரசு தினம்",
        "name_marathi": "प्रजासत्ताक दिन",
        "name_bengali": "প্রজাতন্ত্র দিবস",
        "date_type": "fixed",
        "fixed_month": 1,
        "fixed_day": 26,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["ALL"],
        "industries_medium": [],
        "industries_low": [],
        "tone": "patriotic",
        "recommended_angles": ["Celebrating national unity", "Showcasing home-grown values", "Local service appreciation"],
        "hooks": [
            "This Republic Day, we celebrate [X]",
            "Proud to be Indian and proud to serve [city]",
            "75 years of independence, and we're still [action]"
        ],
        "avoid": ["Generic flag posts with no brand connection"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 2. Valentine's Day
    {
        "name": "Valentine's Day",
        "name_hindi": "वेलेंटाइन दिवस",
        "date_type": "fixed",
        "fixed_month": 2,
        "fixed_day": 14,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "fashion", "jewelry", "hospitality", "spa"],
        "industries_medium": ["real_estate", "fitness", "beauty"],
        "industries_low": ["B2B", "legal", "finance", "healthcare"],
        "tone": "romantic/warm",
        "recommended_angles": ["Treating loved ones", "Self-love and pampering", "Unconventional Valentine's angles"],
        "hooks": [
            "Love is [brand-relevant metaphor]",
            "This Valentine's, treat [audience] to [product]",
            "The best gift? [brand-relevant answer]"
        ],
        "avoid": ["Overly cliché love quotes"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 3. Holi
    {
        "name": "Holi",
        "name_hindi": "होली",
        "name_gujarati": "હોળી",
        "name_tamil": "ஹோலி",
        "name_marathi": "होळी",
        "name_bengali": "দোলযাত্রা",
        "date_type": "lunar",
        "fixed_month": 3,
        "fixed_day": None,
        "lunar_description": "lunar March",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["food", "fashion", "retail", "hospitality", "events"],
        "industries_medium": ["education", "fitness", "beauty"],
        "industries_low": [],
        "tone": "celebratory",
        "recommended_angles": ["Adding color to life", "Festive food and sweets recipes", "Safe, organic color celebrations"],
        "hooks": [
            "Add colour to your [product/service]",
            "This Holi, [brand action] with full colour",
            "Life's too short for dull [product category]"
        ],
        "avoid": ["Generic Holi template wishes"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 4. Gudi Padwa
    {
        "name": "Gudi Padwa",
        "name_marathi": "गुढी पाडवा",
        "name_hindi": "गुड़ी पड़वा",
        "date_type": "lunar",
        "fixed_month": 3,
        "fixed_day": None,
        "lunar_description": "lunar March",
        "states_primary": ["Maharashtra"],
        "states_secondary": ["Gujarat"],
        "industries_high": ["real_estate", "finance", "retail", "automobile", "jewelry"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "new beginnings",
        "recommended_angles": ["Auspicious investments", "Traditional home decoration", "New year resolutions"],
        "hooks": [
            "New year, new beginnings — [brand action]",
            "The auspicious time to [purchase category]",
            "Start this Gudi Padwa with [product]"
        ],
        "avoid": ["Generic New Year templates for other regions"],
        "is_national": 0,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 5. Ram Navami
    {
        "name": "Ram Navami",
        "name_hindi": "राम नवमी",
        "date_type": "lunar",
        "fixed_month": 4,
        "fixed_day": None,
        "lunar_description": "lunar April",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["food", "retail", "fashion"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "devotional/values",
        "recommended_angles": ["Satvik recipes", "Spiritual ethics and values in B2B", "Ethnic styling suggestions"],
        "hooks": [
            "May the values of Ram Navami guide your [brand action]",
            "Celebrate Ram Navami with [product]"
        ],
        "avoid": ["Forcing products on satvik diets"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 6. Eid al-Fitr
    {
        "name": "Eid al-Fitr",
        "name_hindi": "ईद-उल-फितर",
        "name_bengali": "ঈদুল ফিতর",
        "date_type": "lunar",
        "fixed_month": 10,
        "fixed_day": None,
        "lunar_description": "lunar variable",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["food", "fashion", "retail", "jewelry", "hospitality"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "celebratory/community",
        "recommended_angles": ["Festive feast planning", "Eid gifting guides", "Community sharing and charity initiatives"],
        "hooks": [
            "Eid Mubarak from [brand name]",
            "Celebrate Eid with [product/service]",
            "Joy, togetherness and [brand value] this Eid"
        ],
        "avoid": ["Insensitive or incorrect dates"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 7. Mother's Day
    {
        "name": "Mother's Day",
        "name_hindi": "मातृ दिवस",
        "date_type": "fixed",
        "fixed_month": 5,
        "fixed_day": None,
        "lunar_description": "second Sunday May",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "spa", "jewelry", "fashion", "flowers"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "emotional/warm",
        "recommended_angles": ["Gifting ideas for mothers", "Appreciating working mothers", "Stories of motherly strength"],
        "hooks": [
            "She gave everything. Give her [product]",
            "The best mum deserves the best [product]",
            "This Mother's Day, [brand action] for the woman who matters most"
        ],
        "avoid": ["Forcing sales pitch without emotion"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 8. World Environment Day
    {
        "name": "World Environment Day",
        "name_hindi": "विश्व पर्यावरण दिवस",
        "date_type": "fixed",
        "fixed_month": 6,
        "fixed_day": 5,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["food", "agriculture"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "responsible/purposeful",
        "recommended_angles": ["CSR sustainability pledges", "Tips to reduce eco-impact", "Highlighting organic/eco products"],
        "hooks": [
            "Our commitment to the planet: [action]",
            "Small steps, big impact — this is what we do",
            "Building a greener [city] together"
        ],
        "avoid": ["Greenwashing statements with no proof"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 9. Independence Day
    {
        "name": "Independence Day",
        "name_hindi": "स्वतंत्रता दिवस",
        "name_gujarati": "સ્વતંત્રતા દિવસ",
        "name_tamil": "சுதந்திர தினம்",
        "name_marathi": "स्वातंत्र्य दिन",
        "name_bengali": "স্বাধীনতা দিবস",
        "date_type": "fixed",
        "fixed_month": 8,
        "fixed_day": 15,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["ALL"],
        "industries_medium": [],
        "industries_low": [],
        "tone": "patriotic",
        "recommended_angles": ["Celebrating freedom and pride", "Vocal for Local initiatives", "Empowering Indian communities"],
        "hooks": [
            "Proud to be Indian, proud to be from [city]",
            "Freedom to choose [product category]",
            "Made in India, made for India — [brand name]"
        ],
        "avoid": ["Generic flag posts with no brand connection"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 10. Raksha Bandhan
    {
        "name": "Raksha Bandhan",
        "name_hindi": "रक्षा बंधन",
        "date_type": "lunar",
        "fixed_month": 8,
        "fixed_day": None,
        "lunar_description": "lunar August",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "fashion", "jewelry", "sweets"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "warm/family",
        "recommended_angles": ["Sibling gift suggestions", "Celebrating unique sibling bonds", "Gourmet sweets baskets"],
        "hooks": [
            "The bond that never breaks — [brand value]",
            "Gift your sibling [product] this Raksha Bandhan",
            "Celebrate the bond with [brand name]"
        ],
        "avoid": ["Generic wishes"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 11. Janmashtami
    {
        "name": "Janmashtami",
        "name_hindi": "कृष्ण जन्माष्टमी",
        "date_type": "lunar",
        "fixed_month": 8,
        "fixed_day": None,
        "lunar_description": "lunar August",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["food", "events", "retail", "decoration"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "devotional/joyful",
        "recommended_angles": ["Traditional sweets recipes", "Festive home preparation", "Values of leadership and playfulness"],
        "hooks": [
            "Celebrate Janmashtami with [product]",
            "The spirit of Janmashtami lives in [brand value]"
        ],
        "avoid": ["Disrespectful jokes"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 12. Ganesh Chaturthi
    {
        "name": "Ganesh Chaturthi",
        "name_marathi": "गणेश चतुर्थी",
        "name_hindi": "गणेश चतुर्थी",
        "date_type": "lunar",
        "fixed_month": 9,
        "fixed_day": None,
        "lunar_description": "lunar August/September",
        "states_primary": ["Maharashtra", "Karnataka"],
        "states_secondary": ["ALL"],
        "industries_high": ["food", "events", "retail", "decoration", "hospitality"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "celebratory/auspicious",
        "recommended_angles": ["Welcoming the Lord of new beginnings", "Modak and traditional recipe guides", "Eco-friendly Ganpati idol makers"],
        "hooks": [
            "Ganpati Bappa Morya! And [brand action]",
            "Begin this auspicious season with [product]"
        ],
        "avoid": ["Forcing branding onto Ganpati idols"],
        "is_national": 0,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 13. Navratri
    {
        "name": "Navratri",
        "name_gujarati": "નવરાત્રી",
        "name_hindi": "नवरात्रि",
        "date_type": "lunar",
        "fixed_month": 10,
        "fixed_day": None,
        "lunar_description": "lunar October",
        "states_primary": ["Gujarat"],
        "states_secondary": ["Rajasthan", "Maharashtra"],
        "industries_high": ["fashion", "food", "events", "jewelry", "retail"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "celebratory",
        "recommended_angles": ["9 colors of Navratri fashion", "Fasting satvik snack menus", "Garba events and preparations"],
        "hooks": [
            "Nine nights of [brand value]",
            "Navratri special: [offer or product]",
            "Dress your best this Navratri with [product]"
        ],
        "avoid": ["Non-Gujarat brands forcing Garba references"],
        "is_national": 0,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 14. Dussehra
    {
        "name": "Dussehra",
        "name_hindi": "दशहरा",
        "name_bengali": "দশহরা",
        "date_type": "lunar",
        "fixed_month": 10,
        "fixed_day": None,
        "lunar_description": "lunar October",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["automobile", "retail", "real_estate", "electronics"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "victory/new beginnings",
        "recommended_angles": ["Auspicious day for purchases", "Conquering challenges and problems", "Evil-to-good B2B comparisons"],
        "hooks": [
            "Conquer [problem] this Dussehra",
            "Victory over [pain point] starts here",
            "New beginnings with [product] this Dussehra"
        ],
        "avoid": ["Generic victory templates"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 15. Diwali
    {
        "name": "Diwali",
        "name_hindi": "दिवाली",
        "name_gujarati": "દિવાળી",
        "name_tamil": "தீபாவளி",
        "name_marathi": "दिवाळी",
        "name_bengali": "দীপাবলি",
        "date_type": "lunar",
        "fixed_month": 11,
        "fixed_day": None,
        "lunar_description": "lunar October/November",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["ALL"],
        "industries_medium": [],
        "industries_low": [],
        "tone": "celebratory/prosperous",
        "recommended_angles": ["Spreading light and joy", "Diwali hamper gifting catalog", "Festive home transformations", "Premium client thank-yous"],
        "hooks": [
            "Light up [space/life/home] this Diwali",
            "This Diwali, gift [product] to those who matter",
            "The festival of lights calls for [product/action]",
            "Diwali wishes from [brand name] — and a gift for you: [offer]"
        ],
        "avoid": [
            "Generic diyas image with no brand connection",
            "Identical wishes to every other brand"
        ],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 16. Bhai Dooj
    {
        "name": "Bhai Dooj",
        "name_hindi": "भाई दूज",
        "date_type": "lunar",
        "fixed_month": 11,
        "fixed_day": None,
        "lunar_description": "2 days after Diwali",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "jewelry", "fashion"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "siblings/family",
        "recommended_angles": ["Gifts for brothers/sisters", "Expressing familial appreciation", "Sweets hampers and treats"],
        "hooks": [
            "Celebrate the sibling bond with [product]",
            "A special treat for your brother/sister"
        ],
        "avoid": ["Overly sentimental quotes"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 17. Christmas
    {
        "name": "Christmas",
        "name_hindi": "क्रिसमस",
        "date_type": "fixed",
        "fixed_month": 12,
        "fixed_day": 25,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "hospitality", "fashion", "education"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "joyful/giving",
        "recommended_angles": ["Year-end review and thanksgiving", "Gifts and holiday offers", "Corporate holiday wishes"],
        "hooks": [
            "'Tis the season for [product/offer]",
            "Merry Christmas from the [brand name] family",
            "The gift they actually want: [product]"
        ],
        "avoid": ["Generic Santa Claus graphics with no context"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 18. New Year
    {
        "name": "New Year",
        "name_hindi": "नव वर्ष",
        "date_type": "fixed",
        "fixed_month": 1,
        "fixed_day": 1,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["fitness", "finance", "education", "retail", "food"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "hopeful/fresh start",
        "recommended_angles": ["Setting goals and aspirations", "Year-in-review highlights", "Special New Year promotions"],
        "hooks": [
            "New year. New [product category].",
            "2026 goals: [audience aspiration] — we can help",
            "Here's to a [brand adjective] new year"
        ],
        "avoid": ["Generic resolutions"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 19. Uttarayan / Makar Sankranti
    {
        "name": "Uttarayan / Makar Sankranti",
        "name_gujarati": "ઉત્તરાયણ",
        "name_hindi": "मकर संक्रांति",
        "date_type": "fixed",
        "fixed_month": 1,
        "fixed_day": 14,
        "lunar_description": None,
        "states_primary": ["Gujarat"],
        "states_secondary": ["ALL"],
        "industries_high": ["food", "retail", "events"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "celebratory/harvest",
        "recommended_angles": ["Soaring high in business", "Kite festival food combos", "State-specific greetings"],
        "hooks": [
            "Uttarayan greetings from [city]!",
            "May your year soar as high as your kite",
            "Celebrate with [product] this Uttarayan"
        ],
        "avoid": ["Kite-flying puns that are overused"],
        "is_national": 0,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 20. Onam
    {
        "name": "Onam",
        "name_tamil": "ஓணம்",
        "date_type": "lunar",
        "fixed_month": 8,
        "fixed_day": None,
        "lunar_description": "lunar August/September",
        "states_primary": ["Kerala"],
        "states_secondary": [],
        "industries_high": ["food", "retail", "travel", "hospitality"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "harvest/community",
        "recommended_angles": ["Traditional Onam feast recipes", "Kerala ethnic attire guides", "Onam offers"],
        "hooks": [
            "Happy Onam from [brand name]",
            "Celebrate the harvest season with [product]"
        ],
        "avoid": ["Forcing Pookalam references outside Kerala"],
        "is_national": 0,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 21. Pongal
    {
        "name": "Pongal",
        "name_tamil": "பொங்கல்",
        "date_type": "fixed",
        "fixed_month": 1,
        "fixed_day": 14,
        "lunar_description": None,
        "states_primary": ["Tamil Nadu"],
        "states_secondary": [],
        "industries_high": ["food", "retail"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "harvest/gratitude",
        "recommended_angles": ["Savoring the harvest abundance", "Ethnic attire suggestions", "Community prosperity"],
        "hooks": [
            "Happy Pongal from [brand name]",
            "Harvest season calls for [product]"
        ],
        "avoid": ["Confusing with other harvest festivals"],
        "is_national": 0,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 22. Baisakhi
    {
        "name": "Baisakhi",
        "name_hindi": "बैसाखी",
        "date_type": "fixed",
        "fixed_month": 4,
        "fixed_day": 13,
        "lunar_description": None,
        "states_primary": ["Punjab", "Haryana"],
        "states_secondary": [],
        "industries_high": ["food", "retail", "agriculture"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "harvest/celebration",
        "recommended_angles": ["Harvest festivals of India", "Agribusiness support messages", "Bhangra dances and feasts"],
        "hooks": [
            "Happy Baisakhi wishes from [brand name]",
            "Celebrate harvest abundance with [product]"
        ],
        "avoid": ["Generic graphics"],
        "is_national": 0,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 23. Durga Puja
    {
        "name": "Durga Puja",
        "name_bengali": "দুর্গাপূজা",
        "name_hindi": "दुर्गा पूजा",
        "date_type": "lunar",
        "fixed_month": 10,
        "fixed_day": None,
        "lunar_description": "lunar October",
        "states_primary": ["West Bengal"],
        "states_secondary": [],
        "industries_high": ["fashion", "food", "retail"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "celebratory/cultural",
        "recommended_angles": ["Pandal hopping fashion guides", "Cultural storytelling and values", "Traditional Bengali culinary specials"],
        "hooks": [
            "Shubho Bijoya from [brand name]",
            "The grandest celebration of the year — [brand action]"
        ],
        "avoid": ["Misspelling Puja related terms"],
        "is_national": 0,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 24. World Social Media Day
    {
        "name": "World Social Media Day",
        "name_hindi": "विश्व सोशल मीडिया दिवस",
        "date_type": "fixed",
        "fixed_month": 6,
        "fixed_day": 30,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["marketing", "technology", "education", "media"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "professional/meta",
        "recommended_angles": ["How we connect with our community", "Behind-the-scenes content curation", "Evolution of social communication"],
        "hooks": [
            "Social media is how we connect with you — here's our story",
            "X years of [brand] on social media — here's what we learned"
        ],
        "avoid": ["Overusing standard social media logos"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 25. Father's Day
    {
        "name": "Father's Day",
        "name_hindi": "पितृ दिवस",
        "date_type": "lunar",
        "fixed_month": 6,
        "fixed_day": None,
        "lunar_description": "third Sunday June",
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["retail", "food", "fashion", "electronics", "fitness"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "warm/appreciative",
        "recommended_angles": ["Gifts fathers actually want", "Special thanks to mentors and fathers", "Fathers in business stories"],
        "hooks": [
            "Celebrate Dad with the ultimate [product]",
            "A special thanks to the dad who does it all"
        ],
        "avoid": ["Cliche tie and mustache templates"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 26. International Yoga Day
    {
        "name": "International Yoga Day",
        "name_hindi": "अंतर्राष्ट्रीय योग दिवस",
        "date_type": "fixed",
        "fixed_month": 6,
        "fixed_day": 21,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["fitness", "healthcare", "spa"],
        "industries_medium": ["ALL"],
        "industries_low": [],
        "tone": "peaceful/mindful",
        "recommended_angles": ["Mental health and wellness challenges", "Daily mindfulness tips for professionals", "Activewear and yoga props"],
        "hooks": [
            "Breathe in, stretch out, and find your balance with [brand name]",
            "Yoga Day challenge: take 5 minutes to [action]"
        ],
        "avoid": ["Generic stretch photos with no context"],
        "is_national": 1,
        "is_shopping_occasion": 0,
        "is_gifting_occasion": 0,
        "is_active": 1
    },
    # 27. International Men's Day
    {
        "name": "International Men's Day",
        "name_hindi": "अंतर्राष्ट्रीय पुरुष दिवस",
        "date_type": "fixed",
        "fixed_month": 11,
        "fixed_day": 19,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["fashion", "retail", "fitness", "grooming", "spa"],
        "industries_medium": ["finance", "technology"],
        "industries_low": [],
        "tone": "appreciative",
        "recommended_angles": ["Celebrating male role models", "Men's grooming and lifestyle packages", "Men's mental health awareness"],
        "hooks": [
            "Shining a light on the men who inspire us daily",
            "Gift the man in your life [product] this Men's Day"
        ],
        "avoid": ["Patronizing or cliché statements"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    },
    # 28. International Women's Day
    {
        "name": "International Women's Day",
        "name_hindi": "अंतर्राष्ट्रीय महिला दिवस",
        "date_type": "fixed",
        "fixed_month": 3,
        "fixed_day": 8,
        "lunar_description": None,
        "states_primary": [],
        "states_secondary": [],
        "industries_high": ["fashion", "retail", "beauty", "jewelry", "spa", "B2B"],
        "industries_medium": ["education", "finance", "healthcare"],
        "industries_low": [],
        "tone": "empowering/appreciative",
        "recommended_angles": ["Highlighting women leaders in your team", "Women-centric client gifts and deals", "Storytelling around grit and grace"],
        "hooks": [
            "Empowering women to [action/dream] today and every day",
            "Celebrating the power, grit, and grace of women around us"
        ],
        "avoid": ["Insincere pink-themed corporate platitudes"],
        "is_national": 1,
        "is_shopping_occasion": 1,
        "is_gifting_occasion": 1,
        "is_active": 1
    }
]

async def seed_festivals():
    """Seed the festivals table in SQLite with 28 predefined records."""
    db_path = get_db_path()
    print(f"Connecting to database at {db_path}...")
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        
        # Check if already seeded
        async with db.execute("SELECT COUNT(*) as count FROM festivals") as cursor:
            row = await cursor.fetchone()
            if row and row["count"] > 0:
                print(f"Already seeded ({row['count']} records found). Skipping.")
                return
                
        # Insert all records
        print("Seeding festivals into the database...")
        inserted_count = 0
        for item in FESTIVALS_DATA:
            item_id = str(uuid.uuid4())
            db_item = {"id": item_id}
            
            # Map values and serialize JSON fields
            for key, val in item.items():
                if key in [
                    "states_primary", "states_secondary", "industries_high", 
                    "industries_medium", "industries_low", "recommended_angles", 
                    "hooks", "avoid"
                ]:
                    db_item[key] = to_json(val)
                else:
                    db_item[key] = val
                    
            columns = ", ".join(db_item.keys())
            placeholders = ", ".join([f":{k}" for k in db_item.keys()])
            query = f"INSERT INTO festivals ({columns}) VALUES ({placeholders})"
            
            await db.execute(query, db_item)
            inserted_count += 1
            
        await db.commit()
        print(f"Seeded {inserted_count} festivals successfully.")

if __name__ == "__main__":
    asyncio.run(seed_festivals())
