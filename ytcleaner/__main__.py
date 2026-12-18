"""Command line entry point: python -m ytcleaner"""

import argparse
import logging
import sys
import traceback
from datetime import datetime

from . import config, mail
from .cleaner import Cleaner, TsvLog
from .wikidata import ServiceUnavailable, WikidataApi, new_session, sparql

log = logging.getLogger("ytcleaner")


def parse_args(argv):
    p = argparse.ArgumentParser(prog="ytcleaner", description=__doc__)
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="do not edit Wikidata, write the log or send mail",
    )
    p.add_argument(
        "--only-at-hours",
        metavar="H,H",
        help="exit unless the hour in Europe/Amsterdam is one of these "
        "(the scheduler runs in UTC)",
    )
    p.add_argument("--query", default=config.QUERY_FILE, help="SPARQL query file")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def run(args) -> None:
    session = new_session()
    query = open(args.query, encoding="utf-8").read()
    rows = sparql(session, query)
    log.info("%d rows from SPARQL", len(rows))

    api = WikidataApi(session)
    tsv = None
    if not args.dry_run:
        api.login(*config.wikidata_credentials())
        tsv = TsvLog(config.TSV_LOG)

    report = Cleaner(session, api, tsv, dry_run=args.dry_run).run(rows)

    if not args.dry_run:
        mail.send_result(report.lines)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if args.only_at_hours:
        hours = {int(h) for h in args.only_at_hours.split(",")}
        if datetime.now(config.TIMEZONE).hour not in hours:
            log.debug("Not a scheduled hour, exiting")
            return 0

    try:
        run(args)
    except ServiceUnavailable as e:
        # Expected now and then; a short notice, no traceback
        log.warning("Run skipped: %s", e)
        if not args.dry_run:
            try:
                mail.send_skipped(str(e))
            except Exception:
                log.exception("Could not send mail")
        return 0
    except Exception:
        log.exception("YTCleaner failed")
        if not args.dry_run:
            try:
                mail.send_error(traceback.format_exc())
            except Exception:
                log.exception("Could not send error mail")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
