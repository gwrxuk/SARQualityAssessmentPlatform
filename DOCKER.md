# SAR QA Platform - Docker Guide

This guide explains how to use the SAR QA Platform with Docker.

## 📋 Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- At least 8GB RAM available for Docker

## 🚀 Quick Start

### 1. Build the Docker Image

```bash
# Build the main image
make build

# Or using docker directly
docker build -t sar-qa-platform:latest .
```

### 2. Set Up Data Directories

```bash
make setup
```

This creates:
```
data/
├── input/      # Place SAR files here
├── output/     # Analysis results
├── workspace/  # Working files
└── archive/    # Archived results
```

### 3. Run Analysis

```bash
# Place your SAR files in data/input/

# Analyze a single file
make analyze FILE=data/input/your_file.tif

# Or run interactively
make shell
sar-qa analyze /data/input/your_file.tif
```

## 📦 Available Commands

### Using Make

```bash
# Build
make build              # Build main image
make build-notebook     # Build Jupyter image
make build-all          # Build all images

# Run
make run                # Show help
make shell              # Interactive shell
make notebook           # Start Jupyter Lab (port 8888)
make reports            # View reports (port 8080)

# Analysis
make analyze FILE=<path>              # Analyze single file
make change BEFORE=<f1> AFTER=<f2>    # Change detection
make batch                            # Process all input files
make scan                             # List SAR files

# Development
make test               # Run tests
make sample-data        # Generate test data
make clean              # Remove Docker resources
```

### Using Docker Directly

```bash
# Basic analysis
docker run --rm -it \
  -v $(pwd)/data/input:/data/input:ro \
  -v $(pwd)/data/output:/data/output \
  sar-qa-platform:latest \
  analyze /data/input/image.tif

# Interactive shell
docker run --rm -it \
  -v $(pwd)/data:/data \
  --entrypoint /bin/bash \
  sar-qa-platform:latest

# Get file info
docker run --rm \
  -v /path/to/file.tif:/data/input/file.tif:ro \
  sar-qa-platform:latest \
  info /data/input/file.tif
```

### Using Docker Compose

```bash
# Start all services
docker-compose up -d

# Start with Jupyter
docker-compose --profile notebook up

# Start batch processing
docker-compose --profile batch up

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## 🔧 Services

### Main Service (`sar-qa`)
The primary analysis container.

```yaml
# docker-compose.yml
services:
  sar-qa:
    image: sar-qa-platform:latest
    volumes:
      - ./data/input:/data/input:ro
      - ./data/output:/data/output
```

### Jupyter Notebook (`sar-qa-notebook`)
Interactive analysis environment.

```bash
# Start Jupyter
docker-compose --profile notebook up sar-qa-notebook

# Access at http://localhost:8888
```

### Report Viewer (`report-viewer`)
Simple web server for viewing HTML reports.

```bash
# Start viewer
docker-compose --profile reports up report-viewer

# Access at http://localhost:8080
```

### Batch Worker (`sar-qa-worker`)
Process multiple files automatically.

```bash
# Run batch processing
docker-compose --profile batch up sar-qa-worker
```

## 📁 Volume Mounts

| Container Path | Purpose | Mode |
|----------------|---------|------|
| `/data/input` | SAR input files | Read-only |
| `/data/output` | Analysis outputs | Read-write |
| `/data/workspace` | Working directory | Read-write |
| `/data/archive` | Archived results | Read-write |
| `/app/config.yaml` | Configuration | Read-only |

## ⚙️ Configuration

### Environment Variables

```bash
# Logging
SAR_QA_LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR

# Directories (override defaults)
SAR_QA_INPUT_DIR=/data/input
SAR_QA_OUTPUT_DIR=/data/output
SAR_QA_WORKSPACE_DIR=/data/workspace

# Batch processing
SAR_QA_BATCH_MODE=true
SAR_QA_MAX_WORKERS=4
```

### Custom Configuration

Mount your own `config.yaml`:

```bash
docker run --rm -it \
  -v $(pwd)/my-config.yaml:/app/config.yaml:ro \
  -v $(pwd)/data:/data \
  sar-qa-platform:latest \
  analyze /data/input/image.tif
```

## 🔒 Resource Limits

Default limits in docker-compose.yml:

```yaml
deploy:
  resources:
    limits:
      cpus: '4'
      memory: 8G
    reservations:
      cpus: '1'
      memory: 2G
```

Adjust for your system:

```bash
# Run with custom memory limit
docker run --rm -it \
  --memory=16g \
  --cpus=8 \
  -v $(pwd)/data:/data \
  sar-qa-platform:latest analyze /data/input/large_file.tif
```

## 🧪 Testing

```bash
# Run tests in container
make test

# Or directly
docker run --rm \
  -v $(pwd):/app \
  sar-qa-platform:latest \
  python -m pytest tests/ -v
```

## 📊 Example Workflows

### Single File Analysis

```bash
# 1. Place file in input directory
cp /path/to/sentinel1.tif data/input/

# 2. Run analysis
make analyze FILE=data/input/sentinel1.tif

# 3. View report
open data/output/reports/QA-*.html
```

### Batch Processing

```bash
# 1. Place all files in input
cp /path/to/sar_files/*.tif data/input/

# 2. Run batch
make batch

# 3. Check summary
cat data/output/batch_summary.json
```

### Change Detection

```bash
# 1. Run detection
make change BEFORE=image_2023.tif AFTER=image_2024.tif

# 2. View results
ls data/output/
```

### Interactive Analysis

```bash
# 1. Start Jupyter
make notebook

# 2. Open browser to http://localhost:8888

# 3. Create new notebook and import:
from sar_qa.data import SARDataLoader
from sar_qa.analysis import QualityAnalyzer

loader = SARDataLoader()
dataset = loader.load('/data/input/image.tif')
```

## 🐛 Troubleshooting

### Permission Issues

```bash
# Fix permissions on data directory
sudo chown -R $(id -u):$(id -g) data/
```

### Out of Memory

```bash
# Increase Docker memory limit in Docker Desktop settings
# Or use swap:
docker run --memory=8g --memory-swap=16g ...
```

### GDAL Errors

```bash
# Check GDAL installation in container
docker run --rm sar-qa-platform:latest gdalinfo --version

# Verify file is readable
docker run --rm \
  -v /path/to/file.tif:/data/file.tif:ro \
  sar-qa-platform:latest \
  gdalinfo /data/file.tif
```

### Container Won't Start

```bash
# Check logs
docker logs sar-qa

# Verify image
docker run --rm sar-qa-platform:latest --version
```

## 🗑️ Cleanup

```bash
# Remove containers and images
make clean

# Remove output data
make clean-data

# Remove everything
make clean-all

# Docker system prune
docker system prune -a
```

## 📚 Additional Resources

- [Main README](README.md)
- [API Documentation](docs/api.md)
- [Configuration Guide](docs/configuration.md)

