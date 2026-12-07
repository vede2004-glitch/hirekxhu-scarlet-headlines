import { describe, expect, test, vi } from "vitest";

const now = Math.floor(Date.now() / 1000);
vi.mock("@/lib/news-source.server", () => ({
  fetchRepoText: async () => JSON.stringify({
    items: {
      friss: { d: "2026-12-07", s: "friss", t: now - 3600, h: "Friss meccs", c: "Sport", g: ["foci"], n: 3 },
      regi: { d: "2026-01-01", s: "regi", t: now - 90 * 86400, h: "Régi meccs", c: "Sport", g: ["foci"], n: 2 },
      cim_nelkul: { d: "2026-12-07", s: "x", t: now },
    },
    slugs: {},
  }),
}));

import { listArchivedRaw } from "./news-archive.server";

describe("archivált cikkek listája", () => {
  test("címke nélkül csak az utolsó 30 nap, cím nélküli bejegyzés nélkül", async () => {
    expect((await listArchivedRaw("")).map((r) => r["group_id"])).toEqual(["friss"]);
  });
  test("címkére szűrve a régebbi cikkek is megjelennek", async () => {
    expect((await listArchivedRaw("foci")).map((r) => r["group_id"]).sort()).toEqual(["friss", "regi"]);
  });
});
