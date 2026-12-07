"""Futtatás: python test_archivalas.py

A Python (archivalas.news_slug) és a weboldal (src/lib/news-slug.ts) linkképzésének
egyeznie kell, különben az archív cikkek linkjei 404-et adnak. A közös példák:
src/lib/slug-examples.json (a news-slug.test.ts is ezeket ellenőrzi)."""
import json
from archivalas import news_slug

with open("src/lib/slug-examples.json", encoding="utf-8") as f:
    for case in json.load(f):
        got = news_slug(case["title"], case["published_at"])
        assert got == case["slug"], f"{case['title']!r}: {got!r} != {case['slug']!r}"
print("ok: a Python és a weboldal ugyanúgy képzi a linket")
