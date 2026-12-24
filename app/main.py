from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.api.endpoints import router


app = FastAPI(title="AI-powered News Intelligence & Content Studio")

# CORS (safe for now, can restrict later)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router)

# Serve static files (CSS, JS if added later)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Serve frontend at root "/"
@app.get("/")
async def serve_frontend():
    return FileResponse("app/static/index.html")
