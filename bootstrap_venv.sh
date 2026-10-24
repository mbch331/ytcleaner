#!/bin/bash
# (Re)create the virtualenv shared by the job and the webservice.
# On Toolforge run it inside the same image as the job, see README.md.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf www/python/venv
python3 -m venv www/python/venv
www/python/venv/bin/pip install --upgrade pip
www/python/venv/bin/pip install -r requirements.txt
