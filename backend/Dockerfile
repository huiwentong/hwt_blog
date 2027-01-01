FROM python:3.11-alpine

WORKDIR /app

# Install system dependencies (curl for healthcheck)
RUN apk add --no-cache curl

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Use the tested lockfile and its package URLs without resolving on the deploy host.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache

# Copy app code
COPY . .

# Expose port
EXPOSE 8000

# Run with uvicorn
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
