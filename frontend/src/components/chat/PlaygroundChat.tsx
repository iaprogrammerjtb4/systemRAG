"use client";

import { useMemo, useState } from "react";
import type { FormEvent } from "react";

import type { SourceCitation, ThoughtTrace } from "@/lib/types";

const backendUrl =
  process.env.NEXT_PUBLIC_BACKEND_URL?.replace(/\/+$/, "") ?? "http://localhost:8000";

type TokenEvent = { type: "token"; text: string };
type FinalEvent = { type: "final"; thoughtTraces: ThoughtTrace[]; sources: SourceCitation[] };
type DoneEvent = "[DONE]";

type SseEvent = TokenEvent | FinalEvent | DoneEvent;

function parseSseDataLine(line: string): string | null {
  // Ex: "data: { ... }"
  const trimmed = line.trim();
  if (!trimmed.startsWith("data:")) return null;
  return trimmed.slice("data:".length).trim();
}

export function PlaygroundChat() {
  const [query, setQuery] = useState<string>("");
  const [isStreaming, setIsStreaming] = useState<boolean>(false);

  const [answer, setAnswer] = useState<string>("");
  const [thoughtTraces, setThoughtTraces] = useState<ThoughtTrace[]>([]);
  const [sources, setSources] = useState<SourceCitation[]>([]);

  const [error, setError] = useState<string | null>(null);

  const model = useMemo(() => "gpt-4o", []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (isStreaming) return;
    if (!query.trim()) return;

    setIsStreaming(true);
    setError(null);
    setAnswer("");
    setThoughtTraces([]);
    setSources([]);

    const res = await fetch(`${backendUrl}/chat/completions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        model,
        temperature: 0.2,
        topP: 1.0,
        maxTokens: 800,
        query,
        provider: "google-drive",
        folderPrefixes: [],
        stream: true,
      }),
    });

    if (!res.ok || !res.body) {
      const text = await res.text().catch(() => "");
      setError(text || `Error HTTP: ${res.status}`);
      setIsStreaming(false);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");

    let buffer = "";

    const pushEvent = (raw: string) => {
      if (raw === "[DONE]") return { type: "[DONE]" as const };
      const parsed = JSON.parse(raw) as SseEvent;
      return parsed;
    };

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE chunks separated by blank line
        const parts = buffer.split("\n\n");
        buffer = parts.pop() ?? "";

        for (const part of parts) {
          const lines = part.split("\n");
          for (const line of lines) {
            const data = parseSseDataLine(line);
            if (!data) continue;

            const evt = pushEvent(data);
            if (typeof evt === "object" && "type" in evt && evt.type === "token") {
              setAnswer((prev) => prev + evt.text);
            } else if (typeof evt === "object" && "type" in evt && evt.type === "final") {
              setThoughtTraces(evt.thoughtTraces ?? []);
              setSources(evt.sources ?? []);
            } else {
              // [DONE]
            }

            if (data === "[DONE]") {
              setIsStreaming(false);
              return;
            }
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error desconocido en streaming.");
    } finally {
      setIsStreaming(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-auto p-4">
        <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
          <div className="text-sm font-semibold text-slate-100">Respuesta</div>
          <div className="mt-2 whitespace-pre-wrap text-sm text-slate-200">
            {answer || (isStreaming ? "Generando..." : "Haz una pregunta para iniciar el RAG.")}
          </div>

          {error ? (
            <div className="mt-3 rounded-md border border-red-500/50 bg-red-500/10 p-3 text-sm text-red-200">
              {error}
            </div>
          ) : null}
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
            <div className="text-sm font-semibold text-slate-100">Thought Traces</div>
            <div className="mt-2 text-xs text-slate-400">
              {thoughtTraces.length ? "Eventos:" : "Sin traces todavía."}
            </div>
            <div className="mt-2 space-y-2">
              {thoughtTraces.map((t, idx) => (
                <div key={`${t.stage}-${idx}`} className="rounded-md border border-slate-800 p-3">
                  <div className="text-xs font-semibold text-slate-200">{t.stage}</div>
                  <pre className="mt-1 overflow-auto text-[11px] text-slate-400">
                    {JSON.stringify(t.details, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
            <div className="text-sm font-semibold text-slate-100">Sources (Citaciones)</div>
            <div className="mt-2 text-xs text-slate-400">
              {sources.length ? `${sources.length} fragmentos` : "Sin fuentes todavía."}
            </div>
            <div className="mt-2 space-y-2">
              {sources.map((s) => (
                <div key={s.fileId + ":" + s.fragment.slice(0, 20)} className="rounded-md border border-slate-800 p-3">
                  <div className="flex items-baseline justify-between gap-2">
                    <div className="text-xs font-semibold text-slate-200">{s.fileName}</div>
                    {s.score !== null && s.score !== undefined ? (
                      <div className="text-[11px] text-slate-500">score: {s.score}</div>
                    ) : null}
                  </div>
                  <div className="mt-2 whitespace-pre-wrap text-[12px] text-slate-300">
                    {s.fragment}
                  </div>
                  {s.sourceUrl ? (
                    <a
                      className="mt-2 block text-[12px] text-sky-400 underline"
                      href={s.sourceUrl}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Ver en la nube
                    </a>
                  ) : null}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <form onSubmit={onSubmit} className="border-t border-slate-800 p-3">
        <div className="flex items-end gap-3">
          <textarea
            className="min-h-[48px] w-full flex-1 resize-none rounded-md border border-slate-800 bg-slate-950 p-2 text-sm text-slate-100 outline-none focus:border-sky-400"
            placeholder="Pregunta para el RAG..."
            value={query}
            onChange={(ev) => setQuery(ev.target.value)}
          />
          <button
            type="submit"
            disabled={isStreaming || !query.trim()}
            className="rounded-md bg-sky-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {isStreaming ? "Enviando..." : "Enviar"}
          </button>
        </div>
      </form>
    </div>
  );
}

