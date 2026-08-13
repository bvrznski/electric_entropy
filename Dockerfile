# Dockerfile for Electric Entropy - Product Catalog System

FROM python:3.10-slim

WORKDIR /app

# Install system dependencies for SQLite
RUN apt-get update && apt-get install -y --no-install-recommends \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user for security
RUN useradd -m -u 1000 appuser
USER appuser

# Copy application code
COPY src/ ./src/
COPY data/ ./data/

# Expose HTTP API port (optional)
EXPOSE 8080

# Default command: show help
CMD ["python", "-m", "src.cli", "--help"]