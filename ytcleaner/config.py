"""Settings for YTCleaner. Secrets come from the environment."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("YTCLEANER_DATA_DIR", ROOT / "data"))
TSV_LOG = DATA_DIR / "ytcleaner.tsv"
QUERY_FILE = Path(__file__).resolve().parent / "query.sparql"

TIMEZONE = ZoneInfo("Europe/Amsterdam")

USER_AGENT = (
    "Mbchbot/0.1 (https://www.wikidata.org/wiki/User:Mbch331; "
    "mbch331.wikipedia@gmail.com) ytcleaner-python"
)

SPARQL_URL = "https://query.wikidata.org/sparql"
API_URL = "https://www.wikidata.org/w/api.php"
PROPERTY = "P2397"

# Value that is known to be wrong but must not be touched
SKIP_VALUES = {"UCD4KovqgUQaPuRKOFyMyt"}

SMTP_HOST = os.environ.get("YTCLEANER_SMTP_HOST", "mail.tools.wmcloud.org")
SMTP_PORT = int(os.environ.get("YTCLEANER_SMTP_PORT", "25"))
MAIL_FROM = ("YouTube Channel ID cleaner for Wikidata", "tools.ytcleaner@toolforge.org")
MAIL_TO = ("Mbch331", "mbch331.wikipedia@gmail.com")


def wikidata_credentials() -> tuple[str, str]:
    """Bot password credentials (Special:BotPasswords)."""
    try:
        return os.environ["WIKIDATA_USER"], os.environ["WIKIDATA_PASSWORD"]
    except KeyError as e:
        raise RuntimeError(f"Environment variable {e.args[0]} is not set") from None
