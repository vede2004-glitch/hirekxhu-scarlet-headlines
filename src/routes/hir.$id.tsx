import { BrandLogo } from "@/components/BrandLogo";
import { createFileRoute, Link, notFound, useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";
import { newsSlug } from "@/lib/news-slug";
import { ArrowLeft, ExternalLink, Sparkles } from "lucide-react";
import { SiteMenu } from "@/components/SiteMenu";
import { ensureHistory, getNews, normalizeNewsList, tagLabel, timeAgo, tr } from "@/lib/news";
import { getArchivedNews } from "@/lib/news-archive.functions";
import { heroPhoto } from "@/lib/news-covers";
import { getLiveNews } from "@/lib/news-live.functions";
import { RichText, plainBold } from "@/components/RichText";
import { useLang, setLang, LANGS } from "@/lib/lang";
import { articleSchema, breadcrumbSchema, serializeArticleSchema, SITE_URL } from "@/lib/article-schema";

export const Route = createFileRoute("/hir/$id")({
  loader: async ({ params }) => {
    let item = getNews(params.id);
    // Friss, még be nem égetett cikk: a szerver előbb átveszi a repó adatait.
    if (!item && typeof window === "undefined") {
      await getLiveNews().catch(() => null);
      item = getNews(params.id);
    }
    // Régebbi cikk: az archívum futásidőben töltődik be.
    if (!item) {
      await ensureHistory();
      item = getNews(params.id);
    }
    // 24 óránál régebbi AI-összesített cikk: a tartós archívumból (archive/).
    if (!item) {
      const json = await getArchivedNews({ data: params.id }).catch(() => null);
      if (json) {
        try {
          item = normalizeNewsList([JSON.parse(json)])[0];
        } catch {
          // hibás archív bejegyzés → 404
        }
      }
    }
    if (!item) throw notFound();
    return item;
  },
  head: ({ loaderData }) => {
    const title = loaderData?.title || "Hír – HIREKX.hu";
    const desc = plainBold(loaderData?.lead ?? "").slice(0, 160) ?? "HIREKX.hu hír";
    const meta = [
      { title },
      { name: "description", content: desc },
      { property: "og:title", content: title },
      { property: "og:description", content: desc },
      { property: "og:type", content: "article" },
      { name: "twitter:card", content: "summary_large_image" },
    ];
    const url = loaderData ? `${SITE_URL}/hir/${newsSlug(loaderData)}` : undefined;
    return {
      meta: [...meta, ...(url ? [{ property: "og:url", content: url }] : [])],
      links: url ? [{ rel: "canonical", href: url }] : [],
      scripts: loaderData
        ? [
            { type: "application/ld+json", children: serializeArticleSchema(articleSchema(loaderData, `${SITE_URL}${heroPhoto(loaderData.category, `${loaderData.title} ${loaderData.lead}`, loaderData.group_id)}`)) },
            { type: "application/ld+json", children: serializeArticleSchema(breadcrumbSchema(loaderData)) },
          ]
        : [],
    };
  },
  component: Article,
});

function Article() {
  const item = Route.useLoaderData();
  const { id } = Route.useParams();
  const navigate = useNavigate();
  const slug = newsSlug(item);
  useEffect(() => {
    if (id !== slug) void navigate({ to: "/hir/$id", params: { id: slug }, replace: true });
  }, [id, slug, navigate]);
  const lang = useLang();
  const t = tr(item, lang);
  const ro = lang === "ro";
  return (
    <div className="min-h-screen bg-background font-sans text-foreground antialiased">
      <header className="sticky top-0 z-50 border-b border-border bg-background/90 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-4">
          <Link to="/" className="inline-flex items-center gap-2 text-xs font-bold uppercase text-muted-foreground hover:text-primary"><ArrowLeft className="size-4" />{ro ? "Înapoi" : "Vissza"}</Link>
          
          <Link to="/" aria-label="HIREKX.hu"><BrandLogo className="h-9 w-28 origin-left object-contain sm:w-36" /></Link>
          <SiteMenu />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-8">
        <div className="mb-4 flex flex-wrap items-center gap-3 text-[10px] font-bold uppercase">
          {item.is_synthesized ? <span className="inline-flex items-center gap-1 rounded-sm border border-primary/20 bg-primary/10 px-2 py-1 text-primary"><Sparkles className="size-3" />{ro ? "Știre sintetizată cu AI" : "AI Összesített Hír"}</span> : <span className="rounded-sm border border-border px-2 py-1 text-muted-foreground">{ro ? "Sursă unică" : "Egyedi forrás"}</span>}
          <span className="text-muted-foreground">{ro ? ({ "Általános": "General", "Politika": "Politică", "Erdély": "Transilvania", "Kultúra": "Cultură", "Gazdaság": "Economie", "Bulvár": "Monden" }[item.category] ?? item.category) : item.category}</span>
          <span className="text-muted-foreground">{timeAgo(item.published_at, lang)}</span>
        </div>
        <h1 className="font-display text-3xl font-extrabold leading-tight sm:text-4xl"><RichText text={t.title} /></h1>
        {item.is_synthesized && !t.content.trim().startsWith(t.lead.replace(/…$/, "").trim().slice(0, 60)) && <p className="mt-4 text-lg font-medium leading-relaxed text-foreground/75"><RichText text={t.lead} /></p>}
        <div className="mt-6 h-px w-24 bg-primary" />
        <div className="mt-8 space-y-5 text-base leading-relaxed text-foreground/85">
          {t.content.split(/\n\n+/).map((p, i) => <p key={i}><RichText text={p} /></p>)}
        </div>
        {!!item.tags?.length && (
          <div className="mt-8 flex flex-wrap gap-2">
            {item.tags.map((tag) => <Link key={tag} to="/tag/$tagName" params={{ tagName: tag }} className="rounded-full border border-border bg-secondary px-3 py-1 text-xs font-semibold text-muted-foreground transition-colors hover:border-primary/50 hover:text-primary" title={tagLabel(tag)}>#{tag}</Link>)}
          </div>
        )}
        {item.is_synthesized && (
          <p className="mt-10 flex w-full items-start gap-3 rounded-lg border border-primary/25 bg-primary/10 px-4 py-3.5 text-[15px] leading-relaxed text-foreground/90">
            <Sparkles className="mt-1 size-4 shrink-0 text-primary" />
            <span className="text-balance">{ro ? "Acest rezumat a fost realizat de inteligența artificială. Încearcă să fie deșteaptă, dar și ea poate avea zile proaste." : "Ezt az összefoglalót mesterséges intelligencia készítette. Igyekszik okos lenni, de néha neki is lehet rossz napja."}</span>
          </p>
        )}
        <section className="mt-12 rounded-lg border border-border bg-card p-6">
          <h2 className="mb-4 font-display text-sm font-extrabold uppercase">{item.is_synthesized ? (ro ? `Surse utilizate (${item.sources.length})` : `Felhasznált források (${item.sources.length})`) : (ro ? "Sursă" : "Forrás")}</h2>
          <ul className="space-y-3">
            {item.sources.map((s) => <li key={s.link}><a href={s.link} target="_blank" rel="noopener noreferrer" className="group flex items-start justify-between gap-4 rounded-md border border-border p-3 transition-colors hover:border-primary/40"><div><p className="text-[10px] font-bold uppercase text-primary">{s.source}</p><p className="mt-1 text-sm font-semibold leading-snug group-hover:text-primary">{s.title}</p></div><ExternalLink className="mt-1 size-4 shrink-0 text-muted-foreground" /></a></li>)}
          </ul>
        </section>
      </main>
    </div>
  );
}
