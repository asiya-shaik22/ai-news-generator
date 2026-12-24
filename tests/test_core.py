
import os
from unittest.mock import AsyncMock, patch, MagicMock
import pytest

# Set required environment variables before importing application modules.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
os.environ.setdefault("GEMINI_API_KEY", "test-key")

from app.services.news_service import NewsService
from app.services.article_service import ArticleService
from app.services.embedding_service import EmbeddingService
from app.services.rag_service import RAGService


# --------------------------------------------------
# NEWS SERVICE
# --------------------------------------------------

def test_normalize_url_removes_tracking_parameters():
    url = "http://www.example.com/news?utm_source=google&id=10#top"

    result = NewsService.normalize_url(url)

    assert result == "https://example.com/news?id=10"


def test_normalize_url_rejects_invalid_url():
    assert NewsService.normalize_url("invalid-url") == ""


def test_deduplicate_news_results():
    service = NewsService()

    articles = [
        {"title": "News A", "url": "https://example.com/news"},
        {"title": "News A duplicate", "url": "https://www.example.com/news/"},
        {"title": "News B", "url": "https://example.com/another-news"},
    ]

    result = service.deduplicate_results(articles)

    assert len(result) == 2


def test_deduplicate_removes_articles_without_title():
    service = NewsService()

    articles = [
        {"title": "", "url": "https://example.com/news"},
        {"title": "Valid news", "url": "https://example.com/valid"},
    ]

    result = service.deduplicate_results(articles)

    assert len(result) == 1
    assert result[0]["title"] == "Valid news"


@pytest.mark.asyncio
async def test_fetch_news_returns_empty_for_blank_keyword():
    service = NewsService()

    result = await service.fetch_news("   ")

    assert result == []


# --------------------------------------------------
# ARTICLE SERVICE
# --------------------------------------------------

def test_article_content_hash():
    content = "AI technology is growing."

    result = ArticleService.generate_content_hash(content)

    assert len(result) == 64
    assert result == ArticleService.generate_content_hash(content)


def test_split_content_into_chunks():
    service = ArticleService()

    content = "A" * 2500
    chunks = service.split_into_chunks(content)

    assert len(chunks) == 3
    assert len(chunks[0]) == 1200
    assert len(chunks[1]) == 1200
    assert len(chunks[2]) == 500


def test_split_empty_content():
    service = ArticleService()

    assert service.split_into_chunks("   ") == []


def test_parse_valid_published_date():
    result = ArticleService.parse_published_at(
        "2026-12-24T10:30:00Z"
    )

    assert result is not None
    assert result.year == 2026


def test_parse_invalid_published_date():
    assert ArticleService.parse_published_at("invalid-date") is None


# --------------------------------------------------
# EMBEDDING SERVICE
# --------------------------------------------------

@pytest.mark.asyncio
async def test_embedding_rejects_empty_text():
    service = EmbeddingService()

    with pytest.raises(ValueError, match="Text cannot be empty"):
        await service.get_embedding("   ")

@pytest.mark.asyncio
async def test_embedding_returns_valid_vector():
    service = EmbeddingService()
    service.dimension = 3

    mock_response = MagicMock()
    mock_response.json.return_value = {
        "embedding": {"values": [0.1, 0.2, 0.3]}
    }
    mock_response.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_response)

    with patch(
        "app.services.embedding_service.httpx.AsyncClient"
    ) as client_class:

        client_class.return_value.__aenter__.return_value = mock_client

        result = await service.get_embedding("AI news")

    assert result == [0.1, 0.2, 0.3]
    assert len(result) == service.dimension
    
# --------------------------------------------------
# RAG SERVICE
# --------------------------------------------------

def test_build_context_creates_source_references():
    service = RAGService.__new__(RAGService)
    service.max_context_length = 12000

    chunks = [
        {
            "article_id": 1,
            "title": "AI News",
            "url": "https://example.com/ai",
            "source_name": "Example",
            "content": "AI is developing rapidly.",
        },
        {
            "article_id": 1,
            "title": "AI News",
            "url": "https://example.com/ai",
            "source_name": "Example",
            "content": "More information about AI.",
        },
        {
            "article_id": 2,
            "title": "Technology News",
            "url": "https://example.com/tech",
            "source_name": "Tech Example",
            "content": "Technology is changing.",
        },
    ]

    context, sources = service.build_context(chunks)

    assert "[Source 1]" in context
    assert "[Source 2]" in context
    assert len(sources) == 2


def test_build_context_handles_empty_chunks():
    service = RAGService.__new__(RAGService)

    context, sources = service.build_context([])

    assert context == ""
    assert sources == {}


@pytest.mark.asyncio
async def test_rag_returns_no_sources_when_nothing_retrieved():
    service = RAGService.__new__(RAGService)
    service.retrieve = AsyncMock(return_value=[])

    result = await service.generate_response(
        db=AsyncMock(),
        query="Latest AI developments",
    )

    assert result["answer"]
    assert result["sources"] == []


@pytest.mark.asyncio
async def test_rag_rejects_empty_query():
    service = RAGService.__new__(RAGService)
    service.embedding_service = AsyncMock()

    with pytest.raises(ValueError, match="Query cannot be empty"):
        await service.retrieve(
            db=AsyncMock(),
            query="   ",
        )
