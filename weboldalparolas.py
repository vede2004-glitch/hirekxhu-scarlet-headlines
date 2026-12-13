import json
import re
import os
import time
import calendar
import hashlib
import requests
import feedparser
import torch
import numpy as np
from datetime import datetime
from email.utils import parsedate_to_datetime
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
from sentence_transformers import SentenceTransformer
from rangsor import apply_ranking

# ==============================================================================
# 1. KONFIGURÁCIÓ (MAGYAR RSS HÍRFORRÁSOK)
# ==============================================================================
RSS_FEEDS = {
    # --- POLITIKA ÉS BELFÖLD ---
    "Index - Címlap": "https://index.hu/24ora/rss/",
    "Telex - Belföld": "https://telex.hu/rss",
    "24.hu - Belföld": "https://24.hu/belfold/feed/",
    "HVG - Itthon": "https://hvg.hu/rss/itthon",
    "444.hu": "https://444.hu/feed",
    "Híradó.hu (MTI)": "https://hirado.hu/feed/",
    "Magyar Nemzet": "https://magyarnemzet.hu/feed",
    "Mandiner": "https://mandiner.hu/rss",
    "ATV": "https://www.atv.hu/rss",
    "Magyar Narancs": "https://magyarnarancs.hu/rss",
    "Szeretlek Magyarország": "https://www.szeretlekmagyarorszag.hu/rss/",
    "Vadhajtások": "https://www.vadhajtasok.hu/feed",
    "Magyar Jelen": "https://magyarjelen.hu/feed",
    "Konfront": "https://konfront.hu/feed",
    "Hír TV": "https://hirtv.origo.hu/publicapi/hu/rss/hirtv/articles",
    "24.hu - Legfrissebb": "https://24.hu/feed/",
    "Infostart": "https://infostart.hu/rss",
    "RTL.hu": "https://rtl.hu/rss/belfold",
    "Ellenpólus": "https://ellenpolus.hu/feed/",

    # --- ORIGO ---
    "Origo - Címlap": "https://www.origo.hu/rss/origo.xml",
    "Origo - Itthon": "https://www.origo.hu/rss/itthon.xml",
    "Origo - Nagyvilág": "https://www.origo.hu/rss/nagyvilag.xml",
    "Origo - Gazdaság": "https://www.origo.hu/rss/gazdasag.xml",

    # --- KÜLFÖLD ---
    "24.hu - Külföld": "https://24.hu/kulfold/feed/",
    "HVG - Világ": "https://hvg.hu/rss/vilag",

    # --- GAZDASÁG ---
    "Portfolio - Gazdaság": "https://www.portfolio.hu/rss/gazdasag.xml",
    "Portfolio - Befektetés": "https://www.portfolio.hu/rss/befektetes.xml",
    "HVG - Gazdaság": "https://hvg.hu/rss/gazdasag",
    "Világgazdaság": "https://www.vg.hu/feed",

    # --- SPORT ---
    "Nemzeti Sport": "https://www.nemzetisport.hu/rss",
    "M4 Sport": "https://m4sport.hu/feed/",
    "24.hu - Sport": "https://24.hu/sport/feed/",

    # --- TECH & TUDOMÁNY ---
    "HWSW": "https://www.hwsw.hu/xml/latest_news_rss.xml",
    "Prohardver": "https://prohardver.hu/hir/rss.xml",
    "HVG - Tudomány & Tech": "https://hvg.hu/rss/tudomany",
    "24.hu - Tech": "https://24.hu/tech/feed/",
    "Rakéta.hu": "https://raketa.hu/feed",
    "PC World": "https://pcworld.hu/rss/rss.xml",

    # --- KULTÚRA ÉS BULVÁR ---
    "Blikk": "https://www.blikk.hu/static/rss_hirek.xml",
    "Bors": "https://borsonline.origo.hu/publicapi/hu/rss/bors/articles",
    "Femina": "https://femina.hu/24ora/rss/",
    "Velvet": "https://rssamplifier.com/velvet-hu",
    "Ripost": "https://ripost.hu/feed",
    "NLC (Nők Lapja Café)": "https://nlc.hu/feed/",
    "24.hu - Élet-Stílus": "https://24.hu/elet-stilus/feed/",

  # --- ÚJ: ORSZÁGOS ---
    "Magyar Hang": "https://hang.hu/rss/",

    # --- ÚJ: VIDÉK (megyei portálok) ---
    "ZAOL (Zala)": "https://www.zaol.hu/feed",
    "HAON (Hajdú-Bihar)": "https://www.haon.hu/feed",
    "Délmagyar (Csongrád)": "https://www.delmagyar.hu/feed",
    "BAMA (Baranya)": "https://www.bama.hu/feed",
    "Kisalföld (Győr)": "https://www.kisalfold.hu/feed",
    "BOON (Borsod)": "https://www.boon.hu/feed",
    "BAON (Bács-Kiskun)": "https://www.baon.hu/feed",
    "BEOL (Békés)": "https://www.beol.hu/feed",
    "FEOL (Fejér)": "https://www.feol.hu/feed",
    "HEOL (Heves)": "https://www.heol.hu/feed",
    "KEMMA (Komárom)": "https://www.kemma.hu/feed",
    "NOOL (Nógrád)": "https://www.nool.hu/feed",
    "SONLINE (Somogy)": "https://www.sonline.hu/feed",
    "SZOLJON (Szolnok)": "https://www.szoljon.hu/feed",
    "SZON (Szabolcs)": "https://www.szon.hu/feed",
    "TEOL (Tolna)": "https://www.teol.hu/feed",
    "VAOL (Vas)": "https://www.vaol.hu/feed",
    "VEOL (Veszprém)": "https://www.veol.hu/feed",
    "DUOL (Dunaújváros)": "https://www.duol.hu/feed",

    # --- ÚJ: ERDÉLY ---
    "Maszol": "https://maszol.ro/rss",
    "Maszol Gazdaság": "https://maszol.ro/gazdasag/rss",
    "Maszol Sport": "https://maszol.ro/sport/rss",
    "Transtelex": "https://transtelex.ro/rss",
    "Hargita Népe": "https://hargitanepe.ro/rss",
    "Manna": "https://manna.ro/feed/",
    "Kolozsvári Rádió": "https://www.kolozsvariradio.ro/feed/",
    "Marosvásárhelyi Rádió": "https://www.marosvasarhelyiradio.ro/feed/",
    "Vásárhely.ma": "https://www.vasarhely.ma/feed/",
}

MEMORY_FILE = "hirek_memoria.json"
# A 24 óránál régebbi nyers cikkek havi fájlokba kerülnek (hirek_archivum/ÉÉÉÉ-HH.json),
# így egy futás csak a kis aktuális havi fájlt írja újra, nem a teljes archívumot.
ARCHIVE_DIR = "hirek_archivum"
OUTPUT_FILE = "src/data/news.json"
# Az embeddingek nem kerülnek gitbe: a GitHub Actions cache őrzi őket a futások
# között. Ha a cache üres, a hiányzó embeddingek egyszerűen újraszámolódnak.
EMBEDDING_CACHE_FILE = ".cache/embeddings.json"

SIMILARITY_THRESHOLD_CROSS_SOURCE = 0.72
SIMILARITY_THRESHOLD_SAME_SOURCE = 0.80
# Egy csoport (egy hír) legfeljebb ennyi óráig fogad új cikket; utána az új fejlemény új hír lesz.
# E nélkül egy csoport napokig „vándorolhat” (pl. Bangó-interjú → bármilyen Magyar Péter-hír → sporthír).
CSOPORT_MAX_ORA = 24
# Az új cikknek a csoport egészéhez (tagjai átlagához) is hasonlítania kell, nem csak egyetlen taghoz.
CSOPORT_KOZEP_MIN = 0.62

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

CATEGORIES = {
    "Politika": [
        "kormány", "parlament", "választás", "párt", "politika", "miniszter", "miniszterelnök", 
        "törvény", "fidesz", "kdnp", "tisza párt", "momentum", "mi hazánk",
        "brüsszel", "orbán", "szijjártó", "magyar péter", "gyurcsány", "ellenzék", 
        "szavazás", "frakció", "országgyűlés", "polgármester", "főpolgármester", "képviselő",
        "parlamenti", "ügyészség", "ötpárti", "politikus", "kabinet", "államtitkár", "voks",
        "demokrata", "republikánus", "trump", "biden", "fehér ház", "kongresszus", "szankció",
        "hadsereg", "honvédség", "nato", "putin", "zelenszkij"
    ],
    "Gazdaság": ["pénz", "euró", "forint", "huf", "infláció", "befektetés", "gazdaság", "cégek", "üzlet", "piac", "drágulás", "árak", "bank", "fizetés", "bér", "kamat", "mnb", "tőzsde", "gázár", "benzin"],
    "Sport": ["foci", "labdarúgás", "mérkőzés", "bajnokság", "edző", "győzelem", "vereség", "liga", "kupa", "meccs", "gól", "kézilabda", "kosárlabda", "jégkorong", "hoki", "formai-1", "f1", "tenisz"],
    "Kultúra": ["színház", "múzeum", "koncert", "kiállítás", "könyv", "irodalom", "zene", "művészet", "fesztivál", "egyház", "film", "mozi", "színész", "tech", "ai", "apple", "google", "szoftver"],
    "Bulvár": ["sztár", "celeb", "szerelem", "szakítás", "házasság", "botrány", "showbiz", "horoszkóp", "tv2", "rtl", "duna tv"],
    "Általános": [
        "időjárás", "baleset", "katasztrófavédelem", "rendőrség", "máv", "közlekedés", 
        "iskola", "oktatás", "kórház", "egészségügy", "felújítás", "bírság", "tűzoltó"
    ]
}

_MODEL = None

def get_model():
    global _MODEL
    if _MODEL is None:
        print("🧠 SentenceTransformer AI modell betöltése...")
        _MODEL = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        _MODEL.to(torch.float32)
    return _MODEL

# ==============================================================================
# 2. SEGÉDFUNKCIÓK
# ==============================================================================
def slugify(text):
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
    return re.sub(r'[\s-]+', '-', text).strip('-')[:80]

def parse_published_time(entry) -> int:
    pub_parsed = entry.get('published_parsed') or entry.get('updated_parsed')
    if pub_parsed:
        try:
            return int(calendar.timegm(pub_parsed))
        except Exception:
            pass
    raw_date = entry.get('published') or entry.get('updated') or entry.get('pubDate')
    if raw_date:
        try:
            return int(parsedate_to_datetime(raw_date).timestamp())
        except Exception:
            pass
    return 0

def load_json_file(filename):
    if os.path.exists(filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_json_file(filename, data):
    tmp = f"{filename}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, filename)

def load_embedding_cache() -> dict:
    data = load_json_file(EMBEDDING_CACHE_FILE)
    return data if isinstance(data, dict) else {}

def save_embedding_cache(memory: list):
    os.makedirs(os.path.dirname(EMBEDDING_CACHE_FILE), exist_ok=True)
    cache = {m["link"]: m["embedding"] for m in memory if m.get("link") and m.get("embedding")}
    with open(EMBEDDING_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f)

def append_raw_archive(items: list):
    """24 óránál régebbi nyers cikkek mentése havi fájlokba (embedding nélkül)."""
    if not items:
        return
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    by_month = {}
    for it in items:
        month = datetime.utcfromtimestamp(int(it.get("fetched_at", 0) or 0)).strftime("%Y-%m")
        by_month.setdefault(month, []).append({k: v for k, v in it.items() if k != "embedding"})
    for month, new_items in by_month.items():
        path = os.path.join(ARCHIVE_DIR, f"{month}.json")
        existing = load_json_file(path)
        known = {a.get("link") for a in existing}
        added = [a for a in new_items if a.get("link") not in known]
        if added:
            save_json_file(path, existing + added)

def clean_text(text):
    if not text:
        return ""
    return re.sub(r'\s+', ' ', BeautifulSoup(text, 'html.parser').text).strip()

def is_political_text(text):
    text_lower = text.lower()
    return any(re.search(r'\b' + re.escape(kw) + r'\b', text_lower) for kw in CATEGORIES["Politika"])

def classify_article(title, summary, source_name):
    """Kategória egy cikkhez.

    1. A tematikus források (sport, gazdaság, bulvár, tech) rovata dönt – egy
       sportcikk akkor is Sport, ha szerepel benne a "kormány" szó.
    2. Ezután a politikai kulcsszavak a CÍMBEN (a lead gyakran említ politikát
       mellékesen, ezért az nem elég a Politika besoroláshoz).
    3. Végül a többi kategória kulcsszavai címben + leadben.
    Az általános hírforrások (Telex, 444, RTL…) már nem kerülnek automatikusan
    a Politika kategóriába.
    """
    if "Sport" in source_name or source_name in ["Nemzeti Sport", "M4 Sport"]:
        return "Sport"
    if "Gazdaság" in source_name or source_name in ["Portfolio - Befektetés", "Világgazdaság"]:
        return "Gazdaság"
    if source_name in ["Blikk", "Bors", "Femina", "Velvet", "Ripost", "NLC (Nők Lapja Café)"]:
        return "Bulvár"
    if "Tech" in source_name or source_name in ["HWSW", "Prohardver", "Rakéta.hu", "PC World"]:
        return "Kultúra"

    if is_political_text(title):
        return "Politika"

    text_lower = f"{title} {summary}".lower()
    for category, keywords in CATEGORIES.items():
        if category in ["Politika", "Általános"]:
            continue
        if any(re.search(r'\b' + re.escape(kw) + r'\b', text_lower) for kw in keywords):
            return category

    return "Általános"

def extract_cover_image(entry):
    if 'media_content' in entry and entry.media_content:
        for media in entry.media_content:
            if 'url' in media and media['url']:
                return media['url']
    if 'links' in entry:
        for link in entry.links:
            if link.get('type', '').startswith('image/') and 'href' in link:
                return link['href']
    raw_html = entry.get('summary', '') or entry.get('description', '')
    if raw_html:
        soup = BeautifulSoup(raw_html, 'html.parser')
        img = soup.find('img')
        if img and img.get('src'):
            return img['src']
    return ""

def get_embedding(title, summary):
    clean_title = clean_text(title)
    clean_sum = clean_text(summary)[:250]
    text_to_embed = f"{clean_title}. {clean_title}. {clean_sum}"
    if not text_to_embed.strip():
        return []
    embedding = get_model().encode(text_to_embed, convert_to_numpy=True)
    return np.round(embedding, 4).tolist()

def cosine_similarity(v1, v2):
    if not v1 or not v2:
        return 0.0
    a, b = np.array(v1), np.array(v2)
    norm_a, norm_b = np.linalg.norm(a), np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))

def extract_article_data(entry, source_name, cutoff_24h):
    title = clean_text(entry.get('title', ''))
    link = entry.get('link', '').strip()

    pub_timestamp = parse_published_time(entry)
    current_now = int(time.time())

    if pub_timestamp > current_now:
        pub_timestamp = current_now

    if pub_timestamp == 0 or pub_timestamp < cutoff_24h:
        return None

    clean_summary = clean_text(entry.get('summary', '') or entry.get('description', ''))
    image_url = extract_cover_image(entry)
    category = classify_article(title, clean_summary, source_name)

    return {
        "source": source_name,
        "title": title,
        "link": link,
        "summary": clean_summary,
        "image": image_url,
        "published_at": pub_timestamp,
        "category": category
    }

def fetch_single_feed(item_and_cutoff):
    (source_name, feed_url), cutoff_24h = item_and_cutoff
    extracted = []
    session = requests.Session()
    session.headers.update(HEADERS)
    
    try:
        response = session.get(feed_url, timeout=12, allow_redirects=True)
        # Nem 200-as válasznál kihagyjuk: a feedparser saját letöltésének nincs időkorlátja.
        if response.status_code != 200:
            print(f"⚠️ {source_name}: HTTP {response.status_code}, kihagyva")
            return extracted
        feed = feedparser.parse(response.content)
        for entry in feed.entries:
            art = extract_article_data(entry, source_name, cutoff_24h)
            if art and art["title"]:
                extracted.append(art)
    except Exception as e:
        print(f"⚠️ Hiba a(z) {source_name} feed beolvasásakor: {e}")
            
    return extracted

# ==============================================================================
# 3. FŐ FOLYAMAT
# ==============================================================================
def run_pipeline():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{now_str}] 🔄 Magyar hírcsatornák frissítése indult ({len(RSS_FEEDS)} forrás)...")

    cutoff_24h = int(time.time()) - (24 * 3600)
    memory = load_json_file(MEMORY_FILE)

    # Embeddingek visszatöltése a cache-ből (a régi, embeddinget tartalmazó memóriafájl is működik).
    emb_cache = load_embedding_cache()
    for m in memory:
        if not m.get("embedding") and m.get("link") in emb_cache:
            m["embedding"] = emb_cache[m["link"]]

    fetched_articles = []
    feed_items = [((src, url), cutoff_24h) for src, url in RSS_FEEDS.items()]

    with ThreadPoolExecutor(max_workers=min(len(RSS_FEEDS), 15)) as executor:
        results = executor.map(fetch_single_feed, feed_items)

    for article_list in results:
        fetched_articles.extend(article_list)

    by_link = {m["link"]: m for m in memory if m.get("link")}

    # Normalizált embedding-mátrix a gyors hasonlóságkereséshez (ugyanaz a koszinusz, mint eddig).
    for m in memory:
        if not m.get("embedding"):
            m["embedding"] = get_embedding(m["title"], m.get("summary", ""))
    vec_rows = [m for m in memory if m.get("embedding")]
    def _norm(v):
        a = np.asarray(v, dtype=np.float32)
        n = np.linalg.norm(a)
        return a / n if n else a
    matrix = np.vstack([_norm(m["embedding"]) for m in vec_rows]) if vec_rows else None
    # Csoportonként a kezdés ideje (régi, mező nélküli tagoknál a legrégebbi tag ideje).
    csoport_kezdet = {}
    for m in memory:
        k = m.get("csoport_kezdet") or m.get("fetched_at", 0)
        csoport_kezdet[m["group_id"]] = min(k, csoport_kezdet.get(m["group_id"], k))

    def csoport_fogad(gid, art_vec):
        """Fogadhat-e még új cikket a csoport: nem túl régi, és az új cikk a csoport egészéhez illik."""
        if time.time() - csoport_kezdet.get(gid, time.time()) > CSOPORT_MAX_ORA * 3600:
            return False
        tagok = [i for i, r in enumerate(vec_rows) if r["group_id"] == gid]
        return float(_norm(matrix[tagok].mean(axis=0)) @ art_vec) >= CSOPORT_KOZEP_MIN

    for art in fetched_articles:
        existing_item = by_link.get(art["link"])
        if existing_item:
            if art["published_at"] > existing_item.get("fetched_at", 0):
                existing_item["title"] = art["title"]
                existing_item["summary"] = art["summary"]
                existing_item["fetched_at"] = art["published_at"]
                if art["image"]:
                    existing_item["image"] = art["image"]
            continue

        art_embedding = get_embedding(art['title'], art['summary'])
        if not art_embedding:
            continue

        best_match_group_id = None
        highest_similarity = -1.0
        best_match_source = ""
        art_vec = _norm(art_embedding)

        if matrix is not None and len(vec_rows):
            sims = matrix @ art_vec
            best = int(np.argmax(sims))
            highest_similarity = float(sims[best])
            best_match_group_id = vec_rows[best]["group_id"]
            best_match_source = vec_rows[best]["source"]

        required_threshold = SIMILARITY_THRESHOLD_SAME_SOURCE if art["source"] == best_match_source else SIMILARITY_THRESHOLD_CROSS_SOURCE

        if highest_similarity >= required_threshold and best_match_group_id and csoport_fogad(best_match_group_id, art_vec):
            group_id = best_match_group_id
        else:
            link_hash = hashlib.md5(art["link"].encode("utf-8")).hexdigest()[:10]
            group_id = f"group_{link_hash}"

        csoport_kezdet.setdefault(group_id, int(time.time()))
        new_item = {
            "group_id": group_id,
            "csoport_kezdet": csoport_kezdet[group_id],
            "source": art["source"],
            "title": art["title"],
            "link": art["link"],
            "image": art["image"],
            "summary": art["summary"],
            "category": art["category"],
            "embedding": art_embedding,
            "fetched_at": art["published_at"]
        }
        memory.append(new_item)
        by_link[art["link"]] = new_item
        vec_rows.append(new_item)
        matrix = art_vec[None, :] if matrix is None else np.vstack([matrix, art_vec])

    # ARCHIVÁLÁS (havi fájlok) ÉS MEMÓRIA MENTÉSE (embedding nélkül)
    fresh_memory = [item for item in memory if item.get("fetched_at", 0) >= cutoff_24h]
    append_raw_archive([item for item in memory if item.get("fetched_at", 0) < cutoff_24h])

    save_embedding_cache(fresh_memory)
    save_json_file(MEMORY_FILE, [{k: v for k, v in m.items() if k != "embedding"} for m in fresh_memory])

    # NEWS.JSON FRISSÍTÉS
    os.makedirs("src/data", exist_ok=True)
    existing_news = load_json_file(OUTPUT_FILE)
    news_map = {item["group_id"]: item for item in existing_news if isinstance(item, dict) and "group_id" in item}

    for item in fresh_memory:
        g_id = item.get("group_id")
        pub_time = int(item.get("fetched_at", 0))

        if g_id in news_map:
            existing_sources = {s.get("link") for s in news_map[g_id].get("sources", [])}
            new_source_link = item.get("link")
            # Kész AI-cikk forrásai közé csak az AI vesz fel újat (a frissítéskor kiszűri a nem odaillőt).
            if new_source_link and new_source_link not in existing_sources and not news_map[g_id].get("is_synthesized"):
                news_map[g_id].setdefault("sources", []).append({
                    "source": item.get("source"),
                    "title": item.get("title"),
                    "link": item.get("link")
                })
            news_map[g_id]["sources_count"] = len(news_map[g_id]["sources"])

            if "tags" not in news_map[g_id] or not news_map[g_id]["tags"]:
                cat_tag = slugify(item.get("category", "Általános"))
                news_map[g_id]["tags"] = [cat_tag] if cat_tag else ["hirek"]
        else:
            sources_list = [{"source": item.get("source"), "title": item.get("title"), "link": item.get("link")}]
            cat_tag = slugify(item.get("category", "Általános"))

            news_map[g_id] = {
                "group_id": g_id,
                "tags": [cat_tag] if cat_tag else ["hirek"],
                "category": item.get("category", "Általános"),
                "image": item.get("image", ""),
                "is_synthesized": False,
                "sources_count": 1,
                "sources": sources_list,
                "published_at": pub_time,
                "title_hu": item.get("title", ""),
                "lead_hu": item.get("summary", "")[:200] + "..." if item.get("summary") else "",
                "content_hu": item.get("summary", "")
            }

    valid_news_list = [item for item in news_map.values() if item.get("published_at", 0) >= cutoff_24h]

    # A kategóriát már a besorolás (egyforrású hír) vagy az AI (összesített hír)
    # adta meg – itt nem írjuk felül kulcsszavak alapján.
    final_list = apply_ranking(valid_news_list)
    save_json_file(OUTPUT_FILE, final_list)
    print(f"⚡ Magyar hírfrissítés kész! Megőrizve {len(final_list)} cikk a {OUTPUT_FILE}-ban.")

if __name__ == "__main__":
    run_pipeline()
