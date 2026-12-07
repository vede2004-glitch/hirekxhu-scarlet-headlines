"""
Tartós cikkarchívum az AI-összesített hírekhez.

A news.json csak az utolsó 24 órát tartja meg, ezért a /hir/<slug> oldalak
egy nap után 404-et adnának. Ez a modul minden szintetizált cikket elment:

  archive/ÉÉÉÉ-HH-NN.json   – az adott (UTC) napon először megjelent cikkek
  archive/index.json        – keresőtábla a frontend számára:
      {
        "items": { "<group_id>": {"d": "ÉÉÉÉ-HH-NN", "s": "<aktuális slug>", "t": <published_at>,
                                  "h": "<cím>", "c": "<kategória>", "g": [<címkék>], "n": <források száma>} },
        "slugs": { "<bármely korábbi vagy mostani slug>": "<group_id>" }
      }

A slug pontosan úgy készül, mint a frontend src/lib/news-slug.ts-ében, így a
megosztott linkek a cím későbbi frissítése után is működnek (a régi slug is
az indexben marad).
"""
import json
import os
import re
import unicodedata
from datetime import datetime, timezone

ARCHIVE_DIR = "archive"
INDEX_FILE = os.path.join(ARCHIVE_DIR, "index.json")

# Ezek a mezők kerülnek az archívumba (a news.json elemeinek szerkezete).
KEEP_FIELDS = [
    "group_id", "tags", "category", "image", "is_synthesized",
    "sources_count", "sources", "published_at", "title_hu", "lead_hu", "content_hu",
]


def news_slug(title: str, published_at) -> str:
    """A frontend newsSlug() Python-megfelelője (src/lib/news-slug.ts)."""
    text = unicodedata.normalize("NFD", title or "")
    text = re.sub(r"[̀-ͯ]", "", text).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "hir"
    if published_at:
        try:
            dt = datetime.fromtimestamp(int(published_at), tz=timezone.utc)
            return f"{text}-{dt.strftime('%Y-%m-%d-%H-%M-%S')}"
        except (ValueError, OverflowError, OSError):
            pass
    return text


def _day_of(published_at) -> str:
    return datetime.fromtimestamp(int(published_at or 0), tz=timezone.utc).strftime("%Y-%m-%d")


def _load(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Nem sikerült beolvasni: {path} ({e})")
    return default


def _save(path, data):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _list_fields(it: dict) -> dict:
    """Az indexben a listázó oldalaknak (/osszes, /tag) szükséges mezők."""
    return {"h": it.get("title_hu") or "", "c": it.get("category") or "Általános",
            "g": it.get("tags") or [], "n": len(it.get("sources") or [])}


def archive_items(items: list) -> int:
    """Szintetizált cikkek felvétele / frissítése az archívumban. Visszaadja a változott cikkek számát."""
    candidates = [
        it for it in items
        if isinstance(it, dict) and it.get("is_synthesized") and not it.get("rejected")
        and it.get("group_id") and it.get("title_hu") and it.get("published_at")
    ]
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    index = _load(INDEX_FILE, {"items": {}, "slugs": {}})
    index.setdefault("items", {})
    index.setdefault("slugs", {})
    index_before = json.dumps(index, sort_keys=True)

    day_files: dict = {}
    dirty_days: set = set()
    changed = 0

    def load_day(day):
        if day not in day_files:
            day_files[day] = {
                a["group_id"]: a
                for a in _load(os.path.join(ARCHIVE_DIR, f"{day}.json"), [])
                if isinstance(a, dict) and a.get("group_id")
            }
        return day_files[day]

    # A listázó mezők (h, c, g, n) nélküli régi bejegyzések pótlása a napi fájlokból.
    for g_id, meta in index["items"].items():
        if "h" not in meta and DAY_RE.match(meta.get("d", "")):
            a = load_day(meta["d"]).get(g_id)
            if a:
                meta.update(_list_fields(a))

    for it in candidates:
        g_id = it["group_id"]
        entry = {k: it.get(k) for k in KEEP_FIELDS if k in it}
        slug = news_slug(it["title_hu"], it["published_at"])

        known = index["items"].get(g_id)
        day = known["d"] if known else _day_of(it["published_at"])

        if load_day(day).get(g_id) != entry:
            day_files[day][g_id] = entry
            dirty_days.add(day)
            changed += 1

        # A listázó oldalak (/osszes, /tag) csak az indexből dolgoznak, napi fájlok nélkül.
        index["items"][g_id] = {"d": day, "s": slug, "t": int(it["published_at"]), **_list_fields(it)}
        index["slugs"][slug] = g_id

    for day in dirty_days:
        ordered = sorted(day_files[day].values(), key=lambda a: a.get("published_at", 0), reverse=True)
        _save(os.path.join(ARCHIVE_DIR, f"{day}.json"), ordered)

    if json.dumps(index, sort_keys=True) != index_before:
        _save(INDEX_FILE, index)
    return changed
