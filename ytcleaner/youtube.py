"""Turn a (wrong) P2397 value into a YouTube channel id."""

import re
import time
from html.parser import HTMLParser
from urllib.parse import quote_plus, unquote, urlsplit

import requests

CHANNEL_ID_RE = re.compile(r"UC[-_A-Za-z0-9]{21}[AQgw]")
CHANNEL_URL_RE = re.compile(r"youtube\.com/channel/(UC[-_A-Za-z0-9]{21}[AQgw])\b")
# The scheme is optional: values like "youtube.com/@name" occur as well
YOUTUBE_URL_RE = re.compile(
    r"^(https?:)?(?://)?(?:[a-z0-9-]+\.)*(?:youtube\.com|youtu\.be)/", re.IGNORECASE
)
VIDEO_RE = re.compile(
    r"watch\?|playlist\?|\byoutu\.be/[-_a-z0-9]{11}(?![-_a-z0-9])", re.IGNORECASE
)
# Only as first part of the path: "@name/shorts/" is a tab of a channel
VIDEO_PATH_RE = re.compile(
    rf"(?:{YOUTUBE_URL_RE.pattern}|^/*)(?:shorts|live|embed)/", re.IGNORECASE
)
# Query of a share link like "@name?si=abc", but not a name like "Who? Me"
QUERY_RE = re.compile(r"(?<=.)\?\w+=.*")
# First part of a YouTube path that is never a channel name
PATH_PREFIXES = {"c", "channel", "embed", "live", "playlist", "shorts", "user", "watch"}

# Skip the EU cookie consent interstitial
CONSENT_COOKIES = {"SOCS": "CAI", "CONSENT": "YES+"}

REQUEST_DELAY = 1.0  # seconds before every request to YouTube


class ChannelLookupError(Exception):
    """YouTube could not be reached; the value must be left alone."""


class YouTubeThrottled(ChannelLookupError):
    """HTTP 429: further lookups should wait for a next run."""


class _CanonicalUrlParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property") == "og:url" and a.get("content"):
            self.urls.append(a["content"])
        elif tag == "link" and a.get("rel") == "canonical" and a.get("href"):
            self.urls.append(a["href"])


def extract_channel_id(html: str) -> str | None:
    """Channel id from the og:url / canonical link of a YouTube page."""
    parser = _CanonicalUrlParser()
    parser.feed(html)
    for url in parser.urls:
        m = CHANNEL_URL_RE.search(url)
        if m:
            return m.group(1)
    return None


def page_urls(value: str) -> list[str]:
    """Candidate pages for a value, most likely first."""
    base = "https://www.youtube.com/"
    m = YOUTUBE_URL_RE.match(value)
    if m:
        url = value if m.group(1) else "https://" + value.lstrip("/")
        parts = urlsplit(url)
        name = parts.path.strip("/")
        if (
            not name
            or "/" in name
            or name.startswith("@")
            or name.lower() in PATH_PREFIXES
            or parts.netloc.lower().endswith("youtu.be")
        ):
            return [url]
        # youtube.com/name can be a 404 while youtube.com/@name exists
        return [url] + [base + p for p in (f"@{name}", f"user/{name}", f"c/{name}")]
    name = QUERY_RE.sub("", value.lstrip("/"))
    path = quote_plus(unquote(name), safe="/@")
    if "/" in path or path.startswith("@"):
        return [base + path]
    # A bare name usually means youtube.com/name, see also above
    return [base + p for p in (path, f"@{path}", f"user/{path}", f"c/{path}")]


def resolve_without_lookup(value: str) -> str | None:
    """Channel id in the value, '' for a video or playlist, None if unknown."""
    m = CHANNEL_ID_RE.search(value)
    if m:
        return m.group(0)
    if VIDEO_RE.search(value) or VIDEO_PATH_RE.match(value.strip()):
        return ""
    return None


def resolve_channel_id(value: str, session: requests.Session) -> str | None:
    """
    Returns the channel id, '' when the value is unfixable (should be
    removed), or None when a page exists but shows no channel (skip).
    Raises ChannelLookupError on network/server errors.
    """
    value = value.strip()
    known = resolve_without_lookup(value)
    if known is not None:
        return known

    for url in page_urls(value):
        time.sleep(REQUEST_DELAY)
        try:
            resp = session.get(url, cookies=CONSENT_COOKIES, timeout=30)
        except requests.RequestException as e:
            raise ChannelLookupError(f"{url}: {e}") from e
        if resp.status_code in (404, 410):
            continue
        if resp.status_code == 429:
            raise YouTubeThrottled(f"{url}: HTTP 429")
        if not resp.ok:
            raise ChannelLookupError(f"{url}: HTTP {resp.status_code}")
        # No channel: a page like youtube.com/premium, not a missing name
        return extract_channel_id(resp.text)
    # Only remove when none of the candidate pages exist
    return ""
