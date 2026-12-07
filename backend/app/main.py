from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database.mongodb import close_db, get_client, init_db
from app.routes.assistant_router import router as assistant_router
from app.routes.auth_router import router as auth_router
from app.routes.documents_router import router as documents_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize MongoDB connection on startup and close cleanly on shutdown."""
    init_db()
    yield
    close_db()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(assistant_router)


@app.get("/api/health")
def health_check():
    """Health check endpoint verifying API and MongoDB Atlas status."""
    db_status = "connected"
    try:
        get_client().admin.command("ping")
    except Exception as exc:
        db_status = f"error: {exc}"

    gemini_ready = bool(
        settings.GEMINI_API_KEY
        and settings.GEMINI_API_KEY not in {"PASTE_YOUR_GEMINI_API_KEY_HERE", "your_gemini_api_key_here"}
    )
    return {
        "status": "ok",
        "database": db_status,
        "gemini_configured": gemini_ready,
    }


FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"
if FRONTEND_DIR.exists():
    @app.get("/")
    def root_redirect():
        return RedirectResponse(url="/pages/login.html")

    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
