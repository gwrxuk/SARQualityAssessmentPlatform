#!/bin/bash
set -e

# SAR QA Platform Docker Entrypoint Script

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  SAR Quality Assessment Platform${NC}"
echo -e "${GREEN}========================================${NC}"

# Check for required directories
for dir in /data/input /data/output /data/workspace; do
    if [ ! -d "$dir" ]; then
        echo -e "${YELLOW}Creating directory: $dir${NC}"
        mkdir -p "$dir"
    fi
done

# Initialize project if config doesn't exist
if [ ! -f "/app/config.yaml" ] && [ ! -f "/data/workspace/config.yaml" ]; then
    echo -e "${YELLOW}Initializing default configuration...${NC}"
    cd /data/workspace
    sar-qa init --output config.yaml
fi

# Set up environment
export SAR_QA_INPUT_DIR=${SAR_QA_INPUT_DIR:-/data/input}
export SAR_QA_OUTPUT_DIR=${SAR_QA_OUTPUT_DIR:-/data/output}
export SAR_QA_WORKSPACE_DIR=${SAR_QA_WORKSPACE_DIR:-/data/workspace}
export SAR_QA_ARCHIVE_DIR=${SAR_QA_ARCHIVE_DIR:-/data/archive}

# Print environment info
echo ""
echo -e "${GREEN}Environment:${NC}"
echo "  Input Dir:     $SAR_QA_INPUT_DIR"
echo "  Output Dir:    $SAR_QA_OUTPUT_DIR"
echo "  Workspace Dir: $SAR_QA_WORKSPACE_DIR"
echo ""

# Execute command
if [ "$1" = "analyze" ] || [ "$1" = "detect-change" ] || [ "$1" = "info" ] || [ "$1" = "scan" ]; then
    echo -e "${GREEN}Running: sar-qa $@${NC}"
    echo ""
    exec sar-qa "$@"
elif [ "$1" = "bash" ] || [ "$1" = "sh" ]; then
    echo -e "${GREEN}Starting interactive shell...${NC}"
    exec "$@"
elif [ "$1" = "python" ]; then
    echo -e "${GREEN}Running Python: $@${NC}"
    exec "$@"
elif [ "$1" = "jupyter" ]; then
    echo -e "${GREEN}Starting Jupyter Lab...${NC}"
    exec jupyter lab --ip=0.0.0.0 --port=8888 --no-browser
else
    # Default: run sar-qa with provided arguments
    exec sar-qa "$@"
fi

