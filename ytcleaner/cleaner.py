"""Find invalid P2397 values and fix or remove them."""

import html
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

import requests

from . import config
from .wikidata import ApiError, WikidataApi, statement_guid
from .youtube import (
    CHANNEL_ID_RE,
    ChannelLookupError,
    YouTubeThrottled,
    resolve_channel_id,
    resolve_without_lookup,
)

log = logging.getLogger(__name__)

PROP_LINK = f"[[Property:{config.PROPERTY}|{config.PROPERTY}]]"
SUMMARY_UPDATE = f"Fixing invalid value for {PROP_LINK}"
SUMMARY_REMOVE = f"Removing unfixable value from {PROP_LINK}"
SUMMARY_REMOVE_DUPLICATE = (
    f"Removing invalid value from {PROP_LINK}, the correct value is already present"
)
SUMMARY_UPDATE_QUALIFIER = f"Fixing invalid {PROP_LINK} qualifier"
SUMMARY_REMOVE_QUALIFIER = f"Removing unfixable {PROP_LINK} qualifier"
SUMMARY_UPDATE_REFERENCE = f"Fixing invalid {PROP_LINK} in reference"
SUMMARY_REMOVE_REFERENCE = f"Removing unfixable {PROP_LINK} from reference"


class TsvLog:
    """Append-only log of corrections, shown by the web frontend."""

    def __init__(self, path: Path):
        self.path = path

    def write(self, entity_id: str, old: str, new: str, result: str) -> None:
        stamp = datetime.now(config.TIMEZONE).strftime("%Y-%m-%d %H:%M %Z")
        fields = [stamp, entity_id, old, new, result]
        line = "\t".join(" ".join(f.split()) for f in fields)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


@dataclass
class Report:
    lines: list[str] = field(default_factory=list)

    def add(self, line: str) -> None:
        log.info(line)
        self.lines.append(line)


def entity_link(entity_id: str) -> str:
    e = html.escape(entity_id)
    return f'<a href="https://www.wikidata.org/entity/{e}">{e}</a>'


def snak_value(snak: dict) -> str | None:
    """String value of a Wikibase snak, None for novalue/somevalue."""
    if snak.get("snaktype") != "value":
        return None
    return snak["datavalue"]["value"]


def snak_label(snak: dict) -> str:
    value = snak_value(snak)
    return value if value is not None else snak.get("snaktype", "")


def needs_fix(snak: dict) -> bool:
    value = snak_value(snak)
    if value in config.SKIP_VALUES:
        return False
    return value is None or not CHANNEL_ID_RE.fullmatch(value)


def value_snak(channel_id: str) -> dict:
    return {
        "snaktype": "value",
        "property": config.PROPERTY,
        "datavalue": {"value": channel_id, "type": "string"},
    }


def clean_snak(snak: dict) -> dict:
    """Drop hash/datatype, which are output-only."""
    return {k: v for k, v in snak.items() if k in ("snaktype", "property", "datavalue")}


def find_statement(statements: list[dict], guid: str) -> dict | None:
    return next((s for s in statements if s["id"].lower() == guid.lower()), None)


def has_channel(statements: list[dict], channel_id: str) -> bool:
    return any(
        s.get("rank") != "deprecated" and snak_value(s["mainsnak"]) == channel_id
        for s in statements
    )


class Cleaner:
    def __init__(
        self,
        session: requests.Session,
        api: WikidataApi,
        tsv: TsvLog | None,
        dry_run: bool = False,
    ):
        self.session = session
        self.api = api
        self.tsv = tsv
        self.dry_run = dry_run
        self.report = Report()
        self._seen: set[tuple[str, str]] = set()
        self._removed: set[str] = set()
        self._resolved: dict[str, str | None] = {}
        self._throttled = False
        self._lagged = False

    def run(self, rows: list[dict]) -> Report:
        if not rows:
            self.report.add("Geen resultaten")
            return self.report
        # Main snaks first: qualifiers and references of a removed
        # statement don't need fixing anymore
        for row in rows:
            if self._lagged:
                break
            if row.get("snak", {}).get("value") == "mainsnak":
                self.process_main_snak(row)
        for row in rows:
            if self._lagged:
                break
            if row.get("snak", {}).get("value") in ("qualifier", "reference"):
                self.process_non_main_snak(row)
        if self._lagged:
            self.report.add(
                "Stopped: Wikidata is lagged too much. "
                "Anything left is handled in the next run."
            )
        else:
            self.report.add("Finished updating")
        return self.report

    def _parse_row(self, row: dict) -> tuple[str, str] | None:
        if not all(k in row for k in ("item", "YouTube", "YouTubeEntity", "snak")):
            log.warning("Incomplete row: %r", row)
            return None
        entity_id = row["item"]["value"].rsplit("/", 1)[-1]
        guid = statement_guid(row["YouTubeEntity"]["value"])
        key = (guid, row["snak"]["value"])
        if key in self._seen:
            return None
        self._seen.add(key)
        return entity_id, guid

    def _resolve(self, entity_id: str, value: str | None) -> str | None:
        """Channel id, '' to remove, None to skip (reported)."""
        if value is None:
            return ""
        if value not in self._resolved:
            if self._throttled and resolve_without_lookup(value) is None:
                self.report.add(
                    f"Skipped {entity_link(entity_id)}: not looked up, "
                    "YouTube is throttling."
                )
                return None
            try:
                self._resolved[value] = resolve_channel_id(value, self.session)
            except ChannelLookupError as e:
                self._throttled = isinstance(e, YouTubeThrottled)
                self.report.add(
                    f"Skipped {entity_link(entity_id)}: YouTube lookup failed "
                    f"({html.escape(str(e))})."
                )
                return None
        result = self._resolved[value]
        if result is None:
            self.report.add(
                f"Skipped {entity_link(entity_id)}: no channel found for "
                f"'{html.escape(value)}'."
            )
        return result

    def process_main_snak(self, row: dict) -> None:
        yt = row.get("YouTube", {})
        if yt.get("value") in config.SKIP_VALUES:
            return
        parsed = self._parse_row(row)
        if parsed is None:
            return
        entity_id, guid = parsed
        old = yt["value"]
        # Unknown value or no value: nothing to fix, remove
        channel_id = self._resolve(entity_id, old if yt["type"] == "literal" else None)
        if channel_id is None or channel_id == old:
            return
        summary = SUMMARY_REMOVE
        if channel_id:
            try:
                statements = self.api.get_claims(entity_id, config.PROPERTY)
            except ApiError as e:
                self._report_read_error(entity_id, e)
                return
            statement = find_statement(statements, guid)
            if statement is None or snak_value(statement["mainsnak"]) != old:
                log.info("%s was changed since the query data, skipped", guid)
                return
            if has_channel(statements, channel_id):
                # Removing it would lose the qualifiers and references
                if statement.get("qualifiers") or statement.get("references"):
                    self.report.add(
                        f"Skipped {entity_link(entity_id)}: '{html.escape(old)}' is "
                        f"{channel_id}, which is already present, but has qualifiers "
                        "or references. Merge by hand."
                    )
                    return
                channel_id, summary = "", SUMMARY_REMOVE_DUPLICATE
        if channel_id:
            ok = self._edit(
                entity_id,
                old,
                channel_id,
                "Updating",
                lambda: (self.api.set_claim_value(guid, channel_id, SUMMARY_UPDATE)),
            )
        else:
            ok = self._edit(
                entity_id,
                old,
                "",
                "Removing",
                lambda: (self.api.remove_claim(guid, summary)),
            )
            if ok:
                self._removed.add(guid)

    def _report_read_error(self, entity_id: str, e: ApiError) -> None:
        self.report.add(
            f"Reading {entity_link(entity_id)} failed: '{html.escape(str(e))}'."
        )

    def process_non_main_snak(self, row: dict) -> None:
        parsed = self._parse_row(row)
        if parsed is None:
            return
        entity_id, guid = parsed
        if guid in self._removed:
            return
        try:
            statement = self.api.get_claim(guid)
        except ApiError as e:
            self._report_read_error(entity_id, e)
            return
        if statement is None:
            return
        if row["snak"]["value"] == "qualifier":
            for snak in statement.get("qualifiers", {}).get(config.PROPERTY, []):
                if needs_fix(snak):
                    self.fix_qualifier(entity_id, guid, snak)
        else:
            for reference in statement.get("references", []):
                self.fix_reference(entity_id, guid, reference)

    def fix_qualifier(self, entity_id: str, guid: str, snak: dict) -> None:
        old = snak_label(snak)
        channel_id = self._resolve(entity_id, snak_value(snak))
        if channel_id is None:
            return
        if channel_id:
            self._edit(
                entity_id,
                old,
                channel_id,
                "Updating qualifier on",
                lambda: (
                    self.api.set_qualifier(
                        guid,
                        snak["hash"],
                        config.PROPERTY,
                        channel_id,
                        SUMMARY_UPDATE_QUALIFIER,
                    )
                ),
            )
        else:
            self._edit(
                entity_id,
                old,
                "",
                "Removing qualifier from",
                lambda: (
                    self.api.remove_qualifier(
                        guid, snak["hash"], SUMMARY_REMOVE_QUALIFIER
                    )
                ),
            )

    def fix_reference(self, entity_id: str, guid: str, reference: dict) -> None:
        snaks = reference.get("snaks", {})
        kept: list[dict] = []
        changes: list[tuple[str, str]] = []
        for snak in snaks.get(config.PROPERTY, []):
            channel_id = (
                self._resolve(entity_id, snak_value(snak)) if needs_fix(snak) else None
            )
            if channel_id is None:
                kept.append(clean_snak(snak))
                continue
            changes.append((snak_label(snak), channel_id))
            if channel_id:
                kept.append(value_snak(channel_id))
        if not changes:
            return

        new_snaks = {
            prop: [clean_snak(s) for s in prop_snaks]
            for prop, prop_snaks in snaks.items()
            if prop != config.PROPERTY
        }
        if kept:
            new_snaks[config.PROPERTY] = kept
        old = ", ".join(o for o, _ in changes)
        new = ", ".join(n for _, n in changes)

        if new_snaks:
            order = [p for p in reference.get("snaks-order", snaks) if p in new_snaks]
            summary = (
                SUMMARY_UPDATE_REFERENCE
                if any(n for _, n in changes)
                else SUMMARY_REMOVE_REFERENCE
            )
            self._edit(
                entity_id,
                old,
                new,
                "Updating reference on",
                lambda: (
                    self.api.set_reference(
                        guid, reference["hash"], new_snaks, order, summary
                    )
                ),
            )
        else:
            # Nothing left in the reference
            self._edit(
                entity_id,
                old,
                "",
                "Removing reference from",
                lambda: (
                    self.api.remove_reference(
                        guid, reference["hash"], SUMMARY_REMOVE_REFERENCE
                    )
                ),
            )

    def _edit(
        self,
        entity_id: str,
        old: str,
        new: str,
        action: str,
        call: Callable[[], object],
    ) -> bool:
        if self._lagged:
            return False  # Another edit would wait for the full time again
        link = entity_link(entity_id)
        if self.dry_run:
            self.report.add(
                f"[dry run] {action} {link}: '{html.escape(old)}' -> '{html.escape(new)}'."
            )
            return True
        try:
            call()
        except ApiError as e:
            self._lagged = e.code == "maxlag"
            self._log_tsv(entity_id, old, new, str(e))
            self.report.add(f"{action} {link} failed: '{html.escape(str(e))}'.")
            return False
        self._log_tsv(entity_id, old, new, "Succeeded")
        self.report.add(f"{action} {link} succeeded.")
        return True

    def _log_tsv(self, *fields: str) -> None:
        if self.tsv is not None:
            self.tsv.write(*fields)
