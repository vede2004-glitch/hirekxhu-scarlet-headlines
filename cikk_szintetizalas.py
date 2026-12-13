import json
import os
import time
import requests
import hashlib
import re
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI
from archivalas import archive_items
from rangsor import apply_ranking

# ==============================================================================
# 1. KONFIGURÁCIÓ
# ==============================================================================
MEMORY_FILE = "hirek_memoria.json"
OUTPUT_FILE = "src/data/news.json"
# Az AI által elutasított (nem összetartozó) csoportok ujjlenyomata: csak akkor küldjük
# újra, ha új cikk került beléjük.
REJECTED_FILE = "szintezis_elutasitott.json"
# Egy meglévő AI-cikket csak ennyi új forrás után írunk újra.
MIN_NEW_SOURCES_FOR_UPDATE = 2
# Egy AI-híváshoz legfeljebb ennyi forrást töltünk le és küldünk el.
MAX_SOURCES_PER_CALL = 6

os.makedirs("src/data", exist_ok=True)

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
client = OpenAI(api_key=OPENAI_API_KEY)

MODEL_NAME = "gpt-6-luna"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

ALLOWED_CATEGORIES = ["Politika", "Gazdaság", "Sport", "Kultúra", "Bulvár", "Általános"]

# ==============================================================================
# 2. SEGÉDFUNKCIÓK
# ==============================================================================
def slugify(text: str) -> str:
    """Ékezetmentesíti és URL-baráttá alakítja a magyar karaktereket."""
    if not text:
        return ""
    char_map = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ő': 'o', 'ú': 'u', 'ű': 'u', 'ü': 'u',
        'Á': 'a', 'É': 'e', 'Í': 'i', 'Ó': 'o', 'Ő': 'o', 'Ú': 'u', 'Ű': 'u', 'Ü': 'u'
    }
    for orig, repl in char_map.items():
        text = text.replace(orig, repl)
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s-]', '', text)
    return re.sub(r'[\s-]+', '-', text).strip('-')[:50]

def fix_hungarian_names(text: str) -> str:
    """Biztonsági védőháló a leggyakoribb félreírt magyar nevek javítására."""
    if not text:
        return text
    replacements = {
        "Peter Magyar": "Magyar Péter",
        "Péter Magyar": "Magyar Péter",
        "Viktor Orbán": "Orbán Viktor",
    }
    for wrong, correct in replacements.items():
        if wrong in text:
            text = text.replace(wrong, correct)
    return text

def calculate_fingerprint(articles_or_sources: list) -> str:
    links = [item.get("link", "") for item in articles_or_sources if item.get("link")]
    sorted_links = sorted(list(set(links)))
    return hashlib.md5("|".join(sorted_links).encode("utf-8")).hexdigest()

def group_links(articles: list) -> list:
    return sorted({a.get("link") for a in articles if a.get("link")})

def pick_articles(articles: list, limit: int = MAX_SOURCES_PER_CALL) -> list:
    """A legfrissebb cikkek, forrásonként előbb egy-egy, hogy minél több nézőpont beférjen."""
    newest = sorted(articles, key=lambda a: int(a.get("published_at", a.get("fetched_at", 0))), reverse=True)
    seen, first, rest = set(), [], []
    for a in newest:
        (rest if a.get("source") in seen else first).append(a)
        seen.add(a.get("source"))
    return (first + rest)[:limit]

def load_json(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def fetch_full_article_text(url: str) -> str:
    if not url:
        return ""
    try:
        response = requests.get(url, headers=HEADERS, timeout=8)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        text_blocks = [p.text.strip() for p in soup.find_all("p") if len(p.text.strip()) > 35]
        return "\n\n".join(text_blocks)[:2000]
    except Exception as e:
        print(f"⚠️ Nem sikerült a cikk letöltése ({url}): {e}")
        return ""

def process_single_article(art: dict) -> dict:
    full_text = fetch_full_article_text(art.get("link", ""))
    content_to_use = full_text if len(full_text) > 120 else art.get("summary", "")
    return {
        "source": art.get("source", ""),
        "title": art.get("title", ""),
        "link": art.get("link", ""),
        "image": art.get("image", ""),
        "content": content_to_use
    }

def load_existing_synthesized_articles() -> dict:
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {item["group_id"]: item for item in data if "group_id" in item}
        except Exception as e:
            print(f"⚠️ Nem sikerült beolvasni a meglévő {OUTPUT_FILE} fájlt: {e}")
    return {}

def prepare_prompt_content(articles: list, existing_synthesized_article: dict = None) -> tuple:
    with ThreadPoolExecutor(max_workers=min(len(articles), 5)) as executor:
        scraped_results = list(executor.map(process_single_article, articles))

    sources_used = [{"source": res["source"], "title": res["title"], "link": res["link"]} for res in scraped_results]
    cover_image = articles[0].get("image", "")
    default_cat = articles[0].get("category", "Általános")

    LEGAL_PARAPHRASE_INSTRUCTION = """
SZIGORÚ SZERZŐI JOGI ÉS FORMÁTUMSZABÁLYOK:
1. TELJES ÁTFOGALMAZÁS: TILOS a forrásszövegekből mondatokat szó szerint átvenni!
2. KIZÁRÓLAG TÉNY-KIVONATOLÁS: Csak a puszta tényeket (dátumok, nevek, számok, események) használd fel.
3. SAJÁT SZAVAK: A cikket 100%-ban teljesen új mondatszerkezetekkel írd meg.
4. CÍMKÉK (TAGS): Generálj 3-5 releváns témacímkét (tags) kisbetűvel, ékezetmentes URL-barát formában (pl. "orban-viktor", "fidesz", "inflacio").
"""

    if existing_synthesized_article and existing_synthesized_article.get("is_synthesized") and not existing_synthesized_article.get("rejected"):
        old_title_hu = existing_synthesized_article.get("title_hu", "")
        old_lead_hu = existing_synthesized_article.get("lead_hu", "")
        old_content_hu = existing_synthesized_article.get("content_hu", "")

        new_sources_text = ""
        for idx, res in enumerate(scraped_results, 1):
            new_sources_text += f"\n--- {idx}. ÚJ FORRÁS ({res['source']}): {res['title']} ---\n{res['content']}\n"

        prompt = f"""
Te a magyar hírportál vezető szerkesztője vagy. Korábban már írtál egy összefoglalót, de ÚJ források érkeztek.

{LEGAL_PARAPHRASE_INSTRUCTION}

MÁR MEGLÉVŐ ÖSSZEFOGLALÓ:
Cím: {old_title_hu}
Lead: {old_lead_hu}
Tartalom:
{old_content_hu}

ÚJ FORRÁSOK:
{new_sources_text}

FELADAT:
1. Vizsgáld meg az új forrásokat! Amelyik NEM UGYANARRÓL AZ ESEMÉNYRŐL SZÓL, mint a meglévő összefoglaló, AZT HAGYD KI: ne írd bele, és ne kerüljön a "used_sources_indices" közé!
2. HA az odaillő források új tényt/adatot tartalmaznak, EGÉSZÍTSD KI a gondolatjelekkel (•) kezdődő pontokat!
3. HA nincs odaillő új forrás vagy új információ, állítsd a "skip" mezőt true-ra!
4. Kategóriák: "Politika", "Gazdaság", "Sport", "Kultúra", "Bulvár", "Általános". (Politikai téma esetén KÖTELEZŐ a "Politika").

FORMÁTUMSZABÁLYOK:
- A "content_hu" mezőben KIZÁRÓLAG gondolatjelekkel (•) kezdődő pontokat írj!
- MINDEN PONT ELEJÉN A KULCSÁLLÍTÁST FÉLKÖVÉR MARKDOWN-NAL (**szöveg**) KIEMELD!

JSON SZERKEZET:
{{
  "skip": false,
  "category": "Politika",
  "tags": ["fidesz", "parlament"],
  "title_hu": "Frissített magyar cím",
  "lead_hu": "Frissített 2-3 mondatos lead",
  "content_hu": "• **Dátum vagy Főállítás** első pont...\\n\\n• **Kulcsszó** második pont...",
  "used_sources_indices": [1, 2]
}}
"""
        return prompt, cover_image, sources_used, default_cat

    combined_sources = ""
    for idx, res in enumerate(scraped_results, 1):
        combined_sources += f"\n--- {idx}. FORRÁS: {res['source']} | Cím: {res['title']} ---\n{res['content']}\n"

    prompt = f"""
Te a magyar hírportál vezető szerkesztője vagy. Az alábbiakban megadok több hírforrásból származó cikket egy témacsoportból.

{LEGAL_PARAPHRASE_INSTRUCTION}

FELADAT ÉS SZŰRÉS:
1. Vizsgáld meg a forrásokat! HA BÁRMELYIK NEM UGYANARRÓL AZ ESEMÉNYRŐL SZÓL, AZT HAGYD KI!
2. Ha nem marad legalább 2 összetartozó forrás, állítsd a "skip" mezőt true-ra!
3. Készíts egy összefoglalót MAGYARUL!
4. Kategóriák: "Politika", "Gazdaság", "Sport", "Kultúra", "Bulvár", "Általános". (Politikai téma esetén KÖTELEZŐ a "Politika").

FORMÁTUMSZABÁLYOK:
- A "content_hu" mezőben KIZÁRÓLAG gondolatjelekkel (•) kezdődő pontokat írj!
- MINDEN PONT ELEJÉN A KULCSÁLLÍTÁST FÉLKÖVÉR MARKDOWN-NAL (**szöveg**) KIEMELD!

JSON SZERKEZET:
{{
  "skip": false,
  "category": "Politika",
  "tags": ["orbán-viktor", "eu-csucs"],
  "title_hu": "Magyar cím",
  "lead_hu": "2-3 mondatos lead",
  "content_hu": "• **Dátum vagy Főállítás** első pont...\\n\\n• **Kulcsszó** második pont...",
  "used_sources_indices": [1, 2]
}}

FORRÁSOK:
{combined_sources}
"""
    return prompt, cover_image, sources_used, default_cat

def process_group_direct(g_id: str, articles: list, send_articles: list, existing_synthesized: dict, group_fingerprint: str):
    """Visszatérés: (bejegyzés vagy None, állapot): "ok", "rejected" (új csoport, nem összetartozó),
    "nochange" (frissítés, de nincs új tény) vagy "error"."""
    is_update = bool(existing_synthesized and existing_synthesized.get("is_synthesized") and not existing_synthesized.get("rejected"))
    prompt, cover_image, sources_used, default_cat = prepare_prompt_content(send_articles, existing_synthesized)
    latest_timestamp = max([int(a.get("published_at", a.get("fetched_at", time.time()))) for a in articles])

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": "Kizárólag érvényes JSON objektumot adj vissza!"},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        parsed_article = json.loads(response.choices[0].message.content)

        if parsed_article.get("skip") is True:
            return None, ("nochange" if is_update else "rejected")

        used_indices = parsed_article.get("used_sources_indices", [])
        filtered_sources = [sources_used[i - 1] for i in used_indices if 0 < i <= len(sources_used)] if used_indices else sources_used

        if is_update:
            # A régi források maradnak, az újonnan felhasználtak hozzájönnek.
            known = {s.get("link") for s in existing_synthesized.get("sources", [])}
            filtered_sources = existing_synthesized.get("sources", []) + [s for s in filtered_sources if s.get("link") not in known]
        elif len(filtered_sources) < 2:
            return None, "rejected"

        ai_category = parsed_article.get("category", default_cat)
        if ai_category not in ALLOWED_CATEGORIES:
            ai_category = default_cat

        title_hu = fix_hungarian_names(parsed_article.get("title_hu", ""))
        lead_hu = fix_hungarian_names(parsed_article.get("lead_hu", ""))
        content_hu = fix_hungarian_names(parsed_article.get("content_hu", ""))

        raw_tags = parsed_article.get("tags", [])
        clean_tags = [slugify(t) for t in raw_tags if slugify(t)]
        if not clean_tags:
            clean_tags = [slugify(ai_category)]

        synthesized_entry = {
            "group_id": g_id,
            "tags": clean_tags,
            "fingerprint": group_fingerprint,
            # A csoport összes cikke az összefoglalás pillanatában: ehhez képest számoljuk az új forrásokat.
            "synth_links": group_links(articles),
            "category": ai_category,
            "image": (existing_synthesized or {}).get("image") or cover_image,
            "is_synthesized": True,
            "rejected": False,
            "sources_count": len(filtered_sources),
            "sources": filtered_sources,
            "published_at": latest_timestamp,
            "title_hu": title_hu,
            "lead_hu": lead_hu,
            "content_hu": content_hu
        }
        return synthesized_entry, "ok"

    except Exception as e:
        print(f"⚠️ Hiba a(z) {g_id} feldolgozásakor: {e}")
        return None, "error"

# ==============================================================================
# 3. FŐ FOLYAMAT
# ==============================================================================
def run_synthesis_direct():
    print("==================================================================")
    print("🚀 MAGYAR HÍR SZINTETIZÁLÓ FOLYAMAT INDÍTÁSA")
    print("==================================================================")

    if not os.path.exists(MEMORY_FILE):
        print(f"⚠️ A memóriafájl ({MEMORY_FILE}) nem található! Leállás.")
        return

    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        memory = json.load(f)

    existing_articles = load_existing_synthesized_articles()

    grouped_data = {}
    for item in memory:
        g_id = item.get("group_id")
        if g_id:
            grouped_data.setdefault(g_id, []).append(item)

    multi_groups = []
    single_results = []
    baseline_links = {}
    rejected = load_json(REJECTED_FILE, {})
    
    CURRENT_TIME = int(time.time())
    AI_PROCESS_CUTOFF = CURRENT_TIME - (12 * 3600)
    RETENTION_CUTOFF = CURRENT_TIME - (24 * 3600)

    for g_id, articles in grouped_data.items():
        latest_timestamp = max([int(a.get("published_at", a.get("fetched_at", 0))) for a in articles])

        if latest_timestamp < RETENTION_CUTOFF:
            continue

        unique_sources = set(art.get("source") for art in articles if art.get("source"))
        if len(unique_sources) < 2:
            art = max(articles, key=lambda a: int(a.get("published_at", a.get("fetched_at", 0))))
            summ = fix_hungarian_names(art.get("summary", "") or "")
            lead = (summ[:200] + "…") if len(summ) > 200 else summ
            title = fix_hungarian_names(art.get("title", ""))
            
            # A scraper már besorolta a cikket (forrás + cím alapján).
            cat = art.get("category", "Általános")

            single_results.append({
                "group_id": g_id,
                "tags": [slugify(cat)],
                "category": cat,
                "image": art.get("image"),
                "is_synthesized": False,
                "sources_count": 1,
                "sources": [{"source": art.get("source", ""), "title": art.get("title", ""), "link": art.get("link", "")}],
                "published_at": latest_timestamp,
                "title_hu": title, 
                "lead_hu": lead, 
                "content_hu": summ
            })
            continue

        current_fingerprint = calculate_fingerprint(articles)
        existing_synth = existing_articles.get(g_id)

        if existing_synth and existing_synth.get("is_synthesized"):
            known = set(existing_synth.get("synth_links") or [])
            if not known:
                # Régebbi AI-cikk: a mostani állapot lesz a kiindulópont, újraírás nélkül.
                baseline_links[g_id] = group_links(articles)
                continue
            new_articles = [a for a in articles if a.get("link") not in known]
            # Egy-egy új forrást a scraper már hozzáad a forráslistához; újraírás csak érdemi bővülésnél.
            if len(new_articles) < MIN_NEW_SOURCES_FOR_UPDATE:
                continue
            send_articles = pick_articles(new_articles)
        else:
            if rejected.get(g_id) == current_fingerprint:
                continue
            send_articles = pick_articles(articles)

        if latest_timestamp >= AI_PROCESS_CUTOFF:
            multi_groups.append((g_id, articles, send_articles, existing_synth, current_fingerprint))

    synthesized_results = []
    if multi_groups:
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [
                (g_id, articles, fingerprint, executor.submit(process_group_direct, g_id, articles, send, existing, fingerprint))
                for g_id, articles, send, existing, fingerprint in multi_groups
            ]
            for g_id, articles, fingerprint, future in futures:
                entry, status = future.result()
                if status == "ok":
                    synthesized_results.append(entry)
                elif status == "rejected":
                    rejected[g_id] = fingerprint
                elif status == "nochange":
                    baseline_links[g_id] = group_links(articles)
        print(f"🤖 AI-hívások: {len(multi_groups)} (frissítés csak {MIN_NEW_SOURCES_FOR_UPDATE}+ új forrásnál)")

    all_final_results = {}
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                for item in json.load(f):
                    if "group_id" in item:
                        all_final_results[item["group_id"]] = item
        except Exception as e:
            print(f"⚠️ Nem sikerült beolvasni a korábbi {OUTPUT_FILE} fájlt: {e}")

    for item in single_results:
        all_final_results[item["group_id"]] = item
    for item in synthesized_results:
        all_final_results[item["group_id"]] = item
    for g_id, links in baseline_links.items():
        if g_id in all_final_results:
            all_final_results[g_id]["synth_links"] = links

    # Elutasított csoportok: csak a még élő csoportokat tartjuk meg.
    with open(REJECTED_FILE, "w", encoding="utf-8") as f:
        json.dump({g: fp for g, fp in rejected.items() if g in grouped_data}, f, ensure_ascii=False)

    fresh_items = [
        item for item in all_final_results.values() 
        if item.get("published_at", 0) >= RETENTION_CUTOFF and not item.get("rejected")
    ]

    # Toplista újraszámolása, hogy az új AI-cikkek azonnal bekerüljenek
    # (korábban a következő scraper-futásig rangsor nélkül maradtak).
    final_sorted_list = apply_ranking(fresh_items)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_sorted_list, f, ensure_ascii=False, indent=2)

    # Tartós archívum: a 24 órás ablakból kieső cikkek oldalai is elérhetők maradnak.
    try:
        archived = archive_items(final_sorted_list)
        print(f"🗄️ Archívum frissítve: {archived} cikk változott.")
    except Exception as e:
        print(f"⚠️ Archiválási hiba (a news.json ettől még elkészült): {e}")

    print("\n==================================================================")
    print(f"🎉 FOLYAMAT SIKERESEN BEFEJEZŐDÖTT! Mentve: {len(final_sorted_list)} friss cikk.")
    print("==================================================================")

if __name__ == "__main__":
    run_synthesis_direct()
