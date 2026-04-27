#!/usr/bin/env bash
# Daily driver: fetch papers then generate exercises.
# Run from the repo root:  bash run_daily.sh
# Append a one-line summary to logs/daily_log.txt regardless of outcome.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"
DAILY_LOG="$LOG_DIR/daily_log.txt"
TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S')"
STATUS="OK"
DETAIL=""

mkdir -p "$LOG_DIR"

cd "$SCRIPT_DIR"

echo "[$TIMESTAMP] Starting fetch_papers.py..."
if ! python3 fetch_papers.py; then
    STATUS="FAIL"
    DETAIL="fetch_papers.py failed"
    echo "[$TIMESTAMP] ERROR: $DETAIL" | tee -a "$DAILY_LOG"
    exit 1
fi

echo "[$TIMESTAMP] fetch_papers.py succeeded. Starting generate_exercises.py..."
if ! python3 generate_exercises.py; then
    STATUS="FAIL"
    DETAIL="generate_exercises.py failed"
    echo "[$TIMESTAMP] ERROR: $DETAIL" | tee -a "$DAILY_LOG"
    exit 1
fi

DETAIL="Both scripts completed successfully"
echo "[$TIMESTAMP] $STATUS — $DETAIL" >> "$DAILY_LOG"
echo "[$TIMESTAMP] Done. Summary appended to $DAILY_LOG"
