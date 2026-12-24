
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


# ==================================================
# NEWS DISCOVERY
# ==================================================

class NewsDiscoverRequest(BaseModel):
    keyword: str = Field(min_length=2, max_length=200)


class ArticleCandidate(BaseModel):
    title: str
    url: str
    normalized_url: str | None = None
    snippet: str = ""
    content: str = ""
    source_name: str = ""
    published_at: str | None = None
    provider: Literal["tavily", "serpapi"]


class NewsDiscoverResponse(BaseModel):
    keyword: str
    articles: list[ArticleCandidate]
    total_found: int


# ==================================================
# NEWS INGESTION
# ==================================================

class NewsIngestRequest(BaseModel):
    articles: list[ArticleCandidate] = Field(
        min_length=1,
        max_length=6,
    )


class NewsIngestResponse(BaseModel):
    saved_count: int
    skipped_count: int
    failed_count: int
    message: str


# ==================================================
# ARTICLES / DASHBOARD
# ==================================================

class ArticleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    url: str
    source_name: str | None = None
    published_at: datetime | None = None
    snippet: str | None = None


class ArticleListResponse(BaseModel):
    articles: list[ArticleResponse]
    page: int
    page_size: int
    has_more: bool


class DashboardResponse(BaseModel):
    recent_articles: list[ArticleResponse]


# ==================================================
# RAG RESEARCH
# ==================================================

class ResearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=2000)


class ResearchSource(BaseModel):
    source_id: int
    title: str
    url: str
    source_name: str | None = None


class ResearchResponse(BaseModel):
    query: str
    answer: str
    sources: list[ResearchSource]


# ==================================================
# CONTENT IDEAS
# ==================================================

class ContentIdea(BaseModel):
    title: str
    angle: str
    format: Literal[
        "linkedin",
        "x_post",
        "blog",
        "news_brief",
    ]
    audience: str
    reason: str
    source_ids: list[int]

class ContentIdeasRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)

class ContentIdeasResponse(BaseModel):
    topic: str
    ideas: list[ContentIdea]
    sources: list[ResearchSource]


# ==================================================
# CONTENT GENERATION
# ==================================================

class ContentGenerateRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)

    format: Literal[
        "linkedin",
        "x_post",
        "blog",
        "news_brief",
    ]

    tone: Literal[
        "professional",
        "conversational",
        "analytical",
    ] = "professional"

    instructions: str | None = Field(
        default=None,
        max_length=2000,
    )

    previous_draft: str | None = None

    feedback: str | None = Field(
        default=None,
        max_length=2000,
    )


class ContentGenerateResponse(BaseModel):
    draft: str
    format: str
    sources: list[ResearchSource]


# ==================================================
# INTERNAL LLM RESPONSE VALIDATION
# ==================================================

class RAGLLMOutput(BaseModel):
    answer: str = Field(min_length=20)
    source_ids: list[int] = Field(default_factory=list)
