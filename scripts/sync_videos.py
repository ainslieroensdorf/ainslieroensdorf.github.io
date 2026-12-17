"""Refresh the Hugo video catalogue without API credentials or repository writes."""
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL = "UCPq8I3W0U7g9Kf62oonJIFQ"
FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=" + CHANNEL
ARCHIVE = "https://ainslie-roensdorf.com/videos/uploads.json"
ROOT = Path(__file__).resolve().parents[1]
CATALOGUE = ROOT / "data/youtube.json"
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; AinslieVideoSync/1.0; +https://ainslie-roensdorf.com)"}), timeout=20) as response:
        return response.read(4_000_000)


def parse_feed(xml):
    entries = ET.fromstring(xml).findall("a:entry", NS)
    result = []
    for entry in entries:
        if entry.findtext("yt:channelId", namespaces=NS) != CHANNEL:
            raise ValueError("Unexpected channel")
        result.append({"id": entry.findtext("yt:videoId", namespaces=NS),
                       "title": entry.findtext("a:title", namespaces=NS)})
    if not result:
        raise ValueError("Empty YouTube feed")
    return result


def merge(*lists):
    seen = {}
    for videos in lists:
        for video in videos:
            key, title = video["id"], video["title"]
            if not re.fullmatch(r"[\w-]{11}", key, re.ASCII) or not isinstance(title, str) or not title.strip():
                raise ValueError("Invalid video entry")
            seen.setdefault(key, {"id": key, "title": title})
    return list(seen.values())


def main():
    seed = json.loads(CATALOGUE.read_text())
    try:
        previous = merge(json.loads(fetch(ARCHIVE)))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        previous = []
    try:
        latest = parse_feed(fetch(FEED))
    except (OSError, ET.ParseError, ValueError) as error:
        print("YouTube unavailable, keeping the existing catalogue:", error, file=sys.stderr)
        latest = []
    videos = merge(latest, previous, seed)
    print(f"{len(videos)} videos, {len(latest)} in the current feed")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print("changed=" + str(videos != previous).lower(), file=out)
    encoded = json.dumps(videos, ensure_ascii=False, indent=2) + "\n"
    CATALOGUE.write_text(encoded)
    archive = ROOT / "static/videos/uploads.json"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text(encoded)


if __name__ == "__main__":
    main()
