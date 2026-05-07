FROM python:3.12-slim AS build

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

##############################################################################

FROM python:3.12-slim AS runtime

ARG UID=1000

ENV PYTHONUNBUFFERED=1 \
    UVICORN_HOST=0.0.0.0 \
    UVICORN_PORT=8080 \
    AWS_DEFAULT_REGION=us-east-1

WORKDIR /app

# Copy installed packages
COPY --from=build /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages

# Copy application
COPY --from=build --chown=${UID}:0 /app /app

# Use numeric UID directly (like working file)
USER ${UID}

# Simple entrypoint matching working pattern
ENTRYPOINT ["python", "-m", "uvicorn", "src.main:app"]
