"""AI provider factory.

Returns the correct AI service (Gemini or Groq) based on the
AI_PROVIDER setting in .env.  All service files import from here
instead of importing GeminiService or GroqService directly.

Usage:
    from services.ai_provider import get_ai_service

    class MyService:
        def __init__(self):
            self.ai = get_ai_service()   # returns GeminiService or GroqService

    result = await self.ai.generate_json(prompt)
"""
import logging
from config import settings

logger = logging.getLogger(__name__)


def get_ai_service():
    """Return the active AI service instance based on AI_PROVIDER env var.

    Returns:
        GeminiService or GroqService — both expose identical
        generate(prompt) and generate_json(prompt) methods.

    Raises:
        ValueError: If AI_PROVIDER is set to an unknown value.
        ValueError: If the required API key for the chosen provider is missing.
    """
    provider = settings.AI_PROVIDER.lower()

    if provider == "gemini":
        from services.gemini import GeminiService
        logger.info("AI provider: Gemini (model: %s)", settings.GEMINI_MODEL)
        return GeminiService()

    elif provider == "groq":
        from services.groq_service import GroqService
        logger.info("AI provider: Groq (model: %s)", settings.GROQ_MODEL)
        return GroqService()

    else:
        raise ValueError(
            f"Unknown AI_PROVIDER '{settings.AI_PROVIDER}'. "
            "Valid options are: 'gemini' or 'groq'. "
            "Set this in your .env file."
        )
