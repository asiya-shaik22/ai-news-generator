# app/config.py

"""
Central configuration using Pydantic Settings.

Handles:
- Gemini (LLM + embeddings)
- Supabase (DB)
- SerpAPI (data ingestion)
"""

from pydantic_settings import BaseSettings
from supabase import create_client


class Settings(BaseSettings):

    # -----------------------------
    # Gemini (LLM + Embeddings)
    # -----------------------------
    gemini_api_key: str
    gemini_api_url: str

    # -----------------------------
    # Supabase (DB)
    # -----------------------------
    supabase_url: str
    supabase_service_role_key: str   # 🔥 use only this for backend

    # -----------------------------
    # SerpAPI (Scraping)
    # -----------------------------
    serpapi_key: str
    serpapi_engine: str = "google_news"
    serpapi_region: str = "IN"
    serpapi_language: str = "en"
    openai_api_key: str

    class Config:
        env_file = ".env"


# 🔥 Load settings
settings = Settings()


# -----------------------------
# Supabase Client (SDK)
# -----------------------------
supabase_db = create_client(
    settings.supabase_url,
    settings.supabase_service_role_key
)