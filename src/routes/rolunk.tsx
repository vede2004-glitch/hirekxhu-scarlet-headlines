import { createFileRoute } from "@tanstack/react-router";
import { Clock, Scale, Zap } from "lucide-react";
import { PageShell, glass, meta } from "@/components/PageShell";

export const Route = createFileRoute("/rolunk")({
  head: () => meta("Rólunk – HIREKX.hu", "A HIREKX.hu küldetése: gyors, semleges, 0-24 automatizált magyar hírgyűjtő portál."),
  component: About,
});

function About() {
  const vals = [[Zap, "Gyors", "A hírek perceken belül megjelennek."], [Scale, "Semleges", "Több forrás, kiegyensúlyozott összefoglaló."], [Clock, "0-24", "Automatizált rendszer, amely sosem alszik."]];
  return (
    <PageShell eyebrow="Rólunk" title="Minden magyar hír, egy helyen" intro="Küldetésünk egy gyors, semleges, 0-24 órában automatizált magyar hírgyűjtő portál.">
      <div className="grid gap-5 md:grid-cols-3">
        {vals.map(([I, t, d]) => { const Icon = I as typeof Zap; return (
          <div key={t as string} className={glass}><Icon className="size-6 text-primary" /><h2 className="mt-4 font-display text-xl font-bold">{t as string}</h2><p className="mt-2 text-sm text-muted-foreground">{d as string}</p></div>
        ); })}
      </div>
    </PageShell>
  );
}
