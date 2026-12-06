"""Smoke-test every external source. Run: .venv/bin/python -m scripts.check_sources"""
import sys
import time
import urllib.robotparser

import psycopg
import requests
from bs4 import BeautifulSoup
from groq import Groq

from src import config

UA = {"User-Agent": "opm-breakout-tracker/0.1"}
T = 15


def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=T, **kw)
    return r


def kworb_robots():
    r = get("https://kworb.net/robots.txt")
    if r.status_code == 404:
        return "no robots.txt"
    r.raise_for_status()
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(r.text.splitlines())
    ok = rp.can_fetch("*", "https://kworb.net/spotify/country/")
    return f"/spotify/country/ {'allowed' if ok else 'DISALLOWED'} for *"


def kworb_ph():
    r = get("https://kworb.net/spotify/country/ph_daily.html")
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    rows = soup.find_all("tr")
    data = [tr for tr in rows if tr.find("td")]
    first = " | ".join(td.get_text(" ", strip=True) for td in data[0].find_all("td")[:3])
    head = [th.get_text(strip=True) for th in rows[0].find_all("th")]
    date = next((s.strip() for s in soup.stripped_strings if "20" in s and len(s) < 60), "?")
    return f"{len(rows)} rows, cols={head}, first: {first}, page text w/ date: {date!r}"


def youtube():
    if not config.YOUTUBE_API_KEY:
        raise RuntimeError("YOUTUBE_API_KEY not set")
    r = get("https://www.googleapis.com/youtube/v3/videos",
            params={"part": "statistics", "id": "dQw4w9WgXcQ", "key": config.YOUTUBE_API_KEY})
    r.raise_for_status()
    return "viewCount=" + r.json()["items"][0]["statistics"]["viewCount"]


def groq():
    if not config.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY not set")
    c = Groq(api_key=config.GROQ_API_KEY, timeout=T).chat.completions.create(
        model="openai/gpt-oss-120b", max_tokens=20,
        messages=[{"role": "user", "content": "Reply with OK"}])
    return f"model={c.model}, total_tokens={c.usage.total_tokens}"


def supabase():
    if not config.SUPABASE_DB_URL:
        raise RuntimeError("SUPABASE_DB_URL not set")
    with psycopg.connect(config.SUPABASE_DB_URL, connect_timeout=T) as conn:
        v = conn.execute("select version()").fetchone()[0]
    return " ".join(v.split()[:2])


def discord():
    if not config.DISCORD_WEBHOOK_URL:
        raise RuntimeError("DISCORD_WEBHOOK_URL not set")
    r = get(config.DISCORD_WEBHOOK_URL)
    r.raise_for_status()
    return f"webhook valid, name={r.json().get('name')!r}"


def musicbrainz():
    url = "https://musicbrainz.org/ws/2/artist/?query=artist:Ben%26Ben&fmt=json&limit=1"
    r = get(url)
    if r.status_code == 503:
        time.sleep(2)
        r = get(url)
    r.raise_for_status()
    a = r.json()["artists"][0]
    return f"{a['name']} (country={a.get('country')}, area={a.get('area', {}).get('name')})"


CHECKS = [kworb_robots, kworb_ph, youtube, groq, supabase, discord, musicbrainz]
OPTIONAL = {"musicbrainz"}  # WARN only, not counted in exit code


def scrub(msg):
    for s in (config.SUPABASE_DB_URL, config.YOUTUBE_API_KEY, config.GROQ_API_KEY, config.DISCORD_WEBHOOK_URL):
        if s:
            msg = msg.replace(s, "***")
    return msg


def main():
    failed = 0
    for fn in CHECKS:
        try:
            print(f"OK  {fn.__name__}: {scrub(fn())}")
        except Exception as e:
            if fn.__name__ in OPTIONAL:
                print(f"WARN {fn.__name__}: {type(e).__name__}: {scrub(str(e))[:300]}")
                continue
            failed += 1
            print(f"FAIL {fn.__name__}: {type(e).__name__}: {scrub(str(e))[:300]}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
