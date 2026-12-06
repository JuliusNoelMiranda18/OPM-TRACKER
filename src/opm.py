"""Decide whether an artist is OPM (Original Pilipino Music).

Order of checks in is_opm():
  1. data/artist_overrides.csv (manual fixes, always win).
  2. data/cache/opm_labels.json (earlier MusicBrainz answers, no request).
  3. MusicBrainz artist search (top 5 hits; a name-matching hit with country PH, or
     area/begin-area "Philippines" or a PH_PLACES place (also minus " city") -> opm).
     Hits' names must match the chart name, else the result is "unknown".

Depends on: requests (REST call, no key needed).
Used by: daily (Stage 1.5). The cache moves to the database in Stage 2.3.
"""
import csv
import json
import re
import time
from pathlib import Path

import requests

URL = "https://musicbrainz.org/ws/2/artist/"
HEADERS = {"User-Agent": "opm-breakout-tracker/0.1"}  # generic UA, no personal info
DATA = Path(__file__).resolve().parent.parent / "data"
OVERRIDES_FILE = DATA / "artist_overrides.csv"  # columns: artist,is_opm (true/false)
CACHE_FILE = DATA / "cache" / "opm_labels.json"  # {artist: {label, source, mb_name, mb_id, country, area, n_matches}}

EVIDENCE_KEYS = ("label", "source", "mb_name", "mb_id", "country", "area", "n_matches")
# MusicBrainz often gives a city/region instead of "Philippines" (Ben&Ben -> Manila).
# shortcut: hand-made list, lowercase; add a place here when a real PH artist is missed.
PH_PLACES = {p.lower() for p in (
    "Philippines", "Manila", "Quezon City", "Makati", "Pasig", "Taguig", "Mandaluyong",
    "Pasay", "Caloocan", "Marikina", "Paranaque", "Parañaque", "Las Pinas", "Las Piñas",
    "Muntinlupa", "San Juan", "Valenzuela", "Malabon", "Navotas", "Pateros", "Cebu City",
    "Cebu", "Davao City", "Davao", "Baguio", "Iloilo City", "Iloilo", "Bacolod",
    "Cagayan de Oro", "Zamboanga City", "General Santos", "Angeles", "Antipolo", "Cavite",
    "Laguna", "Bulacan", "Pampanga", "Batangas", "Rizal", "Quezon", "Pangasinan", "Tarlac",
    "Metro Manila", "National Capital Region", "Luzon", "Visayas", "Mindanao")}


def _override(artist):
    """Look the artist up in the manual overrides CSV.

    Args: artist, artist name (matched case-insensitively, whitespace stripped).
    Returns "opm" or "not_opm" if listed, else None. A missing file or a
    header-only file means no overrides. Any is_opm value other than "true" counts as false.
    """
    if not OVERRIDES_FILE.exists():
        return None
    key = artist.strip().lower()
    with OVERRIDES_FILE.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row["artist"].strip().lower() == key:
                return "opm" if row["is_opm"].strip().lower() == "true" else "not_opm"
    return None


def _norm(name):
    """Normalise a name for comparison: lowercase, stripped, "and" same as "&", no spaces around "&"."""
    return re.sub(r"\s*(&|\band\b)\s*", "&", name.strip().lower())


def _musicbrainz(artist):
    """Ask MusicBrainz for the top 5 artist hits and judge the ones named like the artist.

    Args: artist, artist name. Makes one request (two if the first gets HTTP 503)
    and always sleeps 1 s afterwards to respect MusicBrainz's 1 request/second rule.
    Returns an evidence dict (EVIDENCE_KEYS, "source" is "musicbrainz") built from
    the name-matching hits: label "opm" if any matching hit's country is "PH" or its
    area (else begin-area) name is in PH_PLACES (case-insensitive, also with a trailing
    " city" removed, so "Baguio City" matches "Baguio"); evidence is from that hit.
    Otherwise "not_opm" with the first matching hit's evidence. "n_matches" is the
    number of matching hits (>1 = ambiguous same-name artists). Returns None if the
    lookup failed (503 twice, request error, bad JSON) or no hit's name matches the
    chart name (a wrong person must not decide the label). Never raises.
    """
    try:
        def get():
            return requests.get(URL, headers=HEADERS, timeout=15, params={
                "query": f"artist:{artist}", "fmt": "json", "limit": 5})
        r = get()
        if r.status_code == 503:  # MusicBrainz is flaky: one retry after 2 s
            time.sleep(2)
            r = get()
        r.raise_for_status()
        hits = r.json().get("artists", [])
    except (requests.RequestException, ValueError) as e:
        print(f"MusicBrainz lookup failed for {artist!r}: {type(e).__name__} (will retry next run)")
        return None
    finally:
        time.sleep(1)  # 1 request/second rule
    # Name check: keep only hits whose name matches the chart name.
    matches = [h for h in hits if _norm(h.get("name", "")) == _norm(artist)]
    if not matches:
        print(f"MusicBrainz found no name match for {artist!r} (unknown)")
        return None

    def area_of(h):  # area, falling back to begin-area when the artist has no area
        return (h.get("area") or h.get("begin-area") or {}).get("name")

    def ph(h):
        a = (area_of(h) or "").strip().lower()
        return h.get("country") == "PH" or a in PH_PLACES or a.removesuffix(" city") in PH_PLACES
    # Same-name artists: any PH match wins, evidence from that hit; else the first match.
    hit = next((h for h in matches if ph(h)), matches[0])
    return {"label": "opm" if ph(hit) else "not_opm", "source": "musicbrainz",
            "mb_name": hit.get("name"), "mb_id": hit.get("id"),
            "country": hit.get("country"), "area": area_of(hit), "n_matches": len(matches)}


def get_evidence(artist):
    """Return the stored evidence for an artist without any request.

    Args: artist, artist name.
    Returns a dict with all EVIDENCE_KEYS (missing ones None) from the override CSV
    (source "override", no MusicBrainz fields) or the cache (old entries work), or
    None if the artist has neither. Raises json.JSONDecodeError on a corrupt cache.
    """
    # Overrides win and carry no MusicBrainz evidence.
    label = _override(artist)
    if label:
        return {**dict.fromkeys(EVIDENCE_KEYS), "label": label, "source": "override"}
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    if artist in cache:
        return {**dict.fromkeys(EVIDENCE_KEYS), **cache[artist]}
    return None


def is_opm(artist):
    """Classify an artist as OPM.

    Args: artist, artist name string.
    Returns "opm", "not_opm", or "unknown" (MusicBrainz failed, found nothing, or
    the top hit's name did not match). Callers should treat "unknown" as NOT OPM.
    Overrides win, then the cache, then MusicBrainz; real lookups are cached with
    their evidence in data/cache/opm_labels.json right away (folder created if
    missing). "unknown" is never cached, so it is retried next run.
    Raises nothing for network problems; a corrupt cache file raises json.JSONDecodeError.
    """
    # 1-2. Override or cache hit: no request.
    found = get_evidence(artist)
    if found:
        return found["label"]
    # 3. Ask MusicBrainz; save after each lookup so a crash loses nothing.
    ev = _musicbrainz(artist)
    if ev is None:
        return "unknown"
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cache[artist] = ev
    CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    return ev["label"]
