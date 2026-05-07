# Disputes API - FastAPI Application

FastAPI application for handling customer disputes, replacing 6 individual Lambda functions with a single always-warm Fargate service.

## Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
2. Copy .env.example to .env and configure:

cp .env.example .env

3. Run the application:

uvicorn main:app --reload

Project Structure
* main.py - Application entry point

* src/ - Main application package
    * app.py - FastAPI app factory

    * config/ - Configuration and database setup

    * models/ - Pydantic models

    * routers/ - API endpoints

    * utils/ - Helper functions

    * middleware/ - Custom middleware


API Endpoints
    GET /health - Health check

    GET /customers/phone/{phoneNumber} - Get customer by phone

    POST /customers/verification - verify customer dob + mmn

    POST /customers/identification-lookup - identify customer by card no or account no + sort code or membership no

    POST /customers/send-otp - send otp on registered email

    POST /customers/verify-otp - Verify otp



---

### **src/__init__.py**
```python
"""IDV API - FastAPI application package."""
__version__ = "1.0.0"