# YTCleaner
Tool written in Python to clean statements using P2397 in Wikidata.
See license for license information.

It runs a SPARQL query for P2397 values that are not valid YouTube channel ids,
looks up the channel on YouTube and then fixes or removes the value. This
works for main values, qualifiers and references. An unfixable value is
removed from a reference; a reference that becomes empty is removed.
Values that can't be checked (YouTube errors) are left alone and listed in
the result mail.

Only dependencies: `requests` and `flask` (for the logfile webpage).

## Running locally

    python3 -m venv www/python/venv
    www/python/venv/bin/pip install -r requirements.txt
    ./run.sh --dry-run          # no edits, no log, no mail
    python3 -m unittest

A real run needs a bot password (Special:BotPasswords):

    WIKIDATA_USER='Mbchbot@ytcleaner' WIKIDATA_PASSWORD='...' ./run.sh

## Development

    www/python/venv/bin/pip install -r requirements-dev.txt
    www/python/venv/bin/pre-commit install    # ruff, black, mypy, pytest
    www/python/venv/bin/pre-commit run --all-files

Bitbucket Pipelines runs the same checks on every push.

## Toolforge

The repository is checked out as the tool's home directory.

    # once: credentials
    toolforge envvars create WIKIDATA_USER 'Mbchbot@ytcleaner'
    toolforge envvars create WIKIDATA_PASSWORD

    # (re)build the virtualenv in the same image as the job
    toolforge jobs run bootstrap-venv --command "./bootstrap_venv.sh" --image python3.13 --wait

    # scheduled job (00:00 and 12:00 Europe/Amsterdam)
    toolforge jobs load jobs.yaml

    # logfile webpage (www/python/src/app.py)
    webservice python3.13 start

Corrections are logged to `data/ytcleaner.tsv` (override the directory with
`YTCLEANER_DATA_DIR`).
