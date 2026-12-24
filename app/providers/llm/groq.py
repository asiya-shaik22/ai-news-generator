import asyncio
import httpx

from app.config import settings
from app.providers.llm.exceptions import LLMProviderUnavailable


class GroqProvider:

    def __init__(self):
        self.api_key = settings.groq_api_key
        self.model = "openai/gpt-oss-120b"
        self.api_url = "https://api.groq.com/openai/v1/chat/completions"

        if not self.api_key:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        
    async def generate_text(self, prompt: str, json_mode: bool = False,) -> str:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }

        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    response = await client.post(
                        self.api_url,
                        headers=headers,
                        json=payload,
                    )

                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt < 2:
                        await asyncio.sleep(2 ** attempt)
                        continue

                    raise LLMProviderUnavailable(
                        f"Groq temporary failure: HTTP {response.status_code}"
                    )

                response.raise_for_status()

                data = response.json()
                return data["choices"][0]["message"]["content"]

            except (httpx.TimeoutException, httpx.TransportError) as error:
                if attempt == 2:
                    raise LLMProviderUnavailable(
                        f"Groq network failure: {error}"
                    ) from error

                await asyncio.sleep(2 ** attempt)