# Build stage
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY pyproject.toml .
COPY README.md .

# Create source directory structure for editable install
RUN mkdir -p src/open_sre && touch src/open_sre/__init__.py

# Install dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# Final stage
FROM python:3.12-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install kubectl (direct binary download)
RUN curl -fsSL "https://dl.k8s.io/release/v1.32.0/bin/linux/$(dpkg --print-architecture)/kubectl" -o /usr/local/bin/kubectl \
    && chmod +x /usr/local/bin/kubectl || echo "kubectl install failed, continuing..."

# Install Helm
RUN curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash || echo "helm install failed, continuing..."

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash appuser

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy source code and config
COPY src/ ./src/
COPY agents/ ./agents/
COPY pyproject.toml .
COPY README.md .

# Set ownership
RUN chown -R appuser:appuser /app

# Create .kube directory for config mounting
RUN mkdir -p /home/appuser/.kube \
    && chown -R appuser:appuser /home/appuser

USER appuser

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1

# Run uvicorn
CMD ["uvicorn", "open_sre.main:app", "--host", "0.0.0.0", "--port", "8080"]
