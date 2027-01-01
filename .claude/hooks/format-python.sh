#!/bin/bash
# Format the Python file Claude just edited, with the versions pinned in pre-commit.
file=$(jq -r '.tool_input.file_path // empty')
case "$file" in "$CLAUDE_PROJECT_DIR"/*.py) ;; *) exit 0 ;; esac
cd "$CLAUDE_PROJECT_DIR" || exit 0
PATH="$PWD/.venv/bin:$PATH"
command -v pre-commit >/dev/null || exit 0
pre-commit run black --files "$file" >/dev/null 2>&1
exit 0
