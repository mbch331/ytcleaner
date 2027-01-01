#!/bin/bash
# Cloud sessions only: Python 3.13 venv plus the repo's own pre-commit checks.
set -euo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
cd "$CLAUDE_PROJECT_DIR"
[ -x .venv/bin/python3.13 ] || uv venv -q --clear --python 3.13 .venv
uv pip install -q --python .venv/bin/python -r requirements-dev.txt
.venv/bin/pre-commit install >/dev/null
echo "export PATH=\"$CLAUDE_PROJECT_DIR/.venv/bin:\$PATH\"" >> "$CLAUDE_ENV_FILE"
