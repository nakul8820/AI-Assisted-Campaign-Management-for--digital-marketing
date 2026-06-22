"""Unified AI service module.

Wrapper around both Groq and Google Generative AI SDKs.
Configured via AI_PROVIDER in .env.
"""
import asyncio
import json
import logging
from typing import Any, Dict, List
from config import settings

logger = logging.getLogger(__name__)


class AIUnavailableError(Exception):
    """Raised when the AI service is not configured properly."""
    pass


class AIQuotaExhaustedError(Exception):
    """Raised when the AI API returns a 429 rate-limit / quota error."""
    pass


class AIService:
    """Service to interact with the chosen AI API (Gemini or Groq)."""

    def __init__(self) -> None:
        """Initialize the configured AI client."""
        self.provider = settings.AI_PROVIDER.lower()

        if self.provider == "gemini":
            if not settings.GEMINI_API_KEY:
                raise AIUnavailableError("GEMINI_API_KEY is not set in .env.")
            try:
                from google import genai
            except ImportError as exc:
                raise AIUnavailableError("The 'google-genai' package is not installed.") from exc
            
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model_name = settings.GEMINI_MODEL
            logger.info("AIService initialized with Gemini (model: %s)", self.model_name)

        elif self.provider == "groq":
            if not settings.GROQ_API_KEY:
                raise AIUnavailableError("GROQ_API_KEY is not set in .env.")
            try:
                from groq import AsyncGroq
            except ImportError as exc:
                raise AIUnavailableError("The 'groq' package is not installed.") from exc
                
            self.client = AsyncGroq(api_key=settings.GROQ_API_KEY)
            self.model_name = settings.GROQ_MODEL
            logger.info("AIService initialized with Groq (model: %s)", self.model_name)
            
            # Optionally initialize Gemini Vision client if API key is present
            if settings.GEMINI_API_KEY:
                try:
                    from google import genai
                    self.vision_client = genai.Client(api_key=settings.GEMINI_API_KEY)
                    logger.info("Gemini Vision client initialized alongside Groq.")
                except ImportError:
                    self.vision_client = None
            else:
                self.vision_client = None
        else:
            raise AIUnavailableError(f"Unknown AI_PROVIDER: {self.provider}")

    async def generate(self, prompt: str, temperature: float = 1.0) -> str:
        """Call AI provider to generate content with retry logic.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            The raw string content returned by the model.

        Raises:
            AIQuotaExhaustedError: On a 429 rate-limit response.
            Exception: If all 3 attempts fail for other reasons.
        """
        logger.info("Generating content via %s (model: %s)...", self.provider.title(), self.model_name)
        last_error = None
        use_json_mode = '"' in prompt and ('{' in prompt or '[' in prompt)

        for attempt in range(1, 4):
            try:
                if self.provider == "gemini":
                    from google.genai import errors as genai_errors
                    # Note: Gemini python SDK currently ignores temperature parameter via basic method in our existing implementation
                    # To keep it exact to the old interface, we pass it via config if we can, but previous didn't. 
                    # We'll just pass contents.
                    response = await self.client.aio.models.generate_content(
                        model=self.model_name,
                        contents=prompt,
                        # Gemini SDK uses GenerateContentConfig for temperature, but keeping it simple as before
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

                elif self.provider == "groq":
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

                # Detect 429 / RateLimitError / RESOURCE_EXHAUSTED
                if "429" in error_str or "rate_limit" in error_str.lower() or "RateLimitError" in type(e).__name__ or "RESOURCE_EXHAUSTED" in error_str:
                    logger.error(
                        "%s quota/rate-limit hit (429). Retrying after 20 seconds...", self.provider.title()
                    )
                    last_error = e
                    await asyncio.sleep(20)
                    continue

                last_error = e
                await asyncio.sleep(1.0 * attempt)
                logger.warning(
                    "%s API call attempt %d failed: %s. Retrying in 1 second...",
                    self.provider.title(),
                    attempt,
                    error_str,
                )
                if attempt < 3:
                    await asyncio.sleep(1)

        logger.error("All 3 %s API attempts failed.", self.provider.title())
        raise last_error if last_error else Exception(f"Unknown error calling {self.provider.title()} API")

    async def generate_json(self, prompt: str, temperature: float = 1.0) -> dict:
        """Call AI provider and parse the response as JSON.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            A dictionary parsed from the model's JSON response.

        Raises:
            AIQuotaExhaustedError: On a 429 rate-limit response.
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

        # Some models prepend brief sentences before the JSON object, let's locate the first '{'
        start_idx = cleaned.find("{")
        if start_idx != -1:
            cleaned = cleaned[start_idx:]
            
        # Strip trailing text after the last '}'
        end_idx = cleaned.rfind("}")
        if end_idx != -1:
            cleaned = cleaned[:end_idx+1]

        try:
            parsed = json.loads(cleaned)
            if not isinstance(parsed, dict):
                raise ValueError("Parsed JSON is not a dictionary object.")
            return parsed
        except (json.JSONDecodeError, ValueError) as e:
            logger.error("Failed to parse JSON from %s. Error: %s", self.provider.title(), str(e))
            logger.debug("Raw %s response was: %s", self.provider.title(), raw_text)
            raise ValueError(
                f"Failed to parse JSON response from {self.provider.title()}. Parse Error: {str(e)}. "
                f"Raw response: {raw_text}"
            )

    async def generate_json_array(self, prompt: str, temperature: float = 1.0) -> list:
        """Call AI provider and parse the response as a JSON array.

        Args:
            prompt: The formatted text prompt.
            temperature: The sampling temperature.

        Returns:
            A list parsed from the model's JSON response.

        Raises:
            AIQuotaExhaustedError: On a 429 rate-limit response.
            ValueError: If the response is not a valid JSON array.
        """
        # Append wrapper instruction so Groq's json_object mode works with arrays
        # (also helps Gemini structure its output)
        wrapped_prompt = (
            prompt
            + '\n\nIMPORTANT: Wrap your JSON array in an object like this: '
            '{"posts": [ ...your array here... ]} '
            'Return ONLY this wrapper object. No markdown. No explanation.'
        )
        
        result = await self.generate_json(wrapped_prompt, temperature=temperature)

        if isinstance(result, list):
            return result

        # Unwrap — find the first list value in the returned object
        if isinstance(result, dict):
            for v in result.values():
                if isinstance(v, list):
                    return v

        raise ValueError(
            f"{self.provider.title()} returned a JSON object but no array was found inside it. Got keys: {list(result.keys()) if isinstance(result, dict) else type(result)}"
        )
