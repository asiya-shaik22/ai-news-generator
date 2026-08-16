from fastapi import APIRouter, HTTPException
from app.config import supabase_db
from app.services.idea_generator import IdeaGenerator
from app.services.scraper import Scraper

router = APIRouter(prefix="/api/v1")


# --------------------------------------------------
# INGEST PIPELINE
# scrape -> embed -> store
# --------------------------------------------------
@router.post("/pipeline")
async def run_pipeline(keyword: str):
    try:
        if not keyword or not keyword.strip():
            raise HTTPException(status_code=400, detail="Keyword required")

        scraper = Scraper()
        idea = IdeaGenerator()

        articles = await scraper.search_and_scrape(keyword)

        if not articles:
            return {"message": "No articles found from scraper"}

        stored = 0

        for article in articles:
            ok = await idea.save_article(article)
            if ok:
                stored += 1

        return {
            "message": f"{stored} articles stored successfully"
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --------------------------------------------------
# RAG IDEA GENERATION
# query -> embedding -> vector search -> llm
# --------------------------------------------------
@router.get("/ideas")
async def generate_ideas(keyword: str):
    try:
        if not keyword or not keyword.strip():
            raise HTTPException(status_code=400, detail="Keyword required")

        idea = IdeaGenerator()

        query_embedding = await idea.embedding_service.get_embedding(keyword)

        result = supabase_db.rpc(
            "match_articles",
            {
                "query_embedding": query_embedding,
                "match_count": 5
            }
        ).execute()

        articles = result.data

        if not articles:
            return ["No relevant articles found"]

        return await idea.generate_ideas_from_list(articles)

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))