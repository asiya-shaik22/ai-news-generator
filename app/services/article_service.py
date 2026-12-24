
import hashlib
import logging
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article
from app.models.article_chunk import ArticleChunk
from app.services.embedding_service import EmbeddingService
import httpx
from app.config import settings


logger = logging.getLogger(__name__)


class ArticleService:

    def __init__(self):
        self.embedding_service = EmbeddingService()

        # Chunk configuration
        self.chunk_size = 1200
        self.chunk_overlap = 200

    # --------------------------------------------------
    # PUBLICATION DATE
    # --------------------------------------------------

    @staticmethod
    def parse_published_at(value: str | None):

        if not value:
            return None

        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)

            return parsed

        except (ValueError, TypeError):
            # Providers can return relative dates such as "2 hours ago".
            return None

    # --------------------------------------------------
    # CONTENT HASH
    # --------------------------------------------------

    @staticmethod
    def generate_content_hash(content: str) -> str:

        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    # --------------------------------------------------
    # TEXT CHUNKING
    # --------------------------------------------------

    def split_into_chunks(self, content: str) -> list[str]:

        content = content.strip()

        if not content:
            return []

        chunks = []
        start = 0

        while start < len(content):

            end = start + self.chunk_size

            chunk = content[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= len(content):
                break

            start = end - self.chunk_overlap

        return chunks

    # --------------------------------------------------
    # CHECK EXISTING ARTICLES
    # --------------------------------------------------

    async def get_existing_urls(
        self,
        db: AsyncSession,
        urls: list[str],
    ) -> set[str]:

        if not urls:
            return set()

        result = await db.execute(
            select(Article.url).where(
                Article.url.in_(urls)
            )
        )

        return set(result.scalars().all())



    async def extract_articles(
        self,
        articles: list[dict],
    ) -> list[dict]:

        if not articles:
            return []

        processed = []
        urls_to_extract = []

        for article in articles:
            content = (article.get("content") or "").strip()

            if len(content) >= 500:
                article["content"] = content[:8000]
                processed.append(article)
            else:
                urls_to_extract.append(article)

        if urls_to_extract and settings.tavily_api_key:

            urls = [article["url"] for article in urls_to_extract]

            payload = {
                "api_key": settings.tavily_api_key,
                "urls": urls,
            }

            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    "https://api.tavily.com/extract",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()

            extracted_by_url = {
                item["url"]: item.get("raw_content", "")
                for item in data.get("results", [])
            }

            for article in urls_to_extract:
                content = extracted_by_url.get(
                    article["url"], ""
                ).strip()

                if len(content) >= 500:
                    article["content"] = content[:8000]
                    processed.append(article)

        return processed


    # --------------------------------------------------
    # SAVE ARTICLES, CHUNKS AND EMBEDDINGS
    # --------------------------------------------------

    async def save_articles(
        self,
        db: AsyncSession,
        articles: list[dict],
    ) -> dict:

        if not articles:
            return {
                "saved_count": 0,
                "skipped_count": 0,
                "article_ids": [],
            }

        try:

            # Prepare valid articles.
            valid_articles = []

            for article in articles:

                url = (
                    article.get("normalized_url")
                    or article.get("url")
                )

                title = article.get("title")
                content = (article.get("content") or "").strip()

                if not url or not title or not content:
                    continue

                valid_articles.append({
                    **article,
                    "normalized_url": url,
                    "content": content,
                })

            if not valid_articles:
                return {
                    "saved_count": 0,
                    "skipped_count": len(articles),
                    "article_ids": [],
                }

            # Check duplicates in one database query.
            urls = [
                article["normalized_url"]
                for article in valid_articles
            ]

            existing_urls = await self.get_existing_urls(
                db,
                urls,
            )

            new_articles = [
                article
                for article in valid_articles
                if article["normalized_url"] not in existing_urls
            ]

            skipped_count = (
                len(articles) - len(new_articles)
            )

            saved_ids = []

            for article_data in new_articles:

                content = article_data["content"]

                # Create article record.
                article = Article(
                    url=article_data["normalized_url"],
                    title=article_data["title"],
                    source_name=article_data.get("source_name"),
                    published_at=self.parse_published_at(
                        article_data.get("published_at")
                    ),
                    snippet=article_data.get("snippet"),
                    content=content,
                    content_hash=self.generate_content_hash(content),
                    provider=article_data.get("provider"),
                    raw_metadata={
                        "original_url": article_data.get("url"),
                    },
                )

                db.add(article)

                # Get article ID before creating its chunks.
                await db.flush()

                saved_ids.append(article.id)

                # Split article content.
                chunks = self.split_into_chunks(content)

                for index, chunk_text in enumerate(chunks):

                    # Generate vector for this chunk.
                    embedding = await self.embedding_service.get_embedding(
                        chunk_text,
                        task_type="RETRIEVAL_DOCUMENT",
                    )

                    chunk = ArticleChunk(
                        article_id=article.id,
                        chunk_index=index,
                        content=chunk_text,
                        embedding=embedding,
                    )

                    db.add(chunk)

            # Commit article and its chunks together.
            await db.commit()

            logger.info(
                "Article processing completed: %s saved, %s skipped",
                len(saved_ids),
                skipped_count,
            )

            return {
                "saved_count": len(saved_ids),
                "skipped_count": skipped_count,
                "article_ids": saved_ids,
            }

        except Exception:

            await db.rollback()

            logger.exception(
                "Failed to save articles and embeddings"
            )

            raise
