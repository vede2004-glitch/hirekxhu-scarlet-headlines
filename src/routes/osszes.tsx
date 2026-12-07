import { createFileRoute, Link } from "@tanstack/react-router";
import { RichText } from "@/components/RichText";
import { useMemo, useState } from "react";
import { PageShell } from "@/components/PageShell";
import { Button } from "@/components/ui/button";
import { ALL, CATEGORIES, byRelevance, ensureHistory, formatDate } from "@/lib/news";
import { useNewsVersion } from "@/lib/news-live";
import { newsSlug } from "@/lib/news-slug";

export const Route = createFileRoute("/osszes")({
  loader: async () => {
    // Szerveren megvárjuk (teljes lista az első betöltéskor), böngészőben háttérben frissül.
    if (typeof window === "undefined") await ensureHistory();
    else void ensureHistory();
    return null;
  },
  head: () => ({
    meta: [
      { title: "Minden hír relevancia szerint – HIREKX.hu" },
      { name: "description", content: "A HIREKX.hu összes híre egy helyen, a legtöbb forrásból összefűzött hírekkel elöl." },
      { property: "og:title", content: "Minden hír relevancia szerint – HIREKX.hu" },
      { property: "og:description", content: "A HIREKX.hu összes híre egy helyen, relevancia szerint rendezve." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: AllNews,
});

function AllNews() {
  const [category, setCategory] = useState<string>(ALL);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<"all" | "ai" | "single">("all");
  const newsVersion = useNewsVersion();
  const list = useMemo(
    () => byRelevance.filter((n) => (kind === "all" || (kind === "ai") === n.is_synthesized) && (category === ALL || n.category === category) && `${n.title} ${n.lead}`.toLocaleLowerCase("hu").includes(query.toLocaleLowerCase("hu"))),
    [category, query, kind, newsVersion],
  );

  return (
    <PageShell
      eyebrow="Archívum"
      title="Minden hír relevancia szerint"
      intro="Elöl a több forrásból összefűzött hírek, utánuk a legfrissebbek."
    >
      <div className="mb-6 flex flex-col gap-3">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Keresés hírekre..." className="h-10 rounded-md border border-border bg-secondary px-3 text-sm outline-none focus:border-primary/50" />
        <div className="flex gap-2 overflow-x-auto">
          {([
            ["all", "Minden hír"],
            ["ai", "✨ AI összesített hírek"],
            ["single", "Egyforrású hírek"],
          ] as const).map(([k, label]) => <Button key={k} size="sm" variant={kind === k ? "default" : "outline"} onClick={() => setKind(k)} className="whitespace-nowrap">{label}</Button>)}
        </div>
        <div className="flex gap-2 overflow-x-auto">
          {[ALL, ...CATEGORIES].map((c) => <Button key={c} size="sm" variant={category === c ? "default" : "ghost"} onClick={() => setCategory(c)} className="whitespace-nowrap">{c}</Button>)}
        </div>
      </div>
      <p className="mb-4 text-xs font-bold uppercase text-muted-foreground">{list.length} {"hír"}</p>
      <ol className="divide-y divide-border rounded-lg border border-border bg-card">
        {list.map((n) => (
          <li key={n.group_id}>
            <Link to="/hir/$id" params={{ id: newsSlug(n) }} className="group flex gap-4 p-4">
              <span className="hidden w-1 shrink-0 rounded-full bg-primary/30 transition-colors group-hover:bg-primary sm:block" />
              <div className="min-w-0">
                <p className="text-[10px] font-bold uppercase text-muted-foreground">
                  {n.is_synthesized && <span className="text-primary">✨ AI · </span>}
                  {n.category} · {formatDate(n.published_at)} · {n.sources.length > 1 ? (`${n.sources.length} forrás`) : n.sources[0]?.source}
                </p>
                <h2 className="mt-1 font-display text-base font-bold leading-snug transition-colors group-hover:text-primary"><RichText text={n.title} /></h2>
                <p className="mt-1 line-clamp-2 text-sm text-muted-foreground"><RichText text={n.lead} /></p>
              </div>
            </Link>
          </li>
        ))}
        {!list.length && <li className="p-8 text-center text-sm text-muted-foreground">Nincs találat.</li>}
      </ol>
    </PageShell>
  );
}
