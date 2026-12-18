"""Mail notifications to the maintainer."""

import html
import re
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from . import config

HTML_TEMPLATE = (
    '<!DOCTYPE html><html><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
    "</head><body>{}</body></html>"
)


def send(subject: str, body: str, html_body: str | None = None) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr(config.MAIL_FROM)
    msg["To"] = formataddr(config.MAIL_TO)
    msg["Reply-To"] = formataddr(config.MAIL_TO)
    msg.set_content(body)
    if html_body is not None:
        msg.add_alternative(HTML_TEMPLATE.format(html_body), subtype="html")
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=60) as smtp:
        smtp.send_message(msg)


def send_result(lines: list[str]) -> None:
    body_html = "".join(f"<p>{line}</p>" for line in lines)
    body_text = "\n".join(_strip_tags(line) for line in lines)
    send("YTCleaner result log", body_text, body_html)


def send_error(text: str) -> None:
    send("Error on YTCleaner", text)


def send_skipped(reason: str) -> None:
    send(
        "YTCleaner run skipped",
        f"{reason}\n\nNothing was changed; the next scheduled run will try again.",
    )


def _strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))
