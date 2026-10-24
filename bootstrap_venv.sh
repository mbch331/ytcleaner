#!/bin/bash
# (Re)create the virtualenv for the job.
# On Toolforge run it inside the same image as the job, see README.md.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf venv
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
