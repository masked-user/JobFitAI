#!/bin/bash

# ── paths ──────────────────────────────────────────────────────────────
PROJECT_DIR="/Users/aditya/Desktop/Resume updates/JobPosts"
VENV_PYTHON="$PROJECT_DIR/.venv/bin/python"
LOG_DIR="$PROJECT_DIR/logs"
LOG_FILE="$LOG_DIR/pipeline_$(date +%Y-%m-%d).log"

mkdir -p "$LOG_DIR"

echo "========================================" >> "$LOG_FILE"
echo "Started: $(date)" >> "$LOG_FILE"

# ── start Ollama if not running ────────────────────────────────────────
if ! pgrep -x "ollama" > /dev/null; then
    echo "Ollama not running, starting..." >> "$LOG_FILE"
    /usr/local/bin/ollama serve >> "$LOG_FILE" 2>&1 &
    sleep 5  # wait for Ollama to be ready
else
    echo "Ollama already running." >> "$LOG_FILE"
fi

# ── run pipeline ───────────────────────────────────────────────────────
echo "Running pipeline..." >> "$LOG_FILE"
cd "$PROJECT_DIR"
"$VENV_PYTHON" pipeline.py >> "$LOG_FILE" 2>&1

echo "Finished: $(date)" >> "$LOG_FILE"
echo "========================================" >> "$LOG_FILE"