import asyncio
import httpx

from app.config import settings
from app.providers.llm.exceptions import LLMProviderUnavailable


class GeminiProvider:

    def __init__(self):
        self.api_key = settings.gemini_api_key
        self.model = "gemini-2.5-flash"
        self.api_url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{self.model}:generateContent"
        )

    async def generate_text(self, prompt: str,json_mode: bool = False,) -> str:

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }

        if json_mode:
            payload["generationConfig"] = {
                "responseMimeType": "application/json"
            }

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
                        f"Gemini temporary failure: HTTP {response.status_code}"
                    )

                response.raise_for_status()

                data = response.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]

            except (httpx.TimeoutException, httpx.TransportError) as error:
                if attempt == 2:
                    raise LLMProviderUnavailable(
                        f"Gemini network failure: {error}"
                    ) from error

                await asyncio.sleep(2 ** attempt)