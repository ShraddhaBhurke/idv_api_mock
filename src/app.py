"""
FastAPI application factory.
Creates and configures the FastAPI app with all routes and middleware.
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from src.routers import health, customers
from src.middleware.logging import log_requests

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    
    Returns:
        FastAPI: Configured FastAPI application instance
    """
    app = FastAPI(
        title="ID&V API",
        description="FastAPI app for Fargate - Lambda functions",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom logging middleware
    app.middleware("http")(log_requests)

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            f"Unhandled error on {request.method} {request.url.path}: {exc}",
            exc_info=True
        )
        return JSONResponse(
            status_code=500,
            content={"error": str(exc)}
        )

    # Include routers
    app.include_router(health.router, tags=["Health"])
    app.include_router(customers.router, prefix="/customers", tags=["Customers"])
    # app.include_router(disputes.router, prefix="/disputes", tags=["Disputes"])

    return app
