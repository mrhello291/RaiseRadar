#!/usr/bin/env bash
# Jobs-only refresh for cron (no LLM, no news requests): re-fetch jobs of tracked companies, rebuild the report.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
status=0
{
  echo "=== $(date -Is) jobs refresh ==="
  # a refresh that partly failed still saved something: rebuild the page either way, then report the failure
  .venv/bin/python -m raiseradar jobs || status=$?
  .venv/bin/python -m raiseradar report || status=$?
} >> data/run.log 2>&1
exit $status
