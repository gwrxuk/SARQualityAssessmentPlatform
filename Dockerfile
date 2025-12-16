# SAR Quality Assessment Platform
# Multi-stage build for optimized image size

# =============================================================================
# Stage 1: Builder - Install dependencies and build package
# =============================================================================
FROM python:3.11-slim-bookworm AS builder

# Install build dependencies for GDAL and scientific packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    gfortran \
    libgdal-dev \
    gdal-bin \
    libgeos-dev \
    libproj-dev \
    libspatialindex-dev \
    libhdf5-dev \
    libnetcdf-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Set GDAL environment variables
ENV GDAL_CONFIG=/usr/bin/gdal-config
ENV CPLUS_INCLUDE_PATH=/usr/include/gdal
ENV C_INCLUDE_PATH=/usr/include/gdal

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip
RUN pip install --no-cache-dir --upgrade pip wheel setuptools

# Copy requirements first for better caching
COPY requirements.txt /tmp/requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Copy source code
COPY . /app
WORKDIR /app

# Install the package
RUN pip install --no-cache-dir -e .

# =============================================================================
# Stage 2: Runtime - Minimal image for running the application
# =============================================================================
FROM python:3.11-slim-bookworm AS runtime

# Labels
LABEL maintainer="SAR QA Platform"
LABEL description="SAR Imagery Analysis & Quality Assurance Platform"
LABEL version="1.0.0"

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    gdal-bin \
    libgdal32 \
    libgeos-c1v5 \
    libproj25 \
    libspatialindex6 \
    libhdf5-103-1 \
    libnetcdf19 \
    # For weasyprint PDF generation
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    # Fonts for reports
    fonts-liberation \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user for security
RUN groupadd --gid 1000 sarqa \
    && useradd --uid 1000 --gid sarqa --shell /bin/bash --create-home sarqa

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --from=builder /app /app
WORKDIR /app

# Create directories for data
RUN mkdir -p /data/input /data/output /data/workspace /data/archive \
    && chown -R sarqa:sarqa /data /app

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV SAR_QA_HOME=/app
ENV SAR_QA_DATA=/data

# Switch to non-root user
USER sarqa

# Default configuration
ENV SAR_QA_INPUT_DIR=/data/input
ENV SAR_QA_OUTPUT_DIR=/data/output
ENV SAR_QA_WORKSPACE_DIR=/data/workspace
ENV SAR_QA_ARCHIVE_DIR=/data/archive

# Expose volume mount points
VOLUME ["/data/input", "/data/output", "/data/workspace"]

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "from sar_qa import __version__; print(__version__)" || exit 1

# Default command - show help
ENTRYPOINT ["sar-qa"]
CMD ["--help"]

