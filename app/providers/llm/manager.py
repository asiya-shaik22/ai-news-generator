
from app.providers.llm.gemini import GeminiProvider
from app.providers.llm.groq import GroqProvider


class LLMManager:

    def __init__(self):
        self.gemini = GeminiProvider()
        self.groq = GroqProvider()

    async def generate_text(self, prompt: str,json_mode: bool = False,) -> str:

        try:
            return await self.gemini.generate_text(prompt, json_mode=json_mode,)

        except Exception as gemini_error:
            print(f"Gemini failed: {gemini_error}")

        try:
            return await self.groq.generate_text(prompt, json_mode=json_mode,)

        except Exception as groq_error:
            raise RuntimeError(
                f"Both LLM providers failed. "
                f"Gemini: {gemini_error}. Groq: {groq_error}"
            ) from groq_error


