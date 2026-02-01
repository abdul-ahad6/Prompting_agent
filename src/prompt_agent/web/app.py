"""FastAPI web application for Prompt Agent."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from prompt_agent import __version__
from prompt_agent.logging_config import setup_logging

# Initialize logging
setup_logging()

app = FastAPI(
    title="Prompt Agent API",
    description="AI agent for prompt engineering with chat interface",
    version=__version__,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
static_path = Path(__file__).parent / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/")
async def root():
    """Serve the main page."""
    index_file = static_path / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Prompt Agent API", "version": __version__}


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "version": __version__}


# Import routes
from prompt_agent.web import routes  # noqa

app.include_router(routes.router)
