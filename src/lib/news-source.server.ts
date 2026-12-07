// Friss adatfájlok letöltése a projekt saját GitHub-tárhelyéről, hogy a
// [skip ci]-vel kommitolt hírek és archívumok újraépítés nélkül is megjelenjenek.
// Elsőként a raw.githubusercontent.com-ot használjuk: a Cloudflare közös
// IP-címeiről az api.github.com kulcs nélkül gyorsan korlátozást (403) ad.
const REPO = "vede2004-glitch/hirekxhu-scarlet-headlines";
const BRANCH = "main";
const NEWS_PATH = "src/data/news.json";

const cache = new Map<string, { at: number; text: string }>();
const MAX_CACHE_ENTRIES = 200;

async function tryFetch(url: string, headers: Record<string, string>, expectStart: string): Promise<string | null> {
  try {
    const res = await fetch(url, { headers, cache: "no-store" } as RequestInit);
    if (!res.ok) {
      if (res.status !== 404) console.error(`Repófájl letöltése sikertelen [${res.status}] ${url}`);
      return null;
    }
    const text = await res.text();
    return text.trim().startsWith(expectStart) ? text : null;
  } catch (e) {
    console.error(e);
    return null;
  }
}

/**
 * Egy JSON-fájl szövege a repóból, memóriában gyorsítótárazva `ttlMs` ideig.
 * Hiba esetén a legutóbbi ismert tartalmat adja vissza (ha van).
 */
export async function fetchRepoText(path: string, ttlMs: number, expectStart: "[" | "{"): Promise<string | null> {
  const hit = cache.get(path);
  if (hit && Date.now() - hit.at < ttlMs) return hit.text;
  const token = process.env["GITHUB_TOKEN"];
  const base: Record<string, string> = { "User-Agent": "hirekx-news" };
  if (token) base["Authorization"] = `Bearer ${token}`;
  const t = Date.now();
  const text =
    (await tryFetch(`https://raw.githubusercontent.com/${REPO}/${BRANCH}/${path}?t=${t}`, base, expectStart)) ??
    (await tryFetch(`https://api.github.com/repos/${REPO}/contents/${path}?t=${t}`, {
      ...base,
      Accept: "application/vnd.github.raw+json",
    }, expectStart));
  if (!text) return hit?.text ?? null;
  if (cache.size >= MAX_CACHE_ENTRIES) cache.delete(cache.keys().next().value as string);
  cache.set(path, { at: Date.now(), text });
  return text;
}

export function fetchRepoNewsText(): Promise<string | null> {
  return fetchRepoText(NEWS_PATH, 60 * 1000, "[");
}
