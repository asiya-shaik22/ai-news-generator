from app.services.embedding_service import EmbeddingService
from app.services.llm_client import GeminiClient
from app.config import supabase_db


class IdeaGenerator:
    def __init__(self):
        self.gemini = GeminiClient()
        self.embedding_service = EmbeddingService()

    # --------------------------------------------------
    # SAVE ARTICLE INTO DB WITH VECTOR EMBEDDING
    # --------------------------------------------------
    async def save_article(self, article: dict) -> bool:
        try:
            title = (article.get("title") or "")[:500]
            summary = (article.get("summary") or "")[:4000]
            snippet = (article.get("snippet") or "")[:300]
            url = article.get("url")

            if not url:
                return False

            text_for_embedding = f"{title} {summary or snippet}".strip()

            embedding = await self.embedding_service.get_embedding(text_for_embedding)

            data = {
                "url": url,
                "title": title,
                "summary": summary,
                "snippet": snippet,
                "embedding": embedding
            }

            # insert article (skip duplicates safely)
            supabase_db.table("articles").upsert(data).execute()

            return True

        except Exception as e:
            print(f"[save_article] Failed to store article: {str(e)[:200]}")
            return False

    # --------------------------------------------------
    # BUILD LLM CONTEXT FROM RETRIEVED ARTICLES
    # --------------------------------------------------
    def build_context(self, articles: list[dict]) -> str:
        context_parts = []

        for article in articles:
            title = (article.get("title") or "").strip()
            summary = (article.get("summary") or "").strip()[:600]

            context_parts.append(
                f"Title: {title}\nSummary: {summary}"
            )

        return "\n\n".join(context_parts)

    # --------------------------------------------------
    # GENERATE FINAL NEWS IDEAS USING GEMINI
    # --------------------------------------------------
    async def generate_ideas_from_list(self, articles: list[dict]) -> list[str]:
        try:
            if not articles:
                return ["No relevant articles found"]

            context = self.build_context(articles)

            prompt = (
                "You are a smart news analyst.\n"
                "Based ONLY on the following real article summaries, generate 5 short, crisp, highly relevant news content ideas.\n"
                "Do not add unrelated topics.\n\n"
                f"{context}"
            )

            ideas_text = await self.gemini.generate_text(prompt)

            cleaned = []

            for line in ideas_text.split("\n"):
                line = line.strip()
                line = line.lstrip("0123456789.-• ").strip()

                if line and not line.lower().startswith("here are"):
                    cleaned.append(line)

            return cleaned[:5]

        except Exception as e:
            print("generate_ideas_from_list error:", str(e))
            return ["Idea generation failed"]