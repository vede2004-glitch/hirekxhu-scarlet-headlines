import { createServerFn } from "@tanstack/react-start";

// A 24 órás news.json-ból már kiesett cikkek a repó archive/ mappájából jönnek.
// JSON-szövegként adjuk vissza (mint a getLiveNews), a kliens normalizálja.
export const getArchivedNews = createServerFn({ method: "GET" })
  .inputValidator((id: string) => String(id).slice(0, 300))
  .handler(async ({ data }): Promise<string | null> => {
    const { findArchivedRaw } = await import("@/lib/news-archive.server");
    const raw = await findArchivedRaw(data);
    return raw ? JSON.stringify(raw) : null;
  });

// Az archivált cikkek listája az Összes hír és a címkeoldalakhoz ("" = utolsó 30 nap).
export const getArchivedList = createServerFn({ method: "GET" })
  .inputValidator((tag: string) => String(tag).slice(0, 200))
  .handler(async ({ data }): Promise<string> => {
    const { listArchivedRaw } = await import("@/lib/news-archive.server");
    return JSON.stringify(await listArchivedRaw(data));
  });
