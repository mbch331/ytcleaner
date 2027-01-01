"""
Check removals in the TSV log for values that can be resolved now.

Older versions removed values like "nuriaanyo" because youtube.com/nuriaanyo
is a 404, while youtube.com/@nuriaanyo exists. This lists removed values that
now resolve to a channel. It doesn't edit anything; output is TSV on stdout.

    python -m ytcleaner.check_removals [--since 2024-01-01] [--unconfirmed] [TSV]

The last PHP version often logged no result, or "No revision", so the log
doesn't tell if the value was really removed. --unconfirmed lists those too.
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
from .youtube import ChannelLookupError, YouTubeThrottled, resolve_channel_id

log = logging.getLogger("ytcleaner.check_removals")

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
# Records without a result were not ended with a newline either
NEXT_RECORD_RE = re.compile(r"\t(?=\d{4}-\d{2}-\d{2} \d{2}:\d{2} [A-Z]+\t)")
UNCONFIRMED_RESULTS = {"", "No revision"}


@dataclass
class Removal:
    date: str
    entity_id: str
    value: str
    confirmed: bool = True


def read_removals(
    lines: Iterable[str], since: str = "", unconfirmed: bool = False
) -> Iterator[Removal]:
    """
    Successful removals, and with unconfirmed also those without a clear
    result. Skips debug lines and continuation lines of old multi-line errors.
    """
    for line in lines:
        for record in NEXT_RECORD_RE.split(line.rstrip("\n")):
            fields = record.split("\t")
            if len(fields) < 4 or not DATE_RE.match(fields[0]):
                continue
            date, entity, old, new = fields[:4]
            if new or not old or date < since:
                continue
            result = fields[4].strip() if len(fields) > 4 else ""
            confirmed = result == "Succeeded"
            if confirmed or (unconfirmed and result in UNCONFIRMED_RESULTS):
                # Old log lines contain statement ids like Q1$4f72d3c4
                yield Removal(date, entity.split("$", 1)[0], old, confirmed)


def latest(removals: Iterable[Removal]) -> list[Removal]:
    """One per item and value; stale SPARQL results caused repeated removals."""
    return list({(r.entity_id, r.value): r for r in removals}.values())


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
    p.add_argument(
        "--unconfirmed",
        action="store_true",
        help="also removals without a clear result in the log",
    )
    p.add_argument("--delay", type=float, default=0.5, help="seconds between lookups")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    with args.tsv.open(encoding="utf-8", errors="replace") as f:
        removals = latest(read_removals(f, args.since, args.unconfirmed))
    values = sorted({r.value for r in removals})
    log.info("%d removals, %d distinct values", len(removals), len(values))

    session = new_session()
    resolved: dict[str, str] = {}
    for n, value in enumerate(values, 1):
        try:
            channel_id = resolve_channel_id(value, session)
        except YouTubeThrottled as e:
            log.warning("Stopped after %d of %d values: %s", n - 1, len(values), e)
            break
        except ChannelLookupError as e:
            log.warning("Lookup failed for %r: %s", value, e)
            channel_id = None
        if channel_id:
            resolved[value] = channel_id
        if n % 100 == 0:
            log.info("%d/%d checked, %d resolvable", n, len(values), len(resolved))
        time.sleep(args.delay)

    present = channels_on_wikidata(session, set(resolved.values()))
    print("date\titem\tremoved value\tchannel id\talready on Wikidata\tconfirmed")
    for r in removals:
        if r.value in resolved:
            channel_id = resolved[r.value]
            yes = "yes" if channel_id in present else "no"
            confirmed = "yes" if r.confirmed else "no"
            print(
                f"{r.date}\t{r.entity_id}\t{r.value}\t{channel_id}\t{yes}\t{confirmed}"
            )
    log.info("%d removed values can be resolved now", len(resolved))
    return 0


if __name__ == "__main__":
    sys.exit(main())
