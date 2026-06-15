"""Gemini service module.

Wrapper around the Google Generative AI SDK using the gemini-2.0-flash model,
with async invocation, automatic retries, and JSON cleaning/parsing.
"""
import asyncio
import json
import logging
from google import genai
from google.genai import errors as genai_errors
from config import settings

logger = logging.getLogger(__name__)


class QuotaExhaustedError(Exception):
    """Raised when the Gemini API quota is exhausted (429 RESOURCE_EXHAUSTED)."""
    pass


class GeminiService:
    """Service to interact with the Google Gemini API."""
    
    def __init__(self) -> None:
        """Initialize the Gemini SDK configuration."""
        if not settings.GEMINI_API_KEY:
            logger.error("GEMINI_API_KEY is not set.")
            raise ValueError("GEMINI_API_KEY is not configured.")
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.model_name = settings.GEMINI_MODEL
        logger.info("GeminiService initialized with model %s", self.model_name)

    async def generate(self, prompt: str) -> str:
        """Call Gemini to generate content with retry logic.
        
        Args:
            prompt: The formatted text prompt to send to Gemini.
            
        Returns:
            The raw string content returned by the model.
            
        Raises:
            QuotaExhaustedError: If the API returns a 429 quota error.
            Exception: If all 3 attempts to generate content fail for other reasons.
        """
        logger.info("Generating content via Gemini (model: %s)...", self.model_name)
        last_error = None
        
        for attempt in range(1, 4):
            try:
                # Call async method using client.aio
                response = await self.client.aio.models.generate_content(
                    model=self.model_name,
                    contents=prompt
                )
                
                if hasattr(response, 'usage_metadata') and response.usage_metadata:
                    logger.info(
                        "Gemini Token Usage -> Prompt: %s, Completion: %s, Total: %s",
                        response.usage_metadata.prompt_token_count,
                        response.usage_metadata.candidates_token_count,
                        response.usage_metadata.total_token_count
                    )
                
                if not response or not response.text:
                    raise ValueError("Received empty or invalid response text from Gemini API")
                return response.text

            except genai_errors.ClientError as e:
                # Detect 429 quota errors and surface them immediately (no retry)
                if e.status_code == 429 or "RESOURCE_EXHAUSTED" in str(e):
                    logger.error(
                        "Gemini quota exhausted (429). Key starts with: %s...",
                        settings.GEMINI_API_KEY[:12] if settings.GEMINI_API_KEY else "N/A"
                    )
                    raise QuotaExhaustedError(
                        "Gemini API quota exhausted. "
                        "The free-tier limit (15 req/min or 1500 req/day) has been reached. "
                        "Please wait or use a paid API key."
                    ) from e

                last_error = e
                logger.warning(
                    "Gemini API call attempt %d failed: %s. Retrying in 1 second...", 
                    attempt, 
                    str(e)
                )
                if attempt < 3:
                    await asyncio.sleep(1)

            except Exception as e:
                last_error = e
                logger.warning(
                    "Gemini API call attempt %d failed: %s. Retrying in 1 second...", 
                    attempt, 
                    str(e)
                )
                if attempt < 3:
                    await asyncio.sleep(1)
                    
        logger.error("All 3 attempts to call Gemini API failed.")
        raise last_error if last_error else Exception("Unknown error calling Gemini API")

    async def generate_json(self, prompt: str) -> dict:
        """Call Gemini to generate content, clean markdown fences, and parse the output as JSON.
        
        Args:
            prompt: The formatted text prompt to send to Gemini.
            
        Returns:
            A dictionary parsed from the Gemini JSON response.
            
        Raises:
            QuotaExhaustedError: If the API returns a 429 quota error.
            ValueError: If the response is not valid JSON.
        """
        raw_text = await self.generate(prompt)
        cleaned = raw_text.strip()
        
        # Strip markdown code blocks if present (e.g. ```json ... ``` or ``` ... ```)
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
            
        try:
            parsed = json.loads(cleaned)
            if not isinstance(parsed, dict):
                raise ValueError("Parsed JSON is not a dictionary object.")
            return parsed
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Failed to parse JSON response. Error: %s", str(e))
            logger.debug("Raw response was: %s", raw_text)
            # Raise ValueError containing the raw response as requested
            raise ValueError(
                f"Failed to parse JSON response from Gemini. Parse Error: {str(e)}. "
                f"Raw response: {raw_text}"
            )

    async def generate_json_array(self, prompt: str) -> list:
        """Call Gemini to generate content and parse the output as a JSON array.

        Use this when the prompt explicitly asks for a JSON array (starts with [ ends with ]).
        Mirrors generate_json() but validates a list instead of a dict.

        Args:
            prompt: The formatted text prompt.

        Returns:
            A list parsed from the Gemini JSON response.

        Raises:
            QuotaExhaustedError: If the API returns a 429 quota error.
            ValueError: If the response is not a valid JSON array.
        """
        raw_text = await self.generate(prompt)
        cleaned = raw_text.strip()

        # Strip markdown code fences if present
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()

        # Gemini sometimes wraps arrays in {"posts": [...]} — unwrap it
        if cleaned.startswith("{"):
            try:
                wrapper = json.loads(cleaned)
                for v in wrapper.values():
                    if isinstance(v, list):
                        return v
            except Exception:
                pass

        try:
            parsed = json.loads(cleaned)
            if not isinstance(parsed, list):
                raise ValueError("Parsed JSON is not an array.")
            return parsed
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Failed to parse JSON array response. Error: %s", str(e))
            logger.debug("Raw response was: %s", raw_text)
            raise ValueError(
                f"Failed to parse JSON array from Gemini. Parse Error: {str(e)}. "
                f"Raw response: {raw_text}"
            )
