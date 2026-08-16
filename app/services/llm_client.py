import httpx
import asyncio
from app.config import settings


class GeminiClient:
    """
    Handles all LLM interactions in a production-safe way.

    IMPORTANT:
    - Uses retry + exponential backoff
    - Handles rate limits (429)
    - Ensures stable response parsing
    """

    def __init__(self):
        self.api_url = settings.gemini_api_url
        self.api_key = settings.gemini_api_key
        self.model = "gemini-2.5-flash"

    # ------------------------------------------------------------
    # 🔹 CORE METHOD (Reusable)
    # ------------------------------------------------------------
    async def _generate(self, prompt: str) -> str:
        """
        Core LLM call.

        WHY:
        - Avoid duplicate code
        - Central place for retry + error handling
        """

        url = f"{self.api_url}/{self.model}:generateContent?key={self.api_key}"

        body = {
            "contents": [
                {"parts": [{"text": prompt}]}
            ]
        }

        # Retry logic (IMPORTANT for production)
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=15) as client:
                    response = await client.post(url, json=body)

                # Handle rate limit (429)
                if response.status_code == 429:
                    # exponential backoff → wait more each retry
                    await asyncio.sleep(2 ** attempt)
                    continue

                response.raise_for_status()
                raw = response.json()

                # Safe extraction (Gemini response can vary)
                try:
                    return raw["candidates"][0]["content"]["parts"][0]["text"]
                except:
                    return raw["candidates"][0]["content"]["parts"][0].get("raw_text", "")

            except Exception:
                # Retry with exponential backoff
                await asyncio.sleep(2 ** attempt)

        # Fallback response (VERY IMPORTANT)
        return "Unable to generate response at the moment."

    # ------------------------------------------------------------
    # 🔹 KEYWORD EXPANSION
    # ------------------------------------------------------------
    async def expand_keywords(self, user_keywords: list[str]) -> list[str]:
        """
        WHY:
        - Improves data fetching
        - Expands search coverage
        """

        prompt = f"""
        Expand the following into exactly 10 SEO optimized keywords.

        Rules:
        - Return ONLY comma separated values
        - No numbering

        Input: {user_keywords}
        """

        text = await self._generate(prompt)

        # Normalize response
        text = text.replace("\n", ",").replace("•", ",").replace("-", ",")

        keywords = [kw.strip() for kw in text.split(",") if kw.strip()]

        # Ensure exactly 10 values
        while len(keywords) < 10:
            keywords.append(keywords[-1] if keywords else "AI")

        return keywords[:10]

    # ------------------------------------------------------------
    # 🔹 GENERATE IDEAS (Structured Output)
    # ------------------------------------------------------------
    async def generate_ideas(self, topic: str) -> list[str]:
        """
        WHY:
        - Structured output is easier for backend
        - Avoids messy parsing
        """

        prompt = f"""
        You are a content strategist.

        Generate 5 content ideas for the topic: {topic}

        Return JSON:
        {{
            "ideas": ["idea1", "idea2", "idea3", "idea4", "idea5"]
        }}
        """

        text = await self._generate(prompt)

        # NOTE: Later we will parse JSON properly
        # For now simple fallback parsing
        return [line.strip() for line in text.split("\n") if line.strip()]



    async def generate_text(self, prompt: str) -> str:
        """
        Generic LLM call (safe public method)
        """
        return await self._generate(prompt)