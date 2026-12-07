import { Link } from "@tanstack/react-router";
import { HeartHandshake, Info, Library, Menu, MessageSquareWarning, Moon, Newspaper, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { setTheme, useTheme } from "@/lib/theme";

const items = [
  { to: "/", hu: "Friss hírek (főoldal)", icon: Newspaper },
  { to: "/friss", hu: "Top hírek", icon: Newspaper },
  { to: "/hirfolyam", hu: "Hírfolyam", icon: Newspaper },
  { to: "/osszes", hu: "Minden hír (archívum)", icon: Library },
  { to: "/tamogatas", hu: "Támogatás", icon: HeartHandshake },
  { to: "/visszajelzes", hu: "Visszajelzés & Hibabejelentés", icon: MessageSquareWarning },
  { to: "/forrasok", hu: "Forrásaink & Átláthatóság", icon: Library },
  { to: "/rolunk", hu: "Rólunk", icon: Info },
] as const;

export function SiteMenu() {
  const theme = useTheme();
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button variant="outline" size="icon" aria-label="Menü"><Menu className="size-4" /></Button>
      </SheetTrigger>
      <SheetContent side="right" className="w-80 border-border bg-background">
        <SheetHeader><SheetTitle className="font-display">Menü</SheetTitle></SheetHeader>
        <nav className="mt-6 flex flex-col gap-1">
          {items.map(({ to, hu, icon: Icon }) => (
            <Link key={to} to={to} activeOptions={{ exact: true }} activeProps={{ className: "bg-secondary text-primary" }} className="flex items-center gap-3 rounded-md px-3 py-3 text-sm font-semibold transition-colors hover:bg-secondary">
              <Icon className="size-4 text-primary" />{hu}
            </Link>
          ))}
        </nav>
        <div className="mt-8 border-t border-border pt-6">
          <p className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Beállítások</p>
          <div className="mt-4 flex items-center justify-between">
            <span className="text-sm">Téma</span>
            <div className="flex rounded-full border border-border p-1">
              <Button size="sm" variant={theme === "dark" ? "default" : "ghost"} className="h-8 rounded-full" onClick={() => setTheme("dark")}><Moon className="size-4" />Sötét</Button>
              <Button size="sm" variant={theme === "light" ? "default" : "ghost"} className="h-8 rounded-full" onClick={() => setTheme("light")}><Sun className="size-4" />Világos</Button>
            </div>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
