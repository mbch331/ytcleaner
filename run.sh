#!/bin/bash
# Entry point for the Toolforge scheduled job
set -euo pipefail
cd "$(dirname "$0")"
exec www/python/venv/bin/python -m ytcleaner "$@"
