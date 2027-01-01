# YTCleaner
Tool written in Python to clean statements using P2397 in Wikidata.
See license for license information.

It runs a SPARQL query for P2397 values that are not valid YouTube channel ids,
looks up the channel on YouTube and then fixes or removes the value. This
works for main values, qualifiers and references. An unfixable value is
removed from a reference; a reference that becomes empty is removed.
Values that can't be checked (YouTube errors) are left alone and listed in
the result mail. A wrong value is removed when the item already has the right
channel id; if it has qualifiers or references it is only listed. Links to
videos, shorts, live streams and playlists are removed without a lookup.

When Wikidata stays lagged for 15 minutes, the bot stops editing until the next
run.

Every completed run sends a result mail, also when nothing changed, so it shows
that the bot ran.

Only dependency: `requests`.

## Running locally

    python3 -m venv venv
    venv/bin/pip install -r requirements.txt
    ./run.sh --dry-run          # no edits, no log, no mail
    python3 -m unittest

A real run needs a bot password (Special:BotPasswords):

    WIKIDATA_USER='Mbchbot@ytcleaner' WIKIDATA_PASSWORD='...' ./run.sh

## Development

    venv/bin/pip install -r requirements-dev.txt
    venv/bin/pre-commit install    # ruff, black, mypy, pytest
    venv/bin/pre-commit run --all-files

GitHub Actions runs the same checks on every push.

## Toolforge

The repository is checked out as the tool's home directory.

    # once: credentials
    toolforge envvars create WIKIDATA_USER 'Mbchbot@ytcleaner'
    toolforge envvars create WIKIDATA_PASSWORD

    # (re)build the virtualenv in the same image as the job
    toolforge jobs run bootstrap-venv --command "./bootstrap_venv.sh" --image python3.13 --wait

    # scheduled job (every 3 hours from 00:00, Europe/Amsterdam)
    toolforge jobs load jobs.yaml

Corrections are logged to `data/ytcleaner.tsv` (override the directory with
`YTCLEANER_DATA_DIR`).
