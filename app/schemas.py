

from pydantic import BaseModel, Field

class TopicRequest(BaseModel):
    """
    Request for generating insights/ideas
    """
    topic: str = Field(..., min_length=2, max_length=200)

class Article(BaseModel):
    url: str
    title: str | None = None
    summary: str | None = None
    snippet: str | None = None


class IdeasResponse(BaseModel):
    ideas: list[str]


class InsightsResponse(BaseModel):
    insights: list[str]


class TrendsResponse(BaseModel):
    trends: list[str]