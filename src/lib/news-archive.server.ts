// Tartós cikkarchívum (archivalas.py → archive/). Futásidőben, a repóból
// töltjük be, így nem növeli a szervercsomagot, és újraépítés nélkül frissül.
import { fetchRepoText } from "@/lib/news-source.server";

export type ArchiveIndex = {
  // h: cím, c: kategória, g: címkék, n: források száma (a régebbi bejegyzésekből hiányozhatnak)
  items: Record<string, { d: string; s: string; t: number; h?: string; c?: string; g?: string[]; n?: number }>;
  slugs: Record<string, string>;
};

const INDEX_TTL_MS = 5 * 60 * 1000;
const TODAY_TTL_MS = 5 * 60 * 1000;
const PAST_DAY_TTL_MS = 6 * 60 * 60 * 1000;
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

export async function getArchiveIndex(): Promise<ArchiveIndex | null> {
  const text = await fetchRepoText("archive/index.json", INDEX_TTL_MS, "{");
  if (!text) return null;
  try {
    const parsed = JSON.parse(text) as Partial<ArchiveIndex>;
    return { items: parsed.items ?? {}, slugs: parsed.slugs ?? {} };
  } catch {
    return null;
  }
}

/** Archivált cikk nyers (news.json-szerkezetű) adata group_id vagy bármely korábbi slug alapján. */
export async function findArchivedRaw(id: string): Promise<Record<string, unknown> | null> {
  const index = await getArchiveIndex();
  if (!index) return null;
  const groupId = index.items[id] ? id : index.slugs[id];
  const day = groupId ? index.items[groupId]?.d : undefined;
  if (!groupId || !day || !DAY_RE.test(day)) return null;

  const isToday = day === new Date().toISOString().slice(0, 10);
  const text = await fetchRepoText(`archive/${day}.json`, isToday ? TODAY_TTL_MS : PAST_DAY_TTL_MS, "[");
  if (!text) return null;
  try {
    const list = JSON.parse(text) as Array<Record<string, unknown>>;
    return list.find((a) => a && a["group_id"] === groupId) ?? null;
  } catch {
    return null;
  }
}

// shortcut: az Összes hír oldal az utolsó 30 nap archívumát kapja meg egyben (kb. 250 KB);
// ha az archívum nagyon megnő, a keresést szerveroldalra kell tenni.
const LIST_DAYS = 30;

/** Archivált cikkek news.json-szerkezetben: címkére szűrve az összes, különben az utolsó 30 nap. */
export async function listArchivedRaw(tag: string): Promise<Record<string, unknown>[]> {
  const index = await getArchiveIndex();
  if (!index) return [];
  const since = Date.now() / 1000 - LIST_DAYS * 24 * 60 * 60;
  return Object.entries(index.items)
    .filter(([, m]) => m.h && (tag ? m.g?.includes(tag) : m.t >= since))
    .map(([group_id, m]) => ({
      group_id, title_hu: m.h, category: m.c, tags: m.g, published_at: m.t,
      is_synthesized: true, image: null, sources: [], sources_count: m.n,
    }));
}
