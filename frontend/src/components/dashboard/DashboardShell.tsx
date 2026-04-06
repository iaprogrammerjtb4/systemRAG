"use client";

import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";

import { GoogleSessionPanel } from "@/components/auth/GoogleSessionPanel";
import { SessionWelcomeBanner } from "@/components/auth/SessionWelcomeBanner";
import { PlaygroundChat } from "@/components/chat/PlaygroundChat";

export function DashboardShell() {
  return (
    <div className="h-screen w-screen">
      <PanelGroup direction="horizontal" className="h-full w-full">
        <Panel defaultSize={25} minSize={20}>
          <aside className="h-full border-r border-slate-800 bg-slate-950 p-4">
            <div className="text-sm font-semibold text-slate-100">Sidebar</div>

            <div className="mt-3">
              <GoogleSessionPanel />
            </div>

            <div className="mt-4 space-y-4">
              <section>
                <div className="text-xs uppercase tracking-wide text-slate-400">Proyectos</div>
                <div className="mt-2 rounded-md border border-slate-800 p-3 text-sm text-slate-200">
                  Demo / Default
                </div>
              </section>

              <section>
                <div className="text-xs uppercase tracking-wide text-slate-400">Fuentes de Datos</div>
                <div className="mt-2 space-y-2 text-sm text-slate-200">
                  <div className="rounded-md border border-slate-800 p-3">Google Drive</div>
                  <div className="rounded-md border border-slate-800 p-3 opacity-70">
                    OneDrive (placeholder)
                  </div>
                </div>
              </section>

              <section>
                <div className="text-xs uppercase tracking-wide text-slate-400">Configuración LLM</div>
                <div className="mt-2 rounded-md border border-slate-800 p-3 text-sm text-slate-200">
                  Modelo: <span className="font-medium">gpt-4o</span>
                  <div className="mt-1 text-xs text-slate-400">Temp/TopP: ajuste en el futuro</div>
                </div>
              </section>
            </div>
          </aside>
        </Panel>

        <PanelResizeHandle className="w-1 bg-slate-800" />

        <Panel defaultSize={75} minSize={40}>
          <div className="flex h-full flex-col bg-slate-950">
            <SessionWelcomeBanner />
            <header className="border-b border-slate-800 p-4">
              <div className="text-sm font-semibold text-slate-100">Playground de Orquestación</div>
              <div className="mt-1 text-xs text-slate-400">
                Streaming de respuesta + “Sources” (citaciones) y “Thought Traces”.
              </div>
            </header>

            <div className="flex-1 overflow-hidden">
              <PlaygroundChat />
            </div>
          </div>
        </Panel>
      </PanelGroup>
    </div>
  );
}

