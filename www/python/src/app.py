"""Toolforge webservice: shows the YTCleaner logfile."""

import csv
import os
import re
from pathlib import Path

from flask import Flask, Response, abort, redirect, render_template_string, request

ROOT = Path(__file__).resolve().parents[3]
TSV_LOG = Path(os.environ.get("YTCLEANER_DATA_DIR", ROOT / "data")) / "ytcleaner.tsv"
DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2}) (\d{2}:\d{2}) (\S+)$")
ENTITY_RE = re.compile(r"^[A-Z]\d+(?:-[FS]\d+)?$")

app = Flask(__name__)

PAGE = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  {% if noindex %}<meta name="robots" content="noindex,nofollow">{% endif %}
  <title>{{ title }}</title>
  <style>
    table { border-collapse: collapse; width: 100%; }
    table, th, td { border: 1px solid black; padding: 5px; }
    th { background-color: silver; padding: 10px; }
  </style>
</head>
<body>
  <h1>{{ title }}</h1>
  {% if rows is none %}
  <p>This tool no longer runs as a webpage. Only part of my bot.</p>
  <p><a href="logfile.php">Logfile</a></p>
  <small>Source code available under
    <a href="https://www.gnu.org/licenses/gpl-3.0.txt">GNU GPL 3</a></small>
  {% elif not rows %}
  <p>No logfile found.</p>
  <p><a href="./">Return to the main page</a></p>
  {% else %}
  <table>
    <thead><tr><th>Date</th><th>Item</th><th>Found value</th>
      <th>Corrected value</th><th>Correction accepted?</th></tr></thead>
    <tbody>
    {% for r in rows %}
      <tr><td>{{ r[0] }}</td>
        <td><a href="wd.php?wdpage={{ r[1]|urlencode }}" target="_blank" rel="nofollow">{{ r[1] }}</a></td>
        <td>{{ r[2] }}</td><td>{{ r[3] }}</td><td>{{ r[4] }}</td></tr>
    {% endfor %}
    </tbody>
  </table>
  {% endif %}
</body>
</html>"""


def read_log() -> list[list[str]]:
    if not TSV_LOG.exists():
        return []
    rows = []
    with TSV_LOG.open(encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) < 5:
                continue
            m = DATE_RE.match(row[0])
            if not m:
                continue
            y, mo, d, hm, tz = m.groups()
            rows.append([f"{d}-{mo}-{y} {hm} {tz}", *row[1:5]])
    return rows


@app.route("/")
@app.route("/index.php")
def index():
    return render_template_string(
        PAGE, title="YouTube Channel ID cleaner for Wikidata", rows=None, noindex=False
    )


@app.route("/logfile.php")
def logfile():
    return render_template_string(
        PAGE,
        title="YouTube Channel ID cleaner for Wikidata - The logfile",
        rows=read_log(),
        noindex=True,
    )


@app.route("/wd.php")
def wd():
    # Old log lines contain statement ids like Q1$4f72d3c4
    page = request.args.get("wdpage", "").split("$", 1)[0]
    if not ENTITY_RE.match(page):
        abort(400)
    resp = redirect(f"https://www.wikidata.org/entity/{page}")
    resp.headers["X-Robots-Tag"] = "noindex,nofollow"
    return resp


@app.route("/robots.txt")
def robots():
    return Response(
        "User-agent: *\nDisallow: /logfile.php\nDisallow: /wd.php\n",
        mimetype="text/plain",
    )
