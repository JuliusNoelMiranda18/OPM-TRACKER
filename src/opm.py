"""Label each charting song as OPM (Original Pilipino Music).

Rule: a song is "opm" if the artist is Filipino OR the lyrics are Tagalog/Filipino;
"not_opm" only if both are clearly not; otherwise "unknown". See label_songs().
Artist nationality, in priority order: data/artist_overrides.csv, MusicBrainz positive
PH evidence, Groq. Lyric language: data/song_overrides.csv, then Groq. Groq sees artist names and song titles,
nothing else, and answers are cached, so each artist/song is asked once.

Depends on: requests (MusicBrainz), groq, src.config; data/artist_overrides.csv,
data/song_overrides.csv, data/cache/opm_labels.json, data/cache/groq_labels.json.
Used by: daily, scripts/review_opm, scripts/load_history (artist_evidence). The JSON caches are
local only; daily passes labels already stored in dim_track to label_songs so they are not redone.
"""
import csv
import json
import re
import time
from pathlib import Path

import requests
from groq import Groq

from src import config

URL = "https://musicbrainz.org/ws/2/artist/"
# MusicBrainz asks clients for a contact; the repo URL only (owner-approved), never an email.
HEADERS = {"User-Agent": "opm-breakout-tracker/0.1 (+https://github.com/JuliusNoelMiranda18/OPM-TRACKER)"}
DATA = Path(__file__).resolve().parent.parent / "data"
OVERRIDES_FILE = DATA / "artist_overrides.csv"  # columns: artist,is_opm (true/false),source
SONG_OVERRIDES_FILE = DATA / "song_overrides.csv"  # columns: artist,track,language (tagalog/other),source
CACHE_FILE = DATA / "cache" / "opm_labels.json"  # {artist: {label, source, mb_name, mb_id, country, area, n_matches}}

GROQ_CACHE_FILE = DATA / "cache" / "groq_labels.json"  # {"artists": {...}, "songs": {...}}
MODEL = "openai/gpt-oss-120b"
BATCH = 40  # items per request, sized for the free tier's 8k tokens/minute

PROMPT = """You classify music from the Philippines Spotify chart. You get only artist names and song titles.
%s
Rules: use what you actually know about this specific artist or song. If you do not know it, or several
artists share the name, answer "unsure" rather than guess. A Tagalog title alone is weak evidence (of the
lyrics, and especially of the artist's nationality). Being on the Philippine chart is not evidence.
confidence is "high", "medium" or "low".
Reply with JSON only: {"items": [{"id": 1, "verdict": "...", "confidence": "..."}]}, one item per input id."""
TASKS = {
    "artists": ('Is each artist Filipino (Filipino nationals or a band from the Philippines)? '
                'verdict: "yes", "no" or "unsure".', ("yes", "no", "unsure")),
    "songs": ('What language are each song\'s lyrics? verdict: "tagalog" (Tagalog/Filipino, including '
              'mostly-Tagalog Taglish), "other" or "unsure".', ("tagalog", "other", "unsure")),
}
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


def _song_overrides():
    """Manual lyric languages as {(artist, track) lowercased: verdict dict shaped like Groq's}.

    A missing file means no overrides. Raises ValueError on a language other than
    "tagalog" or "other", so a typo cannot silently change a label.
    """
    if not SONG_OVERRIDES_FILE.exists():
        return {}
    out = {}
    with SONG_OVERRIDES_FILE.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            lang = row["language"].strip().lower()
            if lang not in ("tagalog", "other"):
                raise ValueError(f"bad language in {SONG_OVERRIDES_FILE.name}: {row}")
            key = row["artist"].strip().lower(), row["track"].strip().lower()
            out[key] = {"verdict": lang, "confidence": "high"}
    return out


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


def _mb_evidence(artist):
    """MusicBrainz evidence for an artist, from the cache or a new lookup.

    Args: artist, artist name. Returns the _musicbrainz() dict, or None if the lookup
    failed or matched no name (not cached, so retried next run). New results are saved
    right away. Raises json.JSONDecodeError on a corrupt cache.
    """
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    if artist in cache:
        return cache[artist]
    ev = _musicbrainz(artist)
    if ev:
        cache[artist] = ev
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    return ev


def _ask_groq(kind, items):
    """Return Groq's verdicts for artists or songs, asking only for uncached ones.

    Args: kind, "artists" or "songs"; items, {cache key: dict of names/titles to send}.
    Returns {key: {"verdict", "confidence"}}; keys Groq has not answered are absent
    (callers treat them as unsure). Replies are validated: ids not asked for and bad
    verdicts are ignored, a bad confidence counts as "low". Ignored or missing items
    are not cached, so they are asked again next run. Saved after every batch.
    Never raises for API or reply errors (the daily run must still save): it prints the
    error type, stops asking and returns what it has. 429s are retried by the SDK.
    Raises json.JSONDecodeError on a corrupt cache.
    """
    cache = (json.loads(GROQ_CACHE_FILE.read_text(encoding="utf-8"))
             if GROQ_CACHE_FILE.exists() else {})
    known = cache.setdefault(kind, {})
    new = [k for k in items if k not in known]
    task, verdicts = TASKS[kind]
    try:
        client = Groq(api_key=config.GROQ_API_KEY, max_retries=5, timeout=60) if new else None
        for start in range(0, len(new), BATCH):
            keys = new[start:start + BATCH]
            reply = client.chat.completions.create(
                model=MODEL, temperature=0, reasoning_effort="low", max_completion_tokens=4000,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": PROMPT % task},
                          {"role": "user", "content": json.dumps(
                              [{"id": i, **items[k]} for i, k in enumerate(keys, 1)], ensure_ascii=False)}])
            for a in json.loads(reply.choices[0].message.content)["items"]:
                i = a.get("id") if isinstance(a, dict) else None
                if type(i) is int and 1 <= i <= len(keys) and a.get("verdict") in verdicts:
                    conf = a.get("confidence")
                    known[keys[i - 1]] = {"verdict": a["verdict"],
                                          "confidence": conf if conf in ("high", "medium") else "low"}
            GROQ_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            GROQ_CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    except Exception as e:  # deliberately broad: no Groq problem may lose the day's YouTube data
        print(f"Groq {kind} labelling failed: {type(e).__name__} (unknown, retried next run)")
    return known


def _decide(override, mb, artist_ai, song_ai, manual_song=False):
    """Apply the OPM rule to one song (pure function, no I/O).

    Args: override, "opm"/"not_opm"/None; mb, MusicBrainz evidence or None;
    artist_ai and song_ai, Groq {"verdict", "confidence"} or None; manual_song, True if
    song_ai came from song_overrides.csv instead of Groq.
    Returns {label, verified, reason, artist_verdict, language, flag}. verified is True
    only for an "opm" song backed by a confirmed fact: artist override true, MusicBrainz PH
    evidence with no override, or a tagalog song override. Groq alone never verifies;
    MusicBrainz counts even when same-name artists make it ambiguous (see flag). A low-confidence Groq
    answer counts as unsure, so it can neither make a song opm nor not_opm.
    reason is artist/language/both/override, or "" when nothing decided it.
    flag is "ok" or "check (why; why)".
    """
    unsure = {"verdict": "unsure", "confidence": None}
    a, s = artist_ai or unsure, song_ai or unsure
    mb_ph = bool(mb) and mb["label"] == "opm"
    why = []
    if override:
        artist = "yes" if override == "opm" else "no"
    else:
        artist = "yes" if mb_ph else "unsure" if a["confidence"] == "low" else a["verdict"]
        mb_abroad = bool(mb) and not mb_ph and bool(mb.get("country") or mb.get("area"))
        if (mb_ph and a["verdict"] == "no") or (mb_abroad and a["verdict"] == "yes"):
            why.append("MusicBrainz and Groq disagree")
        if mb and (mb.get("n_matches") or 0) > 1:
            why.append("same-name artists")
        if a["confidence"] == "low":
            why.append("low artist confidence")
    language = "unsure" if s["confidence"] == "low" else s["verdict"]
    if s["confidence"] == "low":
        why.append("low language confidence")

    yes, tagalog = artist == "yes", language == "tagalog"
    if yes or tagalog:
        label = "opm"
        reason = "both" if yes and tagalog else "language" if tagalog else "override" if override else "artist"
    elif artist == "no" and language == "other":
        label, reason = "not_opm", "override" if override else ""
    else:
        label, reason = "unknown", ""
        why.append("unknown")
    fact = override == "opm" or (override is None and mb_ph) or (manual_song and tagalog)
    return {"label": label, "verified": label == "opm" and fact, "reason": reason, "artist_verdict": artist, "language": language,
            "flag": f"check ({'; '.join(why)})" if why else "ok"}


def artist_evidence(artists):
    """Artist nationality backed by facts only (never Groq), for dim_artist. No network.

    Args: artists, iterable of names. Returns {name: (is_opm, opm_source, musicbrainz_id)}
    from the overrides CSV, else cached MusicBrainz evidence (a non-PH hit counts only if it
    has a country or area), else (None, "unknown", None). Raises json.JSONDecodeError on a corrupt cache.
    """
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    out = {}
    for a in set(artists):
        override, mb = _override(a), cache.get(a)
        if override:
            out[a] = (override == "opm", "override", None)
        elif mb and (mb["label"] == "opm" or mb.get("country") or mb.get("area")):
            out[a] = (mb["label"] == "opm", "musicbrainz", mb.get("mb_id"))
        else:
            out[a] = (None, "unknown", None)
    return out


def _apply_overrides(stored, override, by_hand):
    """Re-apply the owner's override files to a label stored in the database (no I/O).

    Args: stored, {label, verified, reason, language} from db.opm_labels; override, the
    artist override or None; by_hand, the song override verdict dict or None.
    Returns stored unchanged without overrides, else a dict with those four keys.
    The artist verdict is inferred from the stored label and reason. An overridden result of
    "unknown" gets reason "override" so the upsert replaces the old label.
    """
    if not (override or by_hand):
        return stored
    label, reason = stored["label"], stored["reason"]
    by_artist = reason in ("artist", "both") or (reason == "override" and label == "opm")
    artist = "yes" if by_artist else "no" if label == "not_opm" else "unsure"
    song = by_hand or {"verdict": stored["language"] or "unsure", "confidence": "high"}
    out = _decide(override, None, {"verdict": artist, "confidence": "high"}, song, bool(by_hand))
    # a fact about the artist found earlier still holds when only the song is overridden
    if not override and by_artist and stored["verified"]:
        out["verified"] = True
    if out["label"] == "unknown":
        out["reason"] = "override"
    return {k: out[k] for k in ("label", "verified", "reason", "language")}


def label_songs(songs, stored=None):
    """Label songs as OPM.

    Args: songs, iterable of (artist, track) pairs; stored, optional {(artist, track):
    {label, verified, reason, language}} already in the database. Those get only the override
    files applied (no MusicBrainz or Groq) and their result has just those four keys.
    Returns {(artist, track): {label, verified, reason, artist_verdict, language, flag, mb}},
    where mb is the MusicBrainz evidence dict or None. Looks up uncached artists on
    MusicBrainz (>= 1 s each) and asks Groq for uncached artists and songs.
    Network and Groq failures give "unknown"; a corrupt cache raises json.JSONDecodeError, a bad song override ValueError.
    """
    stored = stored or {}
    songs = list(dict.fromkeys(songs))
    manual = _song_overrides()
    out = {(a, t): _apply_overrides(stored[a, t], _override(a), manual.get((a.strip().lower(), t.strip().lower())))
           for a, t in songs if (a, t) in stored}
    songs = [s for s in songs if s not in stored]
    titles = {}
    for artist, track in songs:
        titles.setdefault(artist, []).append(track)
    mb = {a: _mb_evidence(a) for a in titles}
    # Titles go along with the artist only to help identify which artist is meant.
    artist_ai = _ask_groq("artists", {a: {"artist": a, "titles": t[:3]} for a, t in titles.items()})
    keys = {(a, t): f"{a}\t{t}" for a, t in songs}
    song_ai = _ask_groq("songs", {keys[a, t]: {"artist": a, "title": t} for a, t in songs})
    for a, t in songs:
        by_hand = manual.get((a.strip().lower(), t.strip().lower()))
        out[a, t] = {**_decide(_override(a), mb[a], artist_ai.get(a),
                               by_hand or song_ai.get(keys[a, t]), bool(by_hand)),
                     "mb": mb[a]}
    return out
