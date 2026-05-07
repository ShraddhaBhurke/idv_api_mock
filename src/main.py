"""
Entry point for the Disputes API FastAPI application.
Run with: uvicorn main:app --reload
"""
import os
import sys
import logging
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

logger = logging.getLogger(__name__)

try:
    from src.app import create_app
    app = create_app()
    logger.info("Application created successfully")
except Exception as e:
    logger.error(f"Failed to create application: {e}", exc_info=True)
    raise

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True
    )
