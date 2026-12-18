import React, { useEffect, useState } from "react";
import { Activity, Calendar, Cpu, Film, ListVideo, Palette } from "lucide-react";
import { api } from "./api";
import { AgentsView } from "./components/AgentsView";
import { BrandToolsView } from "./components/BrandToolsView";
import { CalendarView } from "./components/CalendarView";
import { LiveStudio } from "./components/LiveStudio";
import { QueueView } from "./components/QueueView";
import { RunsView } from "./components/RunsView";
import type { HealthData, RunSummary, StudioStatus } from "./types";

type TabId = "live" | "queue" | "agents" | "runs" | "calendar" | "brand";

const TABS: Array<{ id: TabId; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: "live", label: "Estudio en Vivo", icon: Activity },
  { id: "queue", label: "Cola de Producción", icon: ListVideo },
  { id: "agents", label: "Agentes y Tokens", icon: Cpu },
  { id: "runs", label: "Videos y Revisión", icon: Film },
  { id: "calendar", label: "Calendario", icon: Calendar },
  { id: "brand", label: "Marca y Herramientas", icon: Palette },
];

export default function App() {
  const [tab, setTab] = useState<TabId>("live");
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [health, setHealth] = useState<HealthData | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [preselectedRun, setPreselectedRun] = useState<{ source: "local" | "archive"; run: string } | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 4000);
  };

  const refresh = async () => {
    try {
      const [st, hl] = await Promise.all([api.status(), api.health()]);
      setStatus(st);
      setHealth(hl);
    } catch {
      // ignorar fallo transitorio
    }
  };

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 4000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#07070b]/85 backdrop-blur-xl">
        <div className="max-w-[1440px] mx-auto px-4 md:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-orange-500 via-violet-500 to-emerald-400 shadow-[0_0_24px_rgba(167,139,250,0.4)]" />
            <div>
              <div className="font-extrabold tracking-tight text-lg leading-none">TRENDVERSO STUDIO</div>
              <div className="text-[11px] font-mono text-zinc-400 uppercase tracking-widest mt-0.5">
                Claude Code + Antigravity · Puerto {health?.port || 8766}
              </div>
            </div>
          </div>

          <nav className="flex flex-wrap gap-1.5">
            {TABS.map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id)}
                  className={`px-3.5 py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
                    active
                      ? "bg-white/15 text-white border border-white/20"
                      : "text-zinc-400 hover:text-white hover:bg-white/5"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {t.label}
                </button>
              );
            })}
          </nav>

          <div className="hidden xl:flex items-center gap-2 text-[11px] font-mono">
            <span
              className={`px-2.5 py-1 rounded-full border ${
                health?.providers?.claude_code?.installed
                  ? "border-violet-500/40 bg-violet-500/10 text-violet-300"
                  : "border-zinc-700 text-zinc-500"
              }`}
            >
              Claude {health?.providers?.claude_code?.installed ? "OK" : "No"}
            </span>
            <span
              className={`px-2.5 py-1 rounded-full border ${
                health?.providers?.agy?.installed
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-zinc-700 text-zinc-500"
              }`}
            >
              Antigravity {health?.providers?.agy?.installed ? "OK" : "No"}
            </span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 md:px-6 py-6">
        {tab === "live" && <LiveStudio status={status} health={health} onRefresh={refresh} onNotify={notify} />}
        {tab === "queue" && <QueueView onNotify={notify} />}
        {tab === "agents" && <AgentsView onNotify={notify} />}
        {tab === "runs" && (
          <RunsView
            onNotify={notify}
            onScheduleRun={(r: RunSummary) => {
              setPreselectedRun({ source: r.source, run: r.run });
              setTab("calendar");
            }}
          />
        )}
        {tab === "calendar" && <CalendarView onNotify={notify} preselectedRun={preselectedRun} />}
        {tab === "brand" && <BrandToolsView health={health} onNotify={notify} />}
      </main>

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl bg-zinc-900/95 border border-violet-400/40 shadow-2xl text-sm text-white">
          {toast}
        </div>
      )}
    </div>
  );
}
