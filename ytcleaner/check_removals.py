"""
Check removals in the TSV log for values that can be resolved now.

Older versions removed values like "nuriaanyo" because youtube.com/nuriaanyo
is a 404, while youtube.com/@nuriaanyo exists. This lists removed values that
now resolve to a channel. It doesn't edit anything; output is TSV on stdout.

    python -m ytcleaner.check_removals [--since 2024-01-01] [TSV]
"""

import argparse
import logging
import re
import sys
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import requests

from . import config
from .wikidata import new_session, sparql
from .youtube import ChannelLookupError, resolve_channel_id

log = logging.getLogger("ytcleaner.check_removals")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}")


@dataclass
class Removal:
    date: str
    entity_id: str
    value: str


def read_removals(lines: Iterable[str], since: str = "") -> Iterator[Removal]:
    """Successful removals; skips continuation lines of old multi-line errors."""
    for line in lines:
        fields = line.rstrip("\n").split("\t")
        if len(fields) < 5 or not DATE_RE.match(fields[0]):
            continue
        date, entity, old, new, result = fields[:5]
        if new or result.strip() != "Succeeded" or not old or date < since:
            continue
        # Old log lines contain statement ids like Q1$4f72d3c4
        yield Removal(date, entity.split("$", 1)[0], old)


def channels_on_wikidata(session: requests.Session, ids: set[str]) -> set[str]:
    """Channel ids already used as P2397 value somewhere."""
    found: set[str] = set()
    id_list = sorted(ids)
    for i in range(0, len(id_list), 200):
        values = " ".join(f'"{c}"' for c in id_list[i : i + 200])
        query = (
            f"SELECT DISTINCT ?id WHERE {{ VALUES ?id {{ {values} }} "
            "{ ?s ps:P2397 ?id } UNION { ?s pq:P2397 ?id } UNION { ?s pr:P2397 ?id } }"
        )
        found.update(row["id"]["value"] for row in sparql(session, query))
    return found


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("tsv", nargs="?", type=Path, default=config.TSV_LOG)
    p.add_argument(
        "--since", default="", help="only removals from this date (YYYY-MM-DD)"
    )
    p.add_argument("--delay", type=float, default=0.5, help="seconds between lookups")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    with args.tsv.open(encoding="utf-8", errors="replace") as f:
        removals = list(read_removals(f, args.since))
    values = sorted({r.value for r in removals})
    log.info("%d removals, %d distinct values", len(removals), len(values))

    session = new_session()
    resolved: dict[str, str] = {}
    for n, value in enumerate(values, 1):
        try:
            channel_id = resolve_channel_id(value, session)
        except ChannelLookupError as e:
            log.warning("Lookup failed for %r: %s", value, e)
            channel_id = None
        if channel_id:
            resolved[value] = channel_id
        if n % 100 == 0:
            log.info("%d/%d checked, %d resolvable", n, len(values), len(resolved))
        time.sleep(args.delay)

    present = channels_on_wikidata(session, set(resolved.values()))
    print("date\titem\tremoved value\tchannel id\talready on Wikidata")
    for r in removals:
        if r.value in resolved:
            channel_id = resolved[r.value]
            yes = "yes" if channel_id in present else "no"
            print(f"{r.date}\t{r.entity_id}\t{r.value}\t{channel_id}\t{yes}")
    log.info("%d removed values can be resolved now", len(resolved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
