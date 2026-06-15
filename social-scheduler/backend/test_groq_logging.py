import asyncio
import os
import sys
from dotenv import load_dotenv

load_dotenv()

from groq import AsyncGroq

async def main():
    client = AsyncGroq()
    response = await client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": "Hello, generate a tiny JSON: {\"hello\": \"world\"}"}],
        response_format={"type": "json_object"}
    )
    print("Response usage:", response.usage)
    if response.usage:
        print("Prompt tokens:", response.usage.prompt_tokens)
        print("Completion tokens:", response.usage.completion_tokens)
        print("Total tokens:", response.usage.total_tokens)
    else:
        print("No usage metadata returned.")

if __name__ == "__main__":
    asyncio.run(main())
