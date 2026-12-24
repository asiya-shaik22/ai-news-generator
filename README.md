# NewsForge AI

**AI-Powered News Intelligence and Content Creation Platform**

NewsForge AI discovers news articles, processes and stores them, uses Retrieval-Augmented Generation (RAG) to answer research questions, and generates content ideas and drafts using relevant news sources.

## Features

- **News Discovery:** Search news using Tavily and SerpAPI.
- **Article Ingestion:** Extract article content, remove duplicates, split content into chunks and generate embeddings.
- **AI Research:** Retrieve relevant article chunks using semantic similarity and generate source-supported answers.
- **Content Ideas:** Generate editorial angles, target audiences and content opportunities from ingested news.
- **Content Generation:** Create LinkedIn posts, X posts, blog articles and news briefs.
- **Draft Refinement:** Improve existing drafts using user feedback.
- **Source References:** Display supporting articles and original URLs.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL / Supabase |
| ORM | SQLAlchemy |
| Vector Search | pgvector |
| Embeddings | Gemini Embedding |
| LLM | Gemini, Groq fallback |
| News Discovery | Tavily, SerpAPI |
| Frontend | HTML, CSS, JavaScript |

## Architecture

```text
News Discovery
      |
Article Extraction
      |
Article Processing
      |
Text Chunking
      |
Embedding Generation
      |
PostgreSQL + pgvector
      |
RAG Retrieval
      |
LLM Generation
      |
  +---+----------+
  |              |
Research     Content Ideas
                 |
           Content Drafting
```

## Project Structure

```text
ai-news-generator/
├── app/
│   ├── api/
│   │   └── endpoints.py
│   ├── models/
│   ├── providers/
│   │   └── llm/
│   ├── services/
│   │   ├── news_service.py
│   │   ├── article_service.py
│   │   ├── embedding_service.py
│   │   └── rag_service.py
│   ├── static/
│   │   ├── index.html
│   │   ├── style.css
│   │   └── app.js
│   ├── config.py
│   ├── database.py
│   ├── main.py
│   └── schemas.py
├── requirements.txt
├── .env.example
└── README.md
```

## API Endpoints

Base URL: `/api/v1`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/dashboard` | Get recent articles |
| POST | `/news/discover` | Discover news |
| POST | `/news/ingest` | Ingest selected articles |
| GET | `/articles` | Get article library |
| POST | `/research` | Generate RAG-based research |
| POST | `/content/ideas` | Generate content ideas |
| POST | `/content/generate` | Generate or refine drafts |

## Setup Instructions

### Prerequisites

- Python 3.10+
- PostgreSQL with pgvector
- API credentials for the configured providers

### 1. Clone the repository

```bash
git clone https://github.com/asiya-shaik22/ai-news-generator.git
cd ai-news-generator
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example`.

Configure the database connection and required API keys for Gemini, Groq and news discovery providers.

### 5. Start the application

```bash
uvicorn app.main:app --reload
```

Open the application:

`http://localhost:8000`

API documentation:

`http://localhost:8000/docs`

## RAG Workflow

1. Receive a research query.
2. Generate its embedding.
3. Retrieve relevant article chunks using vector similarity.
4. Build context from retrieved articles.
5. Generate an answer using the configured LLM.
6. Validate the structured response and source IDs.
7. Return the answer with supporting article references.

## Project Objective

NewsForge AI demonstrates practical AI engineering through news ingestion, vector embeddings, semantic retrieval, RAG, modular LLM providers, structured generation and source-grounded content creation.

## Future Improvements

- Hybrid search and reranking.
- News clustering and trend detection.
- Improved citation-grounding evaluation.
- Content quality evaluation.
- Expanded article ingestion formats.