
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.article import Article

from app.schemas import (
    ArticleListResponse,
    ArticleResponse,
    ContentGenerateRequest,
    ContentGenerateResponse,
    ContentIdeasRequest,
    ContentIdeasResponse,
    DashboardResponse,
    NewsDiscoverRequest,
    NewsDiscoverResponse,
    NewsIngestRequest,
    NewsIngestResponse,
    ResearchRequest,
    ResearchResponse,
)

from app.services.news_service import NewsService
from app.services.article_service import ArticleService
from app.services.rag_service import RAGService


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["AI News"])


news_service = NewsService()
article_service = ArticleService()
rag_service = RAGService()


# ==================================================
# 1. DASHBOARD
# ==================================================

@router.get(
    "/dashboard",
    response_model=DashboardResponse,
)
async def get_dashboard(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Article)
        .order_by(desc(Article.created_at))
        .limit(6)
    )

    articles = result.scalars().all()

    return DashboardResponse(
        recent_articles=[
            ArticleResponse.model_validate(
                article,
                from_attributes=True,
            )
            for article in articles
        ]
    )


# ==================================================
# 2. DISCOVER NEWS
# ==================================================

@router.post(
    "/news/discover",
    response_model=NewsDiscoverResponse,
)
async def discover_news(
    request: NewsDiscoverRequest,
):
    try:
        articles = await news_service.fetch_news(
            request.keyword
        )

        return NewsDiscoverResponse(
            keyword=request.keyword,
            articles=articles,
            total_found=len(articles),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        )

    except Exception:
        logger.exception("News discovery failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to discover news articles.",
        )


# ==================================================
# 3. INGEST SELECTED NEWS
# ==================================================

@router.post(
    "/news/ingest",
    response_model=NewsIngestResponse,
)
async def ingest_news(
    request: NewsIngestRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        submitted_articles = [
            article.model_dump()
            for article in request.articles
        ]

        extracted_articles = (
            await article_service.extract_articles(
                submitted_articles
            )
        )

        failed_count = (
            len(submitted_articles) - len(extracted_articles)
        )

        result = await article_service.save_articles(
            db,
            extracted_articles,
        )

        return NewsIngestResponse(
            saved_count=result["saved_count"],
            skipped_count=result["skipped_count"],
            failed_count=failed_count,
            message="News ingestion completed successfully.",
        )

    except Exception:
        logger.exception("News ingestion failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to ingest selected articles.",
        )


# ==================================================
# 4. ARTICLE LIBRARY
# ==================================================

@router.get(
    "/articles",
    response_model=ArticleListResponse,
)
async def get_articles(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    offset = (page - 1) * page_size

    result = await db.execute(
        select(Article)
        .order_by(desc(Article.created_at))
        .offset(offset)
        .limit(page_size + 1)
    )

    records = result.scalars().all()

    has_more = len(records) > page_size
    articles = records[:page_size]

    return ArticleListResponse(
        articles=[
            ArticleResponse.model_validate(
                article,
                from_attributes=True,
            )
            for article in articles
        ],
        page=page,
        page_size=page_size,
        has_more=has_more,
    )


# ==================================================
# 5. AI RESEARCH
# ==================================================

@router.post(
    "/research",
    response_model=ResearchResponse,
)
async def research(
    request: ResearchRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await rag_service.generate_response(
            db=db,
            query=request.query,
        )

        return ResearchResponse(
            query=request.query,
            task="research",
            answer=result["answer"],
            sources=result.get("sources", []),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("RAG research failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to complete research.",
        )


# ==================================================
# 6. CONTENT IDEAS
# ==================================================

@router.post(
    "/content/ideas",
    response_model=ContentIdeasResponse,
)
async def generate_content_ideas(
    request: ContentIdeasRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await rag_service.generate_news_ideas(
            db=db,
            topic=request.topic,
        )

        return ContentIdeasResponse(
            topic=result["topic"],
            ideas=result["ideas"],
            sources=result.get("sources", []),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("Content idea generation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate content ideas.",
        )


# ==================================================
# 7. CONTENT GENERATION / REGENERATION
# ==================================================

@router.post(
    "/content/generate",
    response_model=ContentGenerateResponse,
)
async def generate_content(
    request: ContentGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        query = f"""
Create a {request.format} using relevant information
from the available news articles.

Topic: {request.topic}
Tone: {request.tone}

Additional instructions:
{request.instructions or "None"}

Previous draft:
{request.previous_draft or "None"}

User feedback for revision:
{request.feedback or "None"}

If a previous draft and feedback are supplied,
revise the previous draft according to that feedback.

Use factual information supported by retrieved sources.
Do not invent facts or statistics.
Return only the finished content draft.
"""

        result = await rag_service.generate_response(
            db=db,
            query=query,
        )

        return ContentGenerateResponse(
            draft=result["answer"],
            format=request.format,
            sources=result.get("sources", []),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("Content generation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate content.",
        )
