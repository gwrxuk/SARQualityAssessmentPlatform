# SAR QA Platform - Makefile
# Docker and development commands

.PHONY: help build run shell analyze clean test notebook reports batch

# Default target
help:
	@echo "SAR QA Platform - Docker Commands"
	@echo ""
	@echo "Build Commands:"
	@echo "  make build          Build Docker image"
	@echo "  make build-notebook Build Jupyter notebook image"
	@echo "  make build-all      Build all images"
	@echo ""
	@echo "Run Commands:"
	@echo "  make run            Run container (shows help)"
	@echo "  make shell          Start interactive shell"
	@echo "  make notebook       Start Jupyter Lab server"
	@echo "  make reports        Start report viewer (port 8080)"
	@echo ""
	@echo "Analysis Commands:"
	@echo "  make analyze FILE=<path>           Analyze a SAR file"
	@echo "  make change BEFORE=<f1> AFTER=<f2> Run change detection"
	@echo "  make batch                         Process all files in input/"
	@echo "  make scan                          Scan input directory"
	@echo ""
	@echo "Development Commands:"
	@echo "  make test           Run tests"
	@echo "  make lint           Run linter"
	@echo "  make clean          Remove containers and images"
	@echo "  make clean-data     Remove output data"
	@echo ""
	@echo "Setup Commands:"
	@echo "  make setup          Create data directories"
	@echo "  make sample-data    Generate sample test data"

# =============================================================================
# Build Commands
# =============================================================================

build:
	docker build -t sar-qa-platform:latest .

build-notebook:
	docker build -f Dockerfile.notebook -t sar-qa-notebook:latest .

build-all: build build-notebook

# =============================================================================
# Run Commands
# =============================================================================

run:
	docker run --rm -it \
		-v $(PWD)/data/input:/data/input:ro \
		-v $(PWD)/data/output:/data/output \
		-v $(PWD)/data/workspace:/data/workspace \
		sar-qa-platform:latest

shell:
	docker run --rm -it \
		-v $(PWD)/data/input:/data/input:ro \
		-v $(PWD)/data/output:/data/output \
		-v $(PWD)/data/workspace:/data/workspace \
		--entrypoint /bin/bash \
		sar-qa-platform:latest

notebook:
	docker-compose --profile notebook up sar-qa-notebook

reports:
	docker-compose --profile reports up report-viewer

# =============================================================================
# Analysis Commands
# =============================================================================

analyze:
ifndef FILE
	$(error FILE is required. Usage: make analyze FILE=path/to/file.tif)
endif
	docker run --rm -it \
		-v $(PWD)/data:/data \
		-v $(realpath $(FILE)):/data/input/$(notdir $(FILE)):ro \
		sar-qa-platform:latest \
		analyze /data/input/$(notdir $(FILE)) -o /data/output

change:
ifndef BEFORE
	$(error BEFORE is required. Usage: make change BEFORE=file1.tif AFTER=file2.tif)
endif
ifndef AFTER
	$(error AFTER is required. Usage: make change BEFORE=file1.tif AFTER=file2.tif)
endif
	docker run --rm -it \
		-v $(PWD)/data:/data \
		-v $(realpath $(BEFORE)):/data/input/before.tif:ro \
		-v $(realpath $(AFTER)):/data/input/after.tif:ro \
		sar-qa-platform:latest \
		detect-change /data/input/before.tif /data/input/after.tif -o /data/output

batch:
	docker-compose --profile batch up sar-qa-worker

scan:
	docker run --rm \
		-v $(PWD)/data/input:/data/input:ro \
		sar-qa-platform:latest \
		scan /data/input --recursive

info:
ifndef FILE
	$(error FILE is required. Usage: make info FILE=path/to/file.tif)
endif
	docker run --rm \
		-v $(realpath $(FILE)):/data/input/$(notdir $(FILE)):ro \
		sar-qa-platform:latest \
		info /data/input/$(notdir $(FILE))

# =============================================================================
# Development Commands
# =============================================================================

test:
	docker run --rm \
		-v $(PWD):/app \
		sar-qa-platform:latest \
		python -m pytest tests/ -v

lint:
	docker run --rm \
		-v $(PWD):/app \
		sar-qa-platform:latest \
		python -m flake8 src/

# =============================================================================
# Setup Commands
# =============================================================================

setup:
	mkdir -p data/input data/output data/workspace data/archive notebooks
	@echo "Data directories created."
	@echo "Place SAR files in data/input/"

sample-data:
	docker run --rm \
		-v $(PWD)/data:/data \
		--entrypoint python \
		sar-qa-platform:latest \
		-c "from sar_qa.utils import SampleDataGenerator; g = SampleDataGenerator('/data/input'); g.generate_test_dataset()"
	@echo "Sample data generated in data/input/"

# =============================================================================
# Cleanup Commands
# =============================================================================

clean:
	docker-compose down --rmi local --volumes --remove-orphans 2>/dev/null || true
	docker rmi sar-qa-platform:latest sar-qa-notebook:latest 2>/dev/null || true
	@echo "Cleaned up Docker resources."

clean-data:
	rm -rf data/output/* data/workspace/*
	@echo "Cleaned output and workspace directories."

clean-all: clean clean-data
	rm -rf data/
	@echo "Removed all data directories."

# =============================================================================
# Docker Compose shortcuts
# =============================================================================

up:
	docker-compose up -d

down:
	docker-compose down

logs:
	docker-compose logs -f

ps:
	docker-compose ps

