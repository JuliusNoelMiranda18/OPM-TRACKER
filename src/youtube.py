"""YouTube Data API v3 helpers: find a song's video and read its public stats.

Three jobs:
  1. find_video_id(): one search per song (1 unit, own bucket of 100 calls/day) -> top video id.
  2. fetch_stats(): views/likes/comments for many video ids, 50 per call (1 unit per call, separate 10,000/day bucket).
  3. get_video_ids(): resolve ids for many songs using a JSON cache, so each song is searched once ever.

Depends on: requests (REST calls, no Google client), src.config (YOUTUBE_API_KEY).
Used by: daily (Stage 1.5). Cache file: data/cache/video_ids.json (daily seeds it from dim_track).
"""
import json
from pathlib import Path

import requests

from src.config import YOUTUBE_API_KEY

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
HEADERS = {"User-Agent": "opm-breakout-tracker/0.1"}  # generic UA, no personal info
CACHE_FILE = Path(__file__).resolve().parent.parent / "data" / "cache" / "video_ids.json"  # {spotify_id: video_id}


def find_video_id(track, artist):
    """Search YouTube for a song and return the top result's video id.

    Args: track, song title; artist, artist name. Costs 1 unit of the 100/day search bucket.
    Returns the videoId string, or None if the search has no results.
    Raises requests.HTTPError on any non-200 response (including quotaExceeded).
    """
    # One search, top result only. Key goes in a header, not the URL, so requests errors cannot print it.
    r = requests.get(SEARCH_URL, headers={**HEADERS, "X-goog-api-key": YOUTUBE_API_KEY}, timeout=15, params={
        "part": "snippet", "type": "video", "maxResults": 1,
        "q": f"{artist} {track}"})
    r.raise_for_status()
    items = r.json().get("items", [])
    return items[0]["id"]["videoId"] if items else None


def fetch_stats(video_ids):
    """Fetch public statistics for many videos.

    Args: video_ids, list of YouTube video id strings. 1 unit per batch of 50, from the 10,000/day bucket.
    Returns {video_id: {"views", "likes", "comments"}} with ints, or None for a
    count that is hidden (key missing). An id absent from the response (deleted or
    private video) gets all three as None. Raises requests.HTTPError on a non-200.
    """
    # Every requested id starts as all-None, so deleted videos still appear in the result.
    out = {v: {"views": None, "likes": None, "comments": None} for v in video_ids}
    ids = list(out)  # de-duplicated, order kept
    for i in range(0, len(ids), 50):  # API limit: 50 ids per videos.list call
        r = requests.get(VIDEOS_URL, headers={**HEADERS, "X-goog-api-key": YOUTUBE_API_KEY}, timeout=15, params={
            "part": "statistics", "id": ",".join(ids[i:i + 50])})
        r.raise_for_status()
        for item in r.json().get("items", []):
            s = item.get("statistics", {})
            # The API returns counts as strings, and omits likes/comments when hidden.
            out[item["id"]] = {k: int(s[f]) if f in s else None
                               for k, f in (("views", "viewCount"), ("likes", "likeCount"), ("comments", "commentCount"))}
    return out


def get_video_ids(songs):
    """Resolve a video id for each song, searching only songs not yet cached.

    Args: songs, list of dicts with spotify_id, track, artist.
    Returns {spotify_id: video_id} for every song that has an id (cached or newly found).
    The cache data/cache/video_ids.json is written after EACH successful search, so a
    crash or quota stop loses nothing. On HTTP 429, or 403 quotaExceeded, it stops cleanly,
    prints how many songs still lack an id (they resume next run) and returns the
    partial mapping. A search with no results caches nothing (retried next run).
    Raises requests.HTTPError on any other non-200 response.
    """
    # Load the cache if present; create the folder so the first save works.
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE_FILE.read_text(encoding="utf-8")) if CACHE_FILE.exists() else {}
    for n, s in enumerate(songs):
        if s["spotify_id"] in cache:  # cached: no search, no quota
            continue
        try:
            vid = find_video_id(s["track"], s["artist"])
        except requests.HTTPError as e:
            # Out of searches is expected (429 seen on a GitHub run; 403 quotaExceeded kept): keep what we have.
            resp = e.response
            if resp is not None and (resp.status_code == 429 or resp.status_code == 403 and "quotaExceeded" in resp.text):
                left = sum(1 for x in songs[n:] if x["spotify_id"] not in cache)
                print(f"YouTube search limit reached ({resp.status_code}): {left} songs still have no video id (resume next run)")
                break
            raise
        if vid is None:
            print(f"no YouTube result for {s['artist']} - {s['track']} (will retry next run)")
            continue
        cache[s["spotify_id"]] = vid
        CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")  # save after each find
    return {s["spotify_id"]: cache[s["spotify_id"]] for s in songs if s["spotify_id"] in cache}
