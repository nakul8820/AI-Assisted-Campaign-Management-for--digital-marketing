"""Main entry point for the Social Media Scheduler API.

Configures application startup database creation, middleware, global error handling, and routing.
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routers.brands import router as brands_router
from routers.festivals import router as festivals_router
from routers.calendar import router as calendar_router
from routers.captions import router as captions_router
from routers.posts import router as posts_router
from routers.campaigns import router as campaigns_router
from routers.brand_context import router as brand_context_router
from routers.brand_key_dates import router as brand_key_dates_router

# Configure root logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("social-scheduler-api")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager that handles startup and shutdown logic."""
    logger.info("Starting up Social Media Scheduler API...")
    # Initialize the SQLite database and create tables
    try:
        await init_db()
        # Automatically seed the database if the festivals table is empty
        from scripts.seed_festivals import seed_festivals
        await seed_festivals()
        
        # Seed the demo brand for Communication Crafts
        try:
            from scripts.seed_demo_brand import seed_demo_brand
            await seed_demo_brand()
        except Exception as seed_err:
            logger.error("Failed to seed demo brand: %s", str(seed_err))
    except Exception as e:
        logger.critical("Failed to initialize database: %s", str(e), exc_info=True)
        raise e
    yield
    logger.info("Shutting down Social Media Scheduler API...")

app = FastAPI(
    title="Social Media Scheduler API",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS Middleware (Allow all origins for POC)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(brands_router)
app.include_router(festivals_router)
app.include_router(calendar_router)
app.include_router(captions_router)
app.include_router(posts_router)
app.include_router(campaigns_router, prefix="/campaigns", tags=["campaigns"])
app.include_router(brand_context_router)
app.include_router(brand_key_dates_router)

@app.get("/health", tags=["System"])
async def health_check() -> dict:
    """Return system health status."""
    return {"status": "ok", "version": "1.0.0"}

@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """Handle ValueErrors globally and return a 400 Bad Request."""
    logger.error("ValueError occurred for request %s %s: %s", request.method, request.url.path, str(exc))
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)}
    )

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle all uncaught exceptions globally and return a 500 Internal Server Error."""
    logger.error(
        "Unhandled error occurred for request %s %s: %s", 
        request.method, 
        request.url.path, 
        str(exc), 
        exc_info=True
    )
    return JSONResponse(
        status_code=500,
        content={"detail": f"An unexpected error occurred: {str(exc)}"}
    )
