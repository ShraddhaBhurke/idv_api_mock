"""
Custom logging middleware for request/response tracking.
"""
import time
import logging
from fastapi import Request

logger = logging.getLogger(__name__)


async def log_requests(request: Request, call_next):
    """
    Middleware to log all incoming requests and responses.
    
    Args:
        request: Incoming request
        call_next: Next middleware/handler in chain
        
    Returns:
        Response from the handler
    """
    start = time.perf_counter()
    
    logger.info(
        f"[REQ] → {request.method} {request.url.path} "
        f"params={dict(request.query_params)}"
    )
    
    response = await call_next(request)
    
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        f"[REQ] ← {request.method} {request.url.path} "
        f"status={response.status_code} duration={duration_ms}ms"
    )
    
    return response
