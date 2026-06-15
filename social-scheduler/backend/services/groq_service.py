"""Groq service module.

Wrapper around the Groq SDK (groq-python) using async HTTP calls,
with the same interface as GeminiService: generate() and generate_json().

Default model: llama-3.3-70b-versatile (configurable via GROQ_MODEL in .env).

Free tier limits (as of 2025):
  - 30 requests per minute (RPM)
  - 6000 tokens per minute (TPM) 
  - 14,400 requests per day (RPD)
"""
import asyncio
import json
import logging
from config import settings

logger = logging.getLogger(__name__)


class GroqUnavailableError(Exception):
    """Raised when the Groq service is not configured (no API key)."""
    pass


class GroqQuotaExhaustedError(Exception):
    """Raised when the Groq API returns a 429 rate-limit / quota error."""
    pass


class GroqService:
    """Service to interact with the Groq API.

    Provides the same interface as GeminiService so caption_service.py
    can swap providers without any changes.
    """

    def __init__(self) -> None:
        """Initialize the Groq client.

        Raises:
            GroqUnavailableError: If GROQ_API_KEY is not set in .env.
        """
        if not settings.GROQ_API_KEY:
            raise GroqUnavailableError(
                "GROQ_API_KEY is not set in .env. "
                "Get a free key at https://console.groq.com/keys"
            )

        # Import here so the server doesn't crash at startup if groq isn't installed
        try:
            from groq import AsyncGroq  # type: ignore
        except ImportError as exc:
            raise GroqUnavailableError(
                "The 'groq' package is not installed. "
                "Run: ./venv/bin/pip install groq"
            ) from exc

        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY)
        self.model_name = settings.GROQ_MODEL
        logger.info("GroqService initialized with model %s", self.model_name)

    async def generate(self, prompt: str, temperature: float = 1.0) -> str:
        """Call Groq to generate content with retry logic.

        Mirrors GeminiService.generate() exactly.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            The raw string content returned by the model.

        Raises:
            GroqQuotaExhaustedError: On a 429 rate-limit response.
            Exception: If all 3 attempts fail for other reasons.
        """
        logger.info("Generating content via Groq (model: %s)...", self.model_name)
        last_error = None
        # Use JSON mode when the prompt explicitly requests a JSON response
        use_json_mode = '"' in prompt and ('{' in prompt or '[' in prompt)

        for attempt in range(1, 4):
            try:
                call_kwargs = dict(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=2048,
                )
                if use_json_mode:
                    call_kwargs["response_format"] = {"type": "json_object"}

                response = await self.client.chat.completions.create(**call_kwargs)
                text = response.choices[0].message.content
                
                if response.usage:
                    logger.info(
                        "Groq Token Usage -> Prompt: %s, Completion: %s, Total: %s",
                        response.usage.prompt_tokens,
                        response.usage.completion_tokens,
                        response.usage.total_tokens
                    )
                
                if not text:
                    raise ValueError("Received empty response from Groq API")
                return text

            except Exception as e:
                error_str = str(e)

                # Detect 429 / RateLimitError — no point retrying
                if "429" in error_str or "rate_limit" in error_str.lower() or "RateLimitError" in type(e).__name__:
                    logger.error(
                        "Groq quota/rate-limit hit (429). Key starts with: %s...",
                        settings.GROQ_API_KEY[:12] if settings.GROQ_API_KEY else "N/A",
                    )
                    raise GroqQuotaExhaustedError(
                        "Groq API rate limit reached. "
                        "Free tier: 30 req/min, 6k tokens/min, 14.4k req/day. "
                        "Wait a moment or upgrade at https://console.groq.com"
                    ) from e

                last_error = e
                logger.warning(
                    "Groq API call attempt %d failed: %s. Retrying in 1 second...",
                    attempt,
                    error_str,
                )
                if attempt < 3:
                    await asyncio.sleep(1)

        logger.error("All 3 Groq API attempts failed.")
        raise last_error if last_error else Exception("Unknown error calling Groq API")

    async def generate_json(self, prompt: str, temperature: float = 1.0) -> dict:
        """Call Groq and parse the response as JSON.

        Mirrors GeminiService.generate_json() exactly, including
        markdown fence stripping.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            A dictionary parsed from the model's JSON response.

        Raises:
            GroqQuotaExhaustedError: On a 429 rate-limit response.
            ValueError: If the response is not valid JSON.
        """
        raw_text = await self.generate(prompt, temperature=temperature)
        cleaned = raw_text.strip()

        # Strip markdown code fences (e.g. ```json ... ``` or ``` ... ```)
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
            logger.error("Failed to parse JSON from Groq. Error: %s", str(e))
            logger.debug("Raw Groq response was: %s", raw_text)
            raise ValueError(
                f"Failed to parse JSON response from Groq. Parse Error: {str(e)}. "
                f"Raw response: {raw_text}"
            )

    async def generate_json_array(self, prompt: str, temperature: float = 1.0) -> list:
        """Call Groq and parse the response as a JSON array.

        Use this when the prompt explicitly asks for a JSON array (starts with [ ends with ]).

        NOTE: Groq's json_object response_format only supports objects, not arrays.
        To handle this, we append a wrapper instruction so Groq returns {"posts": [...]}
        and then unwrap the inner list before returning.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            A list parsed from the model's JSON response.

        Raises:
            GroqQuotaExhaustedError: On a 429 rate-limit response.
            ValueError: If the response is not a valid JSON array.
        """
        # Append wrapper instruction so Groq's json_object mode works with arrays
        wrapped_prompt = (
            prompt
            + '\n\nIMPORTANT: Wrap your JSON array in an object like this: '
            '{"posts": [ ...your array here... ]} '
            'Return ONLY this wrapper object. No markdown. No explanation.'
        )
        result = await self.generate_json(wrapped_prompt, temperature=temperature)

        # Unwrap — find the first list value in the returned object
        if isinstance(result, dict):
            for v in result.values():
                if isinstance(v, list):
                    logger.info("Groq generate_json_array: unwrapped array with %d items", len(v))
                    return v

        raise ValueError(
            f"Groq returned a JSON object but no array was found inside it. Got keys: {list(result.keys()) if isinstance(result, dict) else type(result)}"
        )
