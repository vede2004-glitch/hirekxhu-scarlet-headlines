import { createFileRoute } from "@tanstack/react-router";
import { createOpenAI } from "@ai-sdk/openai";
import { streamText } from "ai";
import { z } from "zod";
import { ensureHistory, getNews, tr } from "@/lib/news";

// ---------------------------------------------------------------------------
// Gemini AI Konfiguráció (Gemini 3.1 Flash Lite)
// ---------------------------------------------------------------------------
const DEFAULT_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai";
const DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite";

// A végpontot jelenleg a frontend nem használja. Alapból kikapcsolva, hogy
// kívülről ne lehessen a Gemini-kulcsot használni; bekapcsolás: ASK_ENABLED=true.
const isEnabled = () => process.env["ASK_ENABLED"] === "true";

// Egyszerű, memóriában tartott sebességkorlát IP-címenként (példányonként érvényes,
// de a tömeges visszaélést így is megfogja).
const WINDOW_MS = 60 * 1000;
const MAX_PER_WINDOW = 8;
const MAX_PER_DAY = 60;
const hits = new Map<string, { minuteStart: number; minute: number; dayStart: number; day: number }>();

function rateLimited(ip: string): boolean {
  const now = Date.now();
  if (hits.size > 5000) hits.clear();
  const h = hits.get(ip) ?? { minuteStart: now, minute: 0, dayStart: now, day: 0 };
  if (now - h.minuteStart > WINDOW_MS) { h.minuteStart = now; h.minute = 0; }
  if (now - h.dayStart > 24 * 60 * 60 * 1000) { h.dayStart = now; h.day = 0; }
  h.minute += 1;
  h.day += 1;
  hits.set(ip, h);
  return h.minute > MAX_PER_WINDOW || h.day > MAX_PER_DAY;
}

const Body = z.object({
  id: z.string().min(1).max(200),
  question: z.string().trim().min(1).max(500),
  history: z.array(z.object({ q: z.string().max(500), a: z.string().max(4000) })).max(10).default([]),
  lang: z.enum(["hu", "ro"]).default("hu"),
});

export const Route = createFileRoute("/api/ask")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        if (!isEnabled()) return new Response("Nem található.", { status: 404 });
        const ip = request.headers.get("cf-connecting-ip") ?? request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "ismeretlen";
        if (rateLimited(ip)) {
          return new Response("Túl sok kérdés rövid idő alatt, kérlek, próbáld újra később.", { status: 429, headers: { "retry-after": "60" } });
        }
        try {
          const parsed = Body.safeParse(await request.json().catch(() => null));
          if (!parsed.success) return new Response("Érvénytelen kérés.", { status: 400 });

          const { id, question, history, lang } = parsed.data;
          let item = getNews(id);
          if (!item) {
            await ensureHistory();
            item = getNews(id);
          }
          if (!item) return new Response(lang === "ro" ? "Articolul nu a fost găsit." : "A cikk nem található.", { status: 404 });

          const article = tr(item, lang);

          // Változók beolvasása (a Vercel felülírja, ha meg van adva)
          const apiKey = process.env["AI_GATEWAY_API_KEY"] || process.env["GEMINI_API_KEY"];
          const rawUrl = (process.env["AI_GATEWAY_URL"] || DEFAULT_GEMINI_URL).trim().replace(/\/+$/, "");
          const modelName = process.env["AI_GATEWAY_MODEL"] || DEFAULT_GEMINI_MODEL;

          if (!apiKey) {
            return new Response(
              lang === "ro" ? "Serviciul AI nu este configurat." : "Az AI szolgáltatás nincs beállítva.",
              { status: 500 }
            );
          }

          const provider = createOpenAI({
            baseURL: rawUrl,
            apiKey: apiKey,
          });

          const sources = item.sources.map((s) => `- ${s.source}: ${s.title} (${s.link})`).join("\n");
          const system = lang === "ro"
            ? `Ești asistentul portalului de știri HIREKX.hu. Răspunde în limba română pe baza articolului:\n\nTITLU: ${article.title}\nTEXT:\n${article.content}\nSURSE:\n${sources}`
            : `Te a HIREKX.hu hírportál segítője vagy. Kizárólag az alábbi cikk és források alapján válaszolj, mindig magyarul, tömören:\n\nCIKK CÍME: ${article.title}\nSZÖVEG:\n${article.content}\nFORRÁSOK:\n${sources}`;

          const messages = [
            ...history.flatMap((h) => [
              { role: "user" as const, content: h.q },
              { role: "assistant" as const, content: h.a },
            ]),
            { role: "user" as const, content: question },
          ];

          const result = streamText({
            model: provider.chat(modelName),
            system,
            messages,
            abortSignal: request.signal,
            onError: ({ error }) => console.error("Gemini hiba:", error),
          });

          return result.toTextStreamResponse();
        } catch (err: unknown) {
          // A részletek csak a szervernaplóba kerülnek, a látogató nem látja őket.
          console.error("Szerver hiba:", err);
          return new Response("Szerver hiba, kérlek, próbáld újra később.", { status: 500 });
        }
      },
    },
  },
});
