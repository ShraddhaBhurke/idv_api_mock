"""
Health check endpoints.
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health():
    """
    Health check endpoint.
    
    Returns:
        Dictionary with health status
    """
    return {"status": "healthy"}
