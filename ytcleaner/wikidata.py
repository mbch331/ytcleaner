"""Minimal Wikidata SPARQL and Action API client."""

import json
import logging
import re
import time

import requests

from . import config

log = logging.getLogger(__name__)

GUID_RE = re.compile(
    r"^(.+)-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$",
    re.IGNORECASE,
)


class ApiError(Exception):
    def __init__(self, code: str, info: str):
        super().__init__(f"{code}: {info}")
        self.code = code
        self.info = info


class ServiceUnavailable(Exception):
    """A Wikimedia service stayed unreachable; the run is skipped, not failed."""


def new_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT
    return session


# WDQS throttles per IP + User-Agent and Toolforge IPs are shared, so a 429
# (or a transient 5xx) is retried, honouring Retry-After. Timeouts and
# connection errors are retried as well.
SPARQL_RETRY_STATUSES = {429, 500, 502, 503, 504}
SPARQL_RETRY_EXCEPTIONS = (
    requests.Timeout,
    requests.ConnectionError,
    requests.exceptions.ChunkedEncodingError,
)
SPARQL_TIMEOUT = 120
SPARQL_MAX_WAIT = 15 * 60
SPARQL_MAX_DELAY = 300


def _retry_after(resp: requests.Response, default: int) -> int:
    try:
        return max(1, int(resp.headers.get("Retry-After", default)))
    except ValueError:
        return default


def sparql(session: requests.Session, query: str) -> list[dict]:
    """
    Query results. Raises ServiceUnavailable when WDQS keeps timing out or
    erroring for SPARQL_MAX_WAIT seconds.
    """
    start = time.monotonic()
    delay = 30
    attempts = 0
    while True:
        attempts += 1
        try:
            # POST: the query is too long to be comfortable in a GET URL
            resp = session.post(
                config.SPARQL_URL,
                data={"query": query, "format": "json"},
                headers={"Accept": "application/sparql-results+json"},
                timeout=SPARQL_TIMEOUT,
            )
        except SPARQL_RETRY_EXCEPTIONS as e:
            if isinstance(e, requests.Timeout):
                problem = f"no response within {SPARQL_TIMEOUT}s"
            else:
                problem = "connection error"
            retry_after = delay
        else:
            if resp.status_code in SPARQL_RETRY_STATUSES:
                problem = f"HTTP {resp.status_code}"
                retry_after = _retry_after(resp, delay)
            else:
                resp.raise_for_status()
                try:
                    return resp.json()["results"]["bindings"]
                except requests.JSONDecodeError:
                    # WDQS cuts off the JSON when the query times out halfway
                    problem = "incomplete response"
                    retry_after = delay

        elapsed = time.monotonic() - start
        if elapsed >= SPARQL_MAX_WAIT or retry_after > SPARQL_MAX_WAIT:
            raise ServiceUnavailable(
                f"Wikidata Query Service unavailable: {problem} "
                f"({attempts} attempts in {elapsed / 60:.0f} minutes)"
            )
        delay = max(delay, retry_after)
        log.warning("SPARQL %s, retrying in %ds", problem, delay)
        time.sleep(delay)
        delay = min(delay * 2, SPARQL_MAX_DELAY)


def statement_guid(statement_uri: str) -> str:
    """http://www.wikidata.org/entity/statement/Q1-abc... -> Q1$abc..."""
    node = statement_uri.rsplit("/", 1)[-1]
    m = GUID_RE.match(node)
    if not m:
        raise ValueError(f"Not a statement URI: {statement_uri}")
    return f"{m.group(1)}${m.group(2)}"


class WikidataApi:
    # Wikidata lag often lasts minutes; the job runs every 3 hours, so waiting is fine.
    # Cleaner stops editing after the first edit that waited this long
    MAX_LAG_WAIT = 15 * 60
    MAX_LAG_DELAY = 120

    def __init__(self, session: requests.Session, url: str = config.API_URL):
        self.session = session
        self.url = url
        self._csrf: str | None = None

    def _request(self, method: str, params: dict) -> dict:
        params = {**params, "format": "json", "formatversion": "2"}
        waited = 0
        delay = 5
        while True:
            try:
                if method == "GET":
                    resp = self.session.get(self.url, params=params, timeout=60)
                else:
                    resp = self.session.post(self.url, data=params, timeout=60)
                resp.raise_for_status()
                data = resp.json()
            except requests.RequestException as e:
                # Fails this item only; the next run tries it again
                raise ApiError("network-error", f"{type(e).__name__}: {e}") from e
            error = data.get("error")
            if not error:
                return data
            if error.get("code") != "maxlag":
                raise ApiError(error.get("code", "unknown"), error.get("info", ""))
            if waited >= self.MAX_LAG_WAIT:
                raise ApiError("maxlag", f"Server lagged too long (waited {waited}s)")
            delay = max(delay, int(resp.headers.get("Retry-After", "5")))
            log.info("maxlag (%s), retrying in %ds", error.get("info", ""), delay)
            time.sleep(delay)
            waited += delay
            delay = min(delay * 2, self.MAX_LAG_DELAY)

    def _token(self, kind: str) -> str:
        data = self._request("GET", {"action": "query", "meta": "tokens", "type": kind})
        return data["query"]["tokens"][f"{kind}token"]

    def login(self, user: str, password: str) -> None:
        data = self._request(
            "POST",
            {
                "action": "login",
                "lgname": user,
                "lgpassword": password,
                "lgtoken": self._token("login"),
            },
        )
        result = data["login"]
        if result.get("result") != "Success":
            raise ApiError("login-failed", result.get("reason", str(result)))
        self._csrf = None
        info = self._request(
            "GET", {"action": "query", "meta": "userinfo", "uiprop": "rights"}
        )["query"]["userinfo"]
        if "bot" not in info.get("rights", []):
            raise ApiError(
                "no-bot-right",
                f"{info.get('name')} has no bot right (check account flag "
                "and the High-volume grant of the bot password)",
            )

    def _edit(self, params: dict) -> dict:
        if self._csrf is None:
            self._csrf = self._token("csrf")
        params = {**params, "bot": "1", "assert": "bot", "maxlag": "5"}
        retried_warning = retried_token = False
        while True:
            try:
                return self._request("POST", {**params, "token": self._csrf})
            except ApiError as e:
                # An AbuseFilter warning is accepted when the edit is resubmitted
                if e.code.startswith("abusefilter-warning") and not retried_warning:
                    retried_warning = True
                elif e.code == "badtoken" and not retried_token:
                    retried_token = True
                    self._csrf = self._token("csrf")
                else:
                    raise

    def set_claim_value(self, guid: str, value: str, summary: str) -> dict:
        return self._edit(
            {
                "action": "wbsetclaimvalue",
                "claim": guid,
                "snaktype": "value",
                "value": json.dumps(value),
                "summary": summary,
            }
        )

    def remove_claim(self, guid: str, summary: str) -> dict:
        return self._edit(
            {
                "action": "wbremoveclaims",
                "claim": guid,
                "summary": summary,
            }
        )

    def get_claim(self, guid: str) -> dict | None:
        data = self._request("GET", {"action": "wbgetclaims", "claim": guid})
        for statements in data.get("claims", {}).values():
            if statements:
                return statements[0]
        return None

    def get_claims(self, entity_id: str, prop: str) -> list[dict]:
        data = self._request(
            "GET", {"action": "wbgetclaims", "entity": entity_id, "property": prop}
        )
        return (data.get("claims") or {}).get(prop, [])

    def set_qualifier(
        self, guid: str, snak_hash: str, prop: str, value: str, summary: str
    ) -> dict:
        return self._edit(
            {
                "action": "wbsetqualifier",
                "claim": guid,
                "snakhash": snak_hash,
                "property": prop,
                "snaktype": "value",
                "value": json.dumps(value),
                "summary": summary,
            }
        )

    def remove_qualifier(self, guid: str, snak_hash: str, summary: str) -> dict:
        return self._edit(
            {
                "action": "wbremovequalifiers",
                "claim": guid,
                "qualifiers": snak_hash,
                "summary": summary,
            }
        )

    def set_reference(
        self, guid: str, ref_hash: str, snaks: dict, order: list[str], summary: str
    ) -> dict:
        """Replaces all snaks of the reference."""
        return self._edit(
            {
                "action": "wbsetreference",
                "statement": guid,
                "reference": ref_hash,
                "snaks": json.dumps(snaks),
                "snaks-order": json.dumps(order),
                "summary": summary,
            }
        )

    def remove_reference(self, guid: str, ref_hash: str, summary: str) -> dict:
        return self._edit(
            {
                "action": "wbremovereferences",
                "statement": guid,
                "references": ref_hash,
                "summary": summary,
            }
        )
