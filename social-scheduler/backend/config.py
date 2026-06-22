"""Configuration module for the Social Media Scheduler backend.

Loads environment variables from .env and exposes them as a settings object.
"""
import os
import logging
from dotenv import load_dotenv

# Set up simple logging for config loading
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load variables from .env if present
load_dotenv()

_VALID_PROVIDERS = {"gemini", "groq"}

class Settings:
    """Settings class containing application-wide configurations."""

    def __init__(self) -> None:
        """Initialize and validate settings from environment variables."""

        # ── AI Provider selection ────────────────────────────────────────────
        self.AI_PROVIDER: str = os.getenv("AI_PROVIDER", "groq").lower()
        if self.AI_PROVIDER not in _VALID_PROVIDERS:
            raise ValueError(
                f"AI_PROVIDER='{self.AI_PROVIDER}' is not valid. "
                f"Choose one of: {sorted(_VALID_PROVIDERS)}"
            )
        logger.info("AI_PROVIDER set to: %s", self.AI_PROVIDER)

        # ── Gemini settings ──────────────────────────────────────────────────
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

        if self.AI_PROVIDER == "gemini":
            if not self.GEMINI_API_KEY:
                logger.error("GEMINI_API_KEY is required when AI_PROVIDER=gemini")
                raise ValueError(
                    "GEMINI_API_KEY environment variable is required when AI_PROVIDER=gemini"
                )
            logger.info("Gemini key loaded (prefix: %s...)", self.GEMINI_API_KEY[:12])

        # ── Groq settings ────────────────────────────────────────────────────
        self.GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
        self.GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

        if self.AI_PROVIDER == "groq":
            if not self.GROQ_API_KEY:
                logger.error("GROQ_API_KEY is required when AI_PROVIDER=groq")
                raise ValueError(
                    "GROQ_API_KEY environment variable is required when AI_PROVIDER=groq. "
                    "Get a free key at https://console.groq.com/keys"
                )
            logger.info("Groq key loaded (prefix: %s...)", self.GROQ_API_KEY[:12])

        # ── General settings ─────────────────────────────────────────────────
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./scheduler.db")
        self.API_KEY: str = os.getenv("API_KEY", "poc-key-2024")
        self.APIFY_API_TOKEN: str = os.getenv("APIFY_API_TOKEN", "")

        # Parse DEBUG flag safely
        debug_val = os.getenv("DEBUG", "False").lower()
        self.DEBUG: bool = debug_val in ("true", "1", "t", "yes", "on")

settings = Settings()
