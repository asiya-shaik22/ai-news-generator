
import logging
from urllib.parse import (
    urlparse,
    urlunparse,
    parse_qsl,
    urlencode,
)

import httpx

from app.config import settings


logger = logging.getLogger(__name__)


class NewsService:

    TAVILY_SEARCH_BASE = "https://api.tavily.com/search"
    SERPAPI_BASE = "https://serpapi.com/search.json"

    def __init__(self):
        self.tavily_api_key = settings.tavily_api_key
        self.serpapi_key = settings.serpapi_key

        self.timeout = 30
        self.max_candidates = 10
        self.min_articles = 4
        self.max_articles = 6

    # --------------------------------------------------
    # URL NORMALIZATION
    # --------------------------------------------------

    @staticmethod
    def normalize_url(url: str) -> str:

        if not url:
            return ""

        try:
            parsed = urlparse(url.strip())

            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                return ""

            hostname = parsed.netloc.lower()

            if hostname.startswith("www."):
                hostname = hostname[4:]

            # Remove common tracking parameters.
            tracking_params = {
                "utm_source",
                "utm_medium",
                "utm_campaign",
                "utm_term",
                "utm_content",
                "fbclid",
                "gclid",
            }

            query_params = [
                (key, value)
                for key, value in parse_qsl(parsed.query)
                if key.lower() not in tracking_params
            ]

            normalized = parsed._replace(
                scheme="https",
                netloc=hostname,
                query=urlencode(query_params),
                fragment="",
            )

            result = urlunparse(normalized)

            return result.rstrip("/")

        except (ValueError, TypeError):
            return ""

    # --------------------------------------------------
    # SOURCE NAME
    # --------------------------------------------------

    @staticmethod
    def get_source_name(url: str) -> str | None:

        try:
            hostname = urlparse(url).netloc.lower()

            if hostname.startswith("www."):
                hostname = hostname[4:]

            return hostname or None

        except (ValueError, TypeError):
            return None

    # --------------------------------------------------
    # TAVILY SEARCH
    # --------------------------------------------------

    async def search_tavily(self, keyword: str) -> list[dict]:

        if not self.tavily_api_key:
            return []

        payload = {
            "api_key": self.tavily_api_key,
            "query": keyword,
            "topic": "news",
            "search_depth": "basic",
            "max_results": self.max_candidates,
            "include_answer": False,
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:

                response = await client.post(
                    self.TAVILY_SEARCH_BASE,
                    json=payload,
                )

                response.raise_for_status()
                data = response.json()

            articles = []

            for item in data.get("results", []):

                url = item.get("url", "")
                normalized_url = self.normalize_url(url)

                if not normalized_url:
                    continue

                articles.append({
                    "title": item.get("title", "").strip(),
                    "url": url,
                    "normalized_url": normalized_url,
                    "snippet": (item.get("content") or "")[:500],
                    "content": item.get("content") or "",
                    "source_name": self.get_source_name(url),
                    "published_at": item.get("published_date"),
                    "provider": "tavily",
                })

            return articles

        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Tavily search failed: %s", exc)
            return []

    # --------------------------------------------------
    # SERPAPI SEARCH
    # --------------------------------------------------

    async def search_serpapi(self, keyword: str) -> list[dict]:

        if not self.serpapi_key:
            return []

        params = {
            "engine": "google_news",
            "q": keyword,
            "api_key": self.serpapi_key,
            "gl": "in",
            "hl": "en",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:

                response = await client.get(
                    self.SERPAPI_BASE,
                    params=params,
                )

                response.raise_for_status()
                data = response.json()

            articles = []

            for item in data.get("news_results", []):

                url = item.get("link", "")
                normalized_url = self.normalize_url(url)

                if not normalized_url:
                    continue

                source = item.get("source") or {}

                if isinstance(source, dict):
                    source_name = source.get("name")
                else:
                    source_name = str(source) if source else None

                articles.append({
                    "title": (item.get("title") or "").strip(),
                    "url": url,
                    "normalized_url": normalized_url,
                    "snippet": (item.get("snippet") or "")[:500],
                    "content": "",
                    "source_name": (
                        source_name or self.get_source_name(url)
                    ),
                    "published_at": item.get("date"),
                    "provider": "serpapi",
                })

            return articles

        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("SerpAPI search failed: %s", exc)
            return []

    # --------------------------------------------------
    # DEDUPLICATION
    # --------------------------------------------------

    def deduplicate_results(
        self,
        articles: list[dict],
    ) -> list[dict]:

        unique_articles = []
        seen_urls = set()

        for article in articles:

            normalized_url = (
                article.get("normalized_url")
                or self.normalize_url(article.get("url", ""))
            )

            title = (article.get("title") or "").strip()

            if not normalized_url or not title:
                continue

            if normalized_url in seen_urls:
                continue

            article["normalized_url"] = normalized_url

            seen_urls.add(normalized_url)
            unique_articles.append(article)

        return unique_articles

    # --------------------------------------------------
    # PUBLIC NEWS DISCOVERY METHOD
    # --------------------------------------------------

    async def fetch_news(self, keyword: str) -> list[dict]:

        keyword = keyword.strip()

        if not keyword:
            return []

        # Tavily is the primary provider.
        tavily_results = await self.search_tavily(keyword)

        results = self.deduplicate_results(tavily_results)

        # Use SerpAPI only when Tavily returns insufficient results.
        if len(results) < self.min_articles:

            serpapi_results = await self.search_serpapi(keyword)

            results = self.deduplicate_results(
                results + serpapi_results
            )

        final_results = results[:self.max_articles]

        logger.info(
            "News discovery completed for '%s': %s candidates",
            keyword,
            len(final_results),
        )

        return final_results
