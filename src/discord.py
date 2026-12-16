"""Post text to the Discord webhook, safely.

Depends on: config (DISCORD_WEBHOOK_URL), requests.
Used by: weekly (sends the breakout list and the recap).
The webhook URL is a secret: it is never printed or logged.
"""
import time

import requests

from src import config

MAX_LEN = 1900  # Discord's limit is 2000; margin for safety
PAUSE = 0.5


def _payload(chunk):
    """Build the webhook JSON for one chunk; parse=[] stops all @everyone/@here/role pings."""
    return {"content": chunk, "allowed_mentions": {"parse": []}}


def _chunks(text):
    """Split text on line boundaries into pieces of at most MAX_LEN characters.

    A single line longer than MAX_LEN is hard-cut. Returns a list of strings.
    """
    out, cur = [], ""
    for line in text.split("\n"):
        while len(line) > MAX_LEN:  # hard-cut an over-long line
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:MAX_LEN])
            line = line[MAX_LEN:]
        if cur and len(cur) + 1 + len(line) > MAX_LEN:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out


def _send(url, chunk):
    """POST one chunk. On HTTP 429 wait retry_after (cap 10 s) and retry once.

    Raises requests.HTTPError on any other failure. Errors are re-raised
    without the URL in the message.
    """
    for attempt in (1, 2):
        try:
            r = requests.post(url, json=_payload(chunk), timeout=15)
            if r.status_code == 429 and attempt == 1:
                time.sleep(min(float(r.json().get("retry_after", 1)), 10))
                continue
            r.raise_for_status()
            return
        except requests.RequestException as e:
            # requests puts the URL in its message; drop it
            raise RuntimeError(f"Discord post failed: {type(e).__name__}") from None


def post(text, dry_run=False):
    """Send text to the Discord webhook in order, one request at a time.

    Args:
        text: message; split into chunks of at most 1900 characters.
        dry_run: print the chunks and send nothing (no webhook URL needed).
    Returns: number of chunks sent (or that would be sent in a dry run).
    Raises: RuntimeError if the webhook URL is missing (and not dry_run) or a post fails.
    """
    chunks = _chunks(text)
    if dry_run:
        print("[dry run, not sent]")
        for c in chunks:
            print(c, "\n---")
        return len(chunks)
    url = config.DISCORD_WEBHOOK_URL
    if not url:
        raise RuntimeError("DISCORD_WEBHOOK_URL is not set (see .env.example)")
    for i, c in enumerate(chunks):
        if i:
            time.sleep(PAUSE)
        _send(url, c)
    return len(chunks)
