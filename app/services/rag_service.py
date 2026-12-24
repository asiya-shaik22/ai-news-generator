
import logging
import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article
from app.models.article_chunk import ArticleChunk
from app.services.embedding_service import EmbeddingService
from app.providers.llm.manager import LLMManager
import re
from app.schemas import RAGLLMOutput

logger = logging.getLogger(__name__)


class RAGService:

    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.llm_manager = LLMManager()

        self.top_k = 5
        self.max_context_length = 12000

    # --------------------------------------------------
    # RETRIEVE RELEVANT ARTICLE CHUNKS
    # --------------------------------------------------

    async def retrieve(
        self,
        db: AsyncSession,
        query: str,
        top_k: int | None = None,
    ) -> list[dict]:

        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        # Convert user query into an embedding.
        query_embedding = await self.embedding_service.get_embedding(
            query.strip(),
            task_type="RETRIEVAL_QUERY",
        )

        limit = top_k or self.top_k

        # Cosine distance: lower distance means greater similarity.
        distance = ArticleChunk.embedding.cosine_distance(
            query_embedding
        )

        statement = (
            select(ArticleChunk, Article, distance.label("distance"))
            .join(
                Article,
                Article.id == ArticleChunk.article_id,
            )
            .order_by(distance)
            .limit(limit)
        )

        result = await db.execute(statement)
        rows = result.all()

        retrieved_chunks = []

        for chunk, article, distance_value in rows:

            retrieved_chunks.append({
                "chunk_id": chunk.id,
                "article_id": article.id,
                "title": article.title,
                "url": article.url,
                "source_name": article.source_name,
                "content": chunk.content,
                "similarity": round(
                    1 - float(distance_value), 4
                ),
            })

        logger.info(
            "Retrieved %s relevant chunks for query",
            len(retrieved_chunks),
        )

        return retrieved_chunks

    # --------------------------------------------------
    # BUILD CONTEXT
    # --------------------------------------------------

    def build_context(self, chunks: list[dict]) -> tuple[str, dict]:

        if not chunks:
            return "", {}

        context_parts = []
        source_map = {}
        source_ids = {}
        current_length = 0

        for chunk in chunks:
            article_id = chunk["article_id"]

            if article_id not in source_ids:
                source_id = len(source_ids) + 1
                source_ids[article_id] = source_id

                source_map[source_id] = {
                    "title": chunk["title"],
                    "url": chunk["url"],
                    "source_name": chunk["source_name"],
                }

            source_id = source_ids[article_id]

            source_context = (
                f"[Source {source_id}]\n"
                f"Title: {chunk['title']}\n"
                f"Publisher: {chunk['source_name']}\n"
                f"URL: {chunk['url']}\n"
                f"Content: {chunk['content']}\n"
            )

            if current_length + len(source_context) > self.max_context_length:
                if not context_parts:
                    logger.warning("First retrieved chunk exceeds context limit")
                break

            context_parts.append(source_context)
            current_length += len(source_context)

        # Remove sources that were not actually included in context.
        included_ids = set()

        for part in context_parts:
            match = re.search(r"\[Source (\d+)\]", part)
            if match:
                included_ids.add(int(match.group(1)))

        source_map = {
            source_id: source
            for source_id, source in source_map.items()
            if source_id in included_ids
        }

        return "\n".join(context_parts), source_map

    # --------------------------------------------------
    # GENERATE RESPONSE USING RETRIEVED CONTEXT
    # --------------------------------------------------

    async def generate_response(
        self,
        db: AsyncSession,
        query: str,
    ) -> dict:

        chunks = await self.retrieve(db=db, query=query)

        if not chunks:
            return {
                "query": query,
                "answer": (
                    "I couldn't find relevant information "
                    "in the available news articles."
                ),
                "sources": [],
            }

        context, source_map = self.build_context(chunks)

        prompt = f"""
    You are an AI news research assistant.

    Answer using ONLY the supplied article context.

    Rules:
    1. Do not invent facts, statistics or quotations.
    2. Support factual claims with relevant sources.
    3. Distinguish confirmed facts from proposals and opinions.
    4. Explicitly mention missing information.
    5. Do not use outside knowledge.
    6. Cite articles using [Source 1], [Source 2], etc.
    7. Return only source IDs included in the context.

    Return JSON with exactly:
    - answer: detailed research response.
    - source_ids: list of integer source references.

    Article Context:
    {context}

    User Request:
    {query}
    """

        raw_response = await self.llm_manager.generate_text(
            prompt,
            json_mode=True,
        )

        try:
            llm_output = RAGLLMOutput.model_validate_json(raw_response)
        except Exception as error:
            logger.exception("Invalid structured LLM response")
            raise ValueError(
                "The AI provider returned an invalid research response."
            ) from error

        valid_source_ids = list(dict.fromkeys(
            source_id
            for source_id in llm_output.source_ids
            if source_id in source_map
        ))

        answer = re.sub(
            r"\[Source\s+(\d+)\]",
            lambda match: (
                match.group(0)
                if int(match.group(1)) in valid_source_ids
                else ""
            ),
            llm_output.answer,
        )

        sources = [
            {
                "source_id": source_id,
                **source_map[source_id],
            }
            for source_id in valid_source_ids
        ]

        return {
            "query": query,
            "answer": answer,
            "sources": sources,
        }
    # --------------------------------------------------
    # GENERATE NEWS IDEAS
    # --------------------------------------------------

    async def generate_news_ideas(
    self,
    db: AsyncSession,
    topic: str,
) -> dict:

        chunks = await self.retrieve(
            db=db,
            query=topic,
            top_k=10,
        )

        if not chunks:
            return {
                "topic": topic,
                "ideas": [],
                "sources": [],
            }

        context, source_map = self.build_context(chunks)

        prompt = f"""
    You are an editorial strategist working for an AI news
    intelligence and content creation platform.

    Your task is to generate content opportunities based
    ONLY on the supplied news articles.

    Do NOT write a research report or summarize the articles.

    Identify five distinct and useful content ideas.

    For each idea provide:
    1. title: compelling content headline.
    2. angle: the unique perspective to explore.
    3. format: linkedin, blog, x_post or news_brief.
    4. audience: intended audience.
    5. reason: why this topic is worth covering.
    6. source_ids: supporting source reference numbers.

    Rules:
    - Every idea must have a distinct editorial angle.
    - Avoid repeating the same facts in different headlines.
    - Do not invent facts or claim something is original
    without evidence.
    - Distinguish facts from speculation.
    - Use only supplied sources.
    - Only return valid source references.
    - If evidence is insufficient, do not invent an idea.

    Return ONLY valid JSON:

    {{
        "ideas": [
            {{
                "title": "...",
                "angle": "...",
                "format": "linkedin",
                "audience": "...",
                "reason": "...",
                "source_ids": [1, 2]
            }}
        ]
    }}

    Article Context:
    {context}

    Topic:
    {topic}
    """

        raw_response = await self.llm_manager.generate_text(
            prompt,
            json_mode=True,
        )

        try:
            result = json.loads(raw_response)

            if not isinstance(result.get("ideas"), list):
                raise ValueError("Invalid ideas response")

        except Exception as error:
            logger.exception("Invalid content ideas response")
            raise ValueError(
                "The AI provider returned invalid content ideas."
            ) from error

        ideas = []

        for idea in result["ideas"]:
            if not isinstance(idea, dict):
                continue

            valid_ids = list(dict.fromkeys(
                source_id
                for source_id in idea.get("source_ids", [])
                if isinstance(source_id, int)
                and not isinstance(source_id, bool)
                and source_id in source_map
            ))

            if not valid_ids:
                continue

            ideas.append({
                "title": idea.get("title", ""),
                "angle": idea.get("angle", ""),
                "format": idea.get("format", "linkedin"),
                "audience": idea.get("audience", ""),
                "reason": idea.get("reason", ""),
                "source_ids": valid_ids,
            })

        used_ids = list(dict.fromkeys(
            source_id
            for idea in ideas
            for source_id in idea["source_ids"]
        ))

        sources = [
            {
                "source_id": source_id,
                **source_map[source_id],
            }
            for source_id in used_ids
        ]

        return {
            "topic": topic,
            "ideas": ideas,
            "sources": sources,
        }