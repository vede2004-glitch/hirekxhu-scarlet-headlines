"""
Toplista-rangsorolás a news.json elemeire (top_rank, is_top_hero, is_top_list).

Korábban csak a scraper számolta, a szintetizáló pedig rangsor nélkül írta
felül a news.json-t, így az új AI-cikkek a következő scraper-futásig kiestek a
toplistából. Most mindkét script a végén ezt hívja.
"""
import json
import os
import time

MANUAL_TOP_FILE = "manual_top.json"
TOP_SELECTOR_FILE = "top_valaszto.json"
TOP_MIN_ITEMS = 12

URGENT_KEYWORDS = ["rendkívüli", "bejelentés", "friss", "döntés", "kormány", "háború", "katasztrófa", "baleset"]


def load_manual_top_ids(filename: str = MANUAL_TOP_FILE) -> list:
    """Biztonságosan kiolvassa a kézzel kiemelt group_id-kat a manual_top.json fájlból."""
    if not os.path.exists(filename):
        return []
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data = json.load(f)
        raw_ids = []
        if isinstance(data, list):
            raw_ids = data
        elif isinstance(data, dict):
            if isinstance(data.get("group_ids"), list):
                raw_ids = data["group_ids"]
            elif data.get("group_id"):
                raw_ids = [data["group_id"]]
        return [str(gid).strip() for gid in raw_ids if str(gid).strip()]
    except Exception as e:
        print(f"⚠️ Hiba a(z) {filename} beolvasásakor: {e}")
        return []


def importance_score(item: dict, now: float) -> float:
    sources_count = item.get("sources_count") or len(item.get("sources") or []) or 1
    if sources_count <= 1:
        return 0.0

    score = sources_count * 10.0
    text = f"{item.get('title_hu', '')} {item.get('lead_hu', '')}".lower()
    if any(kw in text for kw in URGENT_KEYWORDS):
        score += 5.0

    age_hours = (now - (item.get("published_at") or 0)) / 3600.0
    if age_hours < 3:
        score += 15.0
    elif age_hours < 6:
        score += 8.0
    elif age_hours < 12:
        score += 3.0
    return score


def _first_source(item: dict):
    sources = item.get("sources") or [{}]
    return (sources[0] or {}).get("source")


def apply_ranking(items: list, write_selector: bool = True) -> list:
    """Rangsorolja a listát, beállítja a toplista-mezőket, és a rendezett listát adja vissza."""
    now = time.time()
    for item in items:
        item["sources_count"] = len(item.get("sources") or []) or 1
        item["importance_score"] = importance_score(item, now)

    ordered = sorted(items, key=lambda x: (x.get("importance_score", 0), x.get("published_at", 0)), reverse=True)

    # Kézi felülbírálás (manual_top.json) – ezek kerülnek legelőre, megadott sorrendben.
    forced_ids = load_manual_top_ids()
    forced = sorted(
        (i for i in ordered if i.get("group_id") in forced_ids),
        key=lambda x: forced_ids.index(x["group_id"]),
    )
    rest = [i for i in ordered if i.get("group_id") not in forced_ids]

    # Forrás-kiegyensúlyozás: ugyanaz a forrás legfeljebb kétszer egymás után.
    balanced, skipped = list(forced), []
    for item in rest:
        src = _first_source(item)
        if len(balanced) >= 2 and _first_source(balanced[-1]) == src and _first_source(balanced[-2]) == src:
            skipped.append(item)
        else:
            balanced.append(item)
    final = balanced + skipped

    selector = []
    rank = 1
    for idx, item in enumerate(final):
        is_forced = item.get("group_id") in forced_ids
        if is_forced or item["sources_count"] >= 2 or idx < TOP_MIN_ITEMS:
            item["top_rank"] = rank
            item["is_top_hero"] = rank == 1
            item["is_top_list"] = True
            rank += 1
        else:
            item["top_rank"] = None
            item["is_top_hero"] = False
            item["is_top_list"] = False
        selector.append({
            "top_helyezes": item["top_rank"] or "Nincs a Top listán",
            "cim": item.get("title_hu", ""),
            "group_id": item.get("group_id"),
            "forrasok_szama": item["sources_count"],
            "kategoria": item.get("category", "Általános"),
            "kezileg_kiemelve": is_forced,
        })

    if forced_ids:
        print(f"📌 Kézzel kiemelt csoportok ({MANUAL_TOP_FILE}): {forced_ids}")
    if write_selector:
        with open(TOP_SELECTOR_FILE, "w", encoding="utf-8") as f:
            json.dump(selector, f, ensure_ascii=False, indent=2)
    return final
