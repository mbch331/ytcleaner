"""Turn a (wrong) P2397 value into a YouTube channel id."""

import re
from html.parser import HTMLParser
from urllib.parse import quote_plus

import requests

CHANNEL_ID_RE = re.compile(r"UC[-_A-Za-z0-9]{21}[AQgw]")
CHANNEL_URL_RE = re.compile(r"youtube\.com/channel/(UC[-_A-Za-z0-9]{21}[AQgw])\b")
YOUTUBE_URL_RE = re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/", re.IGNORECASE)
VIDEO_RE = re.compile(r"watch\?|playlist\?", re.IGNORECASE)

# Skip the EU cookie consent interstitial
CONSENT_COOKIES = {"SOCS": "CAI", "CONSENT": "YES+"}


class ChannelLookupError(Exception):
    """YouTube could not be reached; the value must be left alone."""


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


def page_url(value: str) -> str:
    if YOUTUBE_URL_RE.match(value):
        return value
    return "https://www.youtube.com/" + quote_plus(value, safe="/@")


def resolve_channel_id(value: str, session: requests.Session) -> str | None:
    """
    Returns the channel id, '' when the value is unfixable (should be
    removed), or None when the page exists but shows no channel (skip).
    Raises ChannelLookupError on network/server errors.
    """
    value = value.strip()
    m = CHANNEL_ID_RE.search(value)
    if m:
        return m.group(0)
    if VIDEO_RE.search(value):
        return ""

    url = page_url(value)
    try:
        resp = session.get(url, cookies=CONSENT_COOKIES, timeout=30)
    except requests.RequestException as e:
        raise ChannelLookupError(f"{url}: {e}") from e
    if resp.status_code in (404, 410):
        return ""
    if not resp.ok:
        raise ChannelLookupError(f"{url}: HTTP {resp.status_code}")
    return extract_channel_id(resp.text)
