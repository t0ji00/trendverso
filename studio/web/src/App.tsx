import React, { useEffect, useState } from "react";
import { Activity, Calendar, CalendarClock, Cpu, Film, ListVideo, MessagesSquare, Palette, Plug } from "lucide-react";
import { api } from "./api";
import icono from "./icono.png";
import { AgentsView } from "./components/AgentsView";
import { BrandToolsView } from "./components/BrandToolsView";
import { CalendarView } from "./components/CalendarView";
import { CommunityView } from "./components/CommunityView";
import { ConnectionsView } from "./components/ConnectionsView";
import { LiveStudio } from "./components/LiveStudio";
import { QueueView } from "./components/QueueView";
import { RunsView } from "./components/RunsView";
import { ScheduledCalendarView } from "./components/ScheduledCalendarView";
import type { HealthData, RunSummary, StudioStatus } from "./types";

type TabId = "live" | "queue" | "agents" | "runs" | "calendar" | "scheduled" | "community" | "connections" | "brand";

const TABS: Array<{ id: TabId; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: "live", label: "Estudio en Vivo", icon: Activity },
  { id: "queue", label: "Cola de Producción", icon: ListVideo },
  { id: "agents", label: "Agentes y Tokens", icon: Cpu },
  { id: "runs", label: "Videos y Revisión", icon: Film },
  { id: "calendar", label: "Programador", icon: CalendarClock },
  { id: "scheduled", label: "Calendario", icon: Calendar },
  { id: "community", label: "Comunidad", icon: MessagesSquare },
  { id: "connections", label: "Conexiones", icon: Plug },
  { id: "brand", label: "Marca y Herramientas", icon: Palette },
];

export default function App() {
  const [tab, setTab] = useState<TabId>("live");
  const [mountedTabs, setMountedTabs] = useState<TabId[]>(["live"]);
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [health, setHealth] = useState<HealthData | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [preselectedRun, setPreselectedRun] = useState<{ source: "local" | "archive"; run: string } | null>(null);

  const openTab = (next: TabId) => {
    setTab(next);
    setMountedTabs((prev) => (prev.includes(next) ? prev : [...prev, next]));
  };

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
    const id = setInterval(() => {
      if (!document.hidden) refresh();
    }, 4000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#07070b]/85 backdrop-blur-xl">
        <div className="max-w-[1440px] mx-auto px-4 md:px-6 py-2 md:py-3 flex flex-wrap items-center justify-between gap-2 md:gap-4">
          <div className="flex items-center gap-3">
            <img src={icono} alt="" className="w-9 h-9 rounded-xl shadow-[0_0_24px_rgba(167,139,250,0.4)]" />
            <div>
              <div className="font-extrabold tracking-tight text-lg leading-none">TRENDVERSO STUDIO</div>
              <div className="text-[11px] font-mono text-zinc-400 uppercase tracking-widest mt-0.5 hidden sm:block">
                Claude Code + Antigravity · Puerto {health?.port || 8766}
              </div>
            </div>
          </div>

          <nav className="flex md:flex-wrap gap-1.5 overflow-x-auto min-w-0 w-[calc(100%+2rem)] md:w-auto -mx-4 px-4 md:mx-0 md:px-0 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            {TABS.map((t) => {
              const Icon = t.icon;
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  aria-current={active ? "page" : undefined}
                  onClick={(e) => {
                    e.currentTarget.scrollIntoView({ block: "nearest", inline: "center" });
                    openTab(t.id);
                  }}
                  className={`shrink-0 whitespace-nowrap px-3.5 py-2.5 md:py-2 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition ${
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

          <div className="hidden 2xl:flex items-center gap-2 text-[11px] font-mono">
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

      {/* Main Content (mantiene montadas las pestañas visitadas para evitar recargas) */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 md:px-6 py-6">
        {mountedTabs.includes("live") && (
          <div className={tab === "live" ? "block" : "hidden"}>
            <LiveStudio status={status} health={health} onRefresh={refresh} onNotify={notify} />
          </div>
        )}
        {mountedTabs.includes("queue") && (
          <div className={tab === "queue" ? "block" : "hidden"}>
            <QueueView onNotify={notify} />
          </div>
        )}
        {mountedTabs.includes("agents") && (
          <div className={tab === "agents" ? "block" : "hidden"}>
            <AgentsView onNotify={notify} />
          </div>
        )}
        {mountedTabs.includes("runs") && (
          <div className={tab === "runs" ? "block" : "hidden"}>
            <RunsView
              onNotify={notify}
              onScheduleRun={(r: RunSummary) => {
                setPreselectedRun({ source: r.source, run: r.run });
                openTab("calendar");
              }}
            />
          </div>
        )}
        {mountedTabs.includes("calendar") && (
          <div className={tab === "calendar" ? "block" : "hidden"}>
            <CalendarView onNotify={notify} preselectedRun={preselectedRun} />
          </div>
        )}
        {mountedTabs.includes("scheduled") && (
          <div className={tab === "scheduled" ? "block" : "hidden"}>
            <ScheduledCalendarView onNotify={notify} />
          </div>
        )}
        {mountedTabs.includes("community") && (
          <div className={tab === "community" ? "block" : "hidden"}>
            <CommunityView onNotify={notify} visible={tab === "community"} onConnect={() => openTab("connections")} />
          </div>
        )}
        {mountedTabs.includes("connections") && (
          <div className={tab === "connections" ? "block" : "hidden"}>
            <ConnectionsView onNotify={notify} visible={tab === "connections"} />
          </div>
        )}
        {mountedTabs.includes("brand") && (
          <div className={tab === "brand" ? "block" : "hidden"}>
            <BrandToolsView health={health} onNotify={notify} />
          </div>
        )}
      </main>

      {toast && (
        <div className="fixed bottom-5 right-5 left-5 sm:left-auto z-50 px-4 py-3 rounded-xl bg-zinc-900/95 border border-violet-400/40 shadow-2xl text-sm text-white">
          {toast}
        </div>
      )}
    </div>
  );
}
