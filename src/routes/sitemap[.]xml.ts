import { createFileRoute } from "@tanstack/react-router";
import { news, normalizeNewsList } from "@/lib/news";
import { newsSlug } from "@/lib/news-slug";
import { HU_ORIGIN } from "@/lib/domains";

const STATIC_PAGES = ["/", "/osszes", "/friss", "/tamogatas", "/visszajelzes", "/forrasok", "/rolunk"];

const esc = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

function urlEntry(loc: string, lastmod?: string | null) {
  return `  <url>\n    <loc>${esc(loc)}</loc>${lastmod ? `\n    <lastmod>${lastmod}</lastmod>` : ""}\n  </url>`;
}

const day = (ts: number | null | undefined) =>
  ts && Number.isFinite(ts) ? new Date(ts * 1000).toISOString().slice(0, 10) : null;

export const Route = createFileRoute("/sitemap.xml")({
  server: {
    handlers: {
      GET: async () => {
        const origin = HU_ORIGIN;
        const entries: string[] = STATIC_PAGES.map((p) => urlEntry(origin + p));
        const seen = new Set<string>();
        const add = (groupId: string, slug: string, ts: number | null | undefined) => {
          if (!slug || seen.has(groupId)) return;
          seen.add(groupId);
          entries.push(urlEntry(`${origin}/hir/${encodeURIComponent(slug)}`, day(ts)));
        };

        // Csak az AI-összesített cikkeknek van tartós saját oldala; az egyforrású
        // hírek a forrásra mutatnak, és 24 óra után eltűnnek.
        const { fetchRepoNewsText } = await import("@/lib/news-source.server");
        const { getArchiveIndex } = await import("@/lib/news-archive.server");
        const liveText = await fetchRepoNewsText().catch(() => null);
        let current = news;
        if (liveText) {
          try {
            current = normalizeNewsList(JSON.parse(liveText));
          } catch {
            // marad a beépített lista
          }
        }
        for (const item of current) if (item.is_synthesized) add(item.group_id, newsSlug(item), item.published_at);

        const index = await getArchiveIndex().catch(() => null);
        if (index) {
          const archived = Object.entries(index.items).sort((a, b) => (b[1].t ?? 0) - (a[1].t ?? 0));
          for (const [groupId, meta] of archived.slice(0, 45000)) add(groupId, meta.s, meta.t);
        }

        const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${entries.join("\n")}\n</urlset>`;
        return new Response(xml, {
          headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600" },
        });
      },
    },
  },
});
