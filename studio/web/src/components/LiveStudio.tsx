import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  CheckCircle2,
  Clock,
  Dices,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Sparkles,
  Square,
  Terminal,
  Zap,
} from "lucide-react";
import { api, type Voz } from "../api";
import { ELIGE_VOZ, VozSelector } from "./VozSelector";
import type { HealthData, RandomTopic, StudioStatus } from "../types";

interface Props {
  status: StudioStatus | null;
  health: HealthData | null;
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

const STEP_PROVIDER_ROLE: Record<string, string> = {
  investigador: "investigador",
  productor: "productor",
  guionista: "guionista",
  revisor_guion: "revisor_guion",
  editor: "animador",
  escenas3d: "animador",
  miniatura: "miniatura",
  evaluador: "revisor_visual",
};

const fmtSecs = (total: number): string => {
  const s = Math.max(0, Math.round(total));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const r = s % 60;
  if (m >= 60) return `${Math.floor(m / 60)}h ${(m % 60).toString().padStart(2, "0")}m`;
  return `${m}m ${r.toString().padStart(2, "0")}s`;
};

const fmtEst = (total: number): string => {
  const m = Math.max(1, Math.round(total / 60));
  return m >= 60 ? `${Math.floor(m / 60)}h ${(m % 60).toString().padStart(2, "0")}m` : `${m}m`;
};

export const LiveStudio: React.FC<Props> = ({ status, health, onRefresh, onNotify }) => {
  const [liveLines, setLiveLines] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [quickPlatform, setQuickPlatform] = useState("facebook");
  const [voz, setVoz] = useState<Voz>("con");
  const eligeVoz = ELIGE_VOZ.includes(quickPlatform);
  const vozActual: Voz = eligeVoz ? voz : "con";
  const [randomTopic, setRandomTopic] = useState<RandomTopic | null>(null);
  const [rolling, setRolling] = useState(false);
  const [elapsedOffset, setElapsedOffset] = useState(0);
  // null = nadie lo está cambiando; así el refresco del estado no borra lo que se escribe
  const [descansoEdit, setDescansoEdit] = useState<string | null>(null);
  const descansoTxt = descansoEdit ?? String(status?.descanso_min ?? "");
  const descansoOk = /^\d{1,3}$/.test(descansoTxt.trim()) && Number(descansoTxt) <= 240;
  const logContainerRef = useRef<HTMLDivElement | null>(null);
  const wasAtBottomRef = useRef(true);
  const lastLogSigRef = useRef("");

  const displayedLines =
    liveLines.length > 0
      ? liveLines
      : (status?.activity || []).map((a) => `${a.t} [${a.who}] ${a.msg}`);
  const logSig = `${displayedLines.length}:${displayedLines[displayedLines.length - 1] || ""}`;

  useEffect(() => {
    setElapsedOffset(0);
    if (!status?.running) return;
    const id = setInterval(() => setElapsedOffset((x) => x + 1), 1000);
    return () => clearInterval(id);
  }, [status]);

  useEffect(() => {
    if (logSig === lastLogSigRef.current) return;
    lastLogSigRef.current = logSig;
    const el = logContainerRef.current;
    if (el && wasAtBottomRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [logSig]);

  useEffect(() => {
    const es = new EventSource("/api/logs/stream");
    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (Array.isArray(data.lines)) {
          setLiveLines((prev) => (data.reset ? data.lines : [...prev, ...data.lines]).slice(-120));
        }
      } catch {
        // ignorar
      }
    };
    return () => es.close();
  }, []);

  const handleAction = async (fn: () => Promise<any>, msg: string) => {
    setBusy(true);
    try {
      const res = await fn();
      onNotify(res?.detail || msg);
      onRefresh();
    } catch (e: any) {
      onNotify(`Error: ${e.message || e}`);
    } finally {
      setBusy(false);
    }
  };

  const handleRollTopic = async () => {
    setRolling(true);
    try {
      const picked = await api.randomTopic(quickPlatform, randomTopic?.title || "", vozActual);
      setRandomTopic(picked);
      onNotify(`Tema random listo (${picked.niche})`);
    } catch (e: any) {
      onNotify(`Error eligiendo tema random: ${e.message || e}`);
    } finally {
      setRolling(false);
    }
  };

  const handleProduceRandomNow = async () => {
    setBusy(true);
    try {
      const opts = randomTopic
        ? {
            topic_title: randomTopic.title,
            topic_prompt: randomTopic.prompt,
            topic_cierre: randomTopic.cierre,
            voz: vozActual,
          }
        : { random_topic: true, voz: vozActual };
      const res = await api.startPipeline("single", quickPlatform, "evaluador", opts);
      if (!randomTopic && res.topic?.title) {
        setRandomTopic({
          ok: true,
          platform: quickPlatform,
          niche: res.topic.niche || quickPlatform,
          title: res.topic.title,
          prompt: res.topic.prompt || "",
          cierre: res.topic.cierre || "",
          voice_mode: res.topic.voice_mode || "default",
          pool_size: res.topic.pool_size || 0,
          available_count: res.topic.available_count || 0,
        });
      }
      onNotify(`Producción iniciada (${quickPlatform}): ${res.topic?.title || randomTopic?.title || "tema random"}`);
      onRefresh();
    } catch (e: any) {
      onNotify(`Error iniciando producción: ${e.message || e}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSendRandomToQueue = async () => {
    setBusy(true);
    try {
      const picked = randomTopic || (await api.randomTopic(quickPlatform, "", vozActual));
      if (!randomTopic) setRandomTopic(picked);
      await api.addTopic({
        platform: quickPlatform,
        title: picked.title,
        prompt: picked.prompt || "",
        animation: "",
        cierre: picked.cierre || "",
        voice_mode: picked.voice_mode || "default",
        voz: vozActual,
      });
      onNotify(`Tema random enviado a la cola: ${picked.title}`);
      onRefresh();
    } catch (e: any) {
      onNotify(`Error enviando a cola: ${e.message || e}`);
    } finally {
      setBusy(false);
    }
  };

  const steps = status?.steps || [];
  const doneCount = steps.filter((s) => s.state === "listo").length;
  const totalCount = Math.max(1, steps.filter((s) => s.key !== "publish").length);
  const fallbackPct = status?.finished ? 100 : Math.round((doneCount / totalCount) * 100);
  const pct = status?.progress_pct ?? fallbackPct;
  const activeStep = steps.find((s) => s.state === "en_curso");
  const activeLiveSecs = activeStep ? (activeStep.secs || 0) + elapsedOffset : 0;
  const activeExpectedS = activeStep ? activeStep.expected_s || activeStep.avg || 0 : 0;
  const activeOverdue = Boolean(activeStep && activeExpectedS > 0 && activeLiveSecs > activeExpectedS);
  const activeOvertimeS = Math.max(0, activeLiveSecs - activeExpectedS);

  return (
    <div className="space-y-5">
      {/* Hero Banner */}
      <div className="glass-card rounded-2xl p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div className="space-y-2 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2 text-xs font-mono uppercase tracking-wider">
            <span
              className={`px-2.5 py-1 rounded-full border ${
                status?.descanso
                  ? "bg-sky-500/15 border-sky-400/40 text-sky-300"
                  : status?.running
                  ? "bg-orange-500/15 border-orange-400/40 text-orange-300"
                  : status?.paused
                  ? "bg-amber-500/15 border-amber-400/40 text-amber-300"
                  : "bg-emerald-500/15 border-emerald-400/30 text-emerald-300"
              }`}
            >
              {status?.descanso
                ? `❄ Descansando hasta ${new Date(status.descanso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`
                : status?.running ? "● Produciendo ahora" : status?.paused ? "❚❚ Cola en pausa" : "○ Listo para producir"}
            </span>
            {activeOverdue && activeStep && (
              <span className="px-2.5 py-1 rounded-full bg-rose-500/20 border border-rose-400/50 text-rose-200 flex items-center gap-1.5 animate-pulse">
                <AlertTriangle className="w-3.5 h-3.5" />
                {activeStep.label} excedió tiempo esperado (+{fmtSecs(activeOvertimeS)})
              </span>
            )}
            {status?.info?.platform && (
              <span className="px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-zinc-300">
                Red: {status.info.platform}
              </span>
            )}
            {status?.active_worker && (
              <span className="px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/35 text-emerald-200 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                {status.active_worker.name}
                {status.active_worker.model ? ` · ${status.active_worker.model}` : ""} · CPU {status.active_worker.cpu.toFixed(1)}% ·{" "}
                {status.active_worker.elapsed}
              </span>
            )}
            <span className="px-2.5 py-1 rounded-full bg-white/5 border border-white/10 text-zinc-400 flex items-center gap-1">
              <BatteryCharging className="w-3.5 h-3.5" /> {status?.power || health?.power || "mac"}
            </span>
          </div>
          <h2 className="text-2xl md:text-3xl font-extrabold bg-gradient-to-r from-white via-violet-200 to-orange-200 bg-clip-text text-transparent">
            {status?.info?.title || "Trendverso Studio · Orquestación Híbrida"}
          </h2>
          <p className="text-sm text-zinc-400">
            {status?.info?.hook ||
              `Workspace aislado en ${health?.workspace || "/ruta/a/trendverso"} · Claude Code + Antigravity (agy) con failover automático.`}
          </p>
        </div>

        {/* Action controls + Progress Ring */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-3 bg-black/40 border border-white/10 rounded-2xl px-4 py-3">
            <div className="relative w-14 h-14 rounded-full flex items-center justify-center bg-white/5">
              <svg className="w-14 h-14 -rotate-90" viewBox="0 0 36 36">
                <circle cx="18" cy="18" r="15.5" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="3" />
                <circle
                  cx="18"
                  cy="18"
                  r="15.5"
                  fill="none"
                  stroke="#ff8a3d"
                  strokeWidth="3"
                  strokeDasharray={`${pct} 100`}
                  strokeLinecap="round"
                />
              </svg>
              <span className="absolute text-sm font-bold font-mono">{pct}%</span>
            </div>
            <div className="text-xs">
              <div className="text-zinc-400">Cola pendiente</div>
              <div className="font-semibold text-white">
                {status?.queue_counts?.temas ?? 0} temas · {status?.queue_counts?.rehacer ?? 0} rehacer
              </div>
              {status?.eta && (
                <div className="text-orange-300 font-mono mt-0.5">
                  Termina ~{new Date(status.eta).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}
                  {status?.remaining ? ` · faltan ${fmtEst(status.remaining)}` : ""}
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              disabled={busy}
              onClick={() => handleAction(() => api.startPipeline("queue"), "Cola iniciada en Trendverso")}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-orange-500 hover:brightness-110 font-semibold text-sm flex items-center gap-2 disabled:opacity-50"
            >
              <Play className="w-4 h-4" /> Iniciar Cola
            </button>
            <button
              disabled={busy}
              onClick={() => handleAction(() => api.startPipeline("mock", "", "evaluador"), "Video de prueba (mock) iniciado")}
              className="px-3.5 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-sm font-medium flex items-center gap-1.5 disabled:opacity-50"
            >
              <Zap className="w-4 h-4 text-emerald-400" /> Prueba Mock
            </button>
            <button
              disabled={busy}
              onClick={() =>
                handleAction(
                  () => api.pausePipeline(!status?.paused),
                  status?.paused ? "Cola reanudada" : "Cola pausada (logs/PAUSA)"
                )
              }
              className="px-3.5 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-sm font-medium flex items-center gap-1.5 disabled:opacity-50"
            >
              <Pause className="w-4 h-4 text-amber-300" /> {status?.paused ? "Reanudar" : "Pausar"}
            </button>
            {status?.running && (
              <button
                disabled={busy}
                onClick={() => handleAction(() => api.stopPipeline(), "Procesos de Trendverso detenidos")}
                className="px-3.5 py-2.5 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-200 text-sm font-medium flex items-center gap-1.5"
              >
                <Square className="w-4 h-4" /> Detener
              </button>
            )}
          </div>
          <form
            className="flex flex-wrap items-center gap-2 text-xs text-zinc-400"
            onSubmit={(e) => {
              e.preventDefault();
              if (!descansoOk) return;
              const n = Number(descansoTxt);
              handleAction(async () => {
                await api.setDescanso(n);
                setDescansoEdit(null);
              }, n ? `Descanso entre videos: ${n} min` : "Sin descanso entre videos");
            }}
          >
            <label htmlFor="descanso-min">Descanso entre videos (min)</label>
            <input
              id="descanso-min"
              type="number"
              min={0}
              max={240}
              step={1}
              value={descansoTxt}
              onChange={(e) => setDescansoEdit(e.target.value)}
              aria-describedby="descanso-ayuda"
              className="w-20 px-2.5 py-1.5 rounded-lg bg-black/40 border border-white/10 text-white font-mono"
            />
            <button
              type="submit"
              disabled={busy || descansoEdit === null || !descansoOk}
              className="px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-white font-medium disabled:opacity-50"
            >
              Guardar
            </button>
            <span id="descanso-ayuda" className={descansoEdit !== null && !descansoOk ? "text-rose-300" : ""}>
              {descansoEdit !== null && !descansoOk ? "Escribe un número de 0 a 240" : "0 = sin descanso"}
            </span>
          </form>
        </div>
      </div>

      {/* Lanzamiento rápido · Tema random del nicho */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Sparkles className="w-4 h-4 text-violet-400" />
              Lanzamiento rápido · Tema random del nicho
            </div>
            <p className="text-xs text-zinc-400">
              Elige una plataforma y sortea un tema alineado a su nicho sin repetir videos previos ni gastar tokens.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={quickPlatform}
              onChange={(e) => {
                setQuickPlatform(e.target.value);
                setRandomTopic(null);
              }}
              className="bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-xs font-medium text-white max-w-full"
            >
              <option value="facebook">Facebook (Finanzas · Pro + Cotidianas · 60-70s)</option>
              <option value="youtube">Cine (con voz: 2 partes)</option>
              <option value="instagram">Comics y anime · análisis con enseñanza (60-70s)</option>
              <option value="satisfactorio">My Marble World · canicas (en inglés, sin voz)</option>
              <option value="construcciones">My Marble World · construcciones (en inglés, sin voz)</option>
              <option value="tiktok">TikTok (Tendencia / Resumen)</option>
            </select>

            <button
              type="button"
              disabled={rolling || busy}
              onClick={handleRollTopic}
              className="px-3.5 py-2 rounded-xl bg-violet-500/20 hover:bg-violet-500/30 border border-violet-400/40 text-violet-200 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
            >
              <Dices className="w-4 h-4" /> {rolling ? "Sorteando..." : "Tema random"}
            </button>

            <button
              type="button"
              disabled={busy || rolling}
              onClick={handleProduceRandomNow}
              className="px-3.5 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-violet-600 hover:brightness-110 text-white text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" /> Producir ahora
            </button>

            <button
              type="button"
              disabled={busy || rolling}
              onClick={handleSendRandomToQueue}
              className="px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-zinc-200 text-xs font-medium flex items-center gap-1.5 disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" /> Enviar a cola
            </button>
          </div>
        </div>

        {eligeVoz && (
          <div className="max-w-md">
            <VozSelector value={voz} onChange={setVoz} name="voz-rapido" />
          </div>
        )}

        {randomTopic && (
          <div className="bg-black/40 border border-white/10 rounded-xl p-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono">
              <span className="px-2 py-0.5 rounded-md bg-violet-500/20 text-violet-200 border border-violet-400/30">
                {randomTopic.niche}
              </span>
              <span className="text-zinc-400">
                Disponibles sin usar: {randomTopic.available_count}/{randomTopic.pool_size}
              </span>
            </div>
            <input
              value={randomTopic.title}
              onChange={(e) => setRandomTopic({ ...randomTopic, title: e.target.value })}
              className="w-full bg-black/50 border border-white/15 rounded-lg px-3 py-2 text-sm font-semibold text-white"
            />
            {randomTopic.prompt && <p className="text-xs text-zinc-300 leading-relaxed">{randomTopic.prompt}</p>}
            {randomTopic.cierre && (
              <p className="text-xs text-emerald-300/90 font-mono">Cierre sugerido: {randomTopic.cierre}</p>
            )}
          </div>
        )}
      </div>

      {/* Pipeline 6 Teams Flow */}
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-3">
        {steps.map((s) => {
          const roleKey = STEP_PROVIDER_ROLE[s.key];
          const agentInfo = roleKey ? status?.agents_summary?.[roleKey] : undefined;
          const isAgy = agentInfo?.provider === "agy";
          const liveSecs = s.state === "en_curso" ? (s.secs || 0) + elapsedOffset : s.secs || 0;
          const expectedS = s.expected_s || s.avg || 0;
          const isOverdue = s.state === "en_curso" && expectedS > 0 && liveSecs > expectedS;
          const overtimeS = Math.max(0, liveSecs - expectedS);
          const border =
            isOverdue
              ? "border-rose-400/70 bg-rose-500/10 shadow-[0_0_25px_rgba(244,63,94,0.22)]"
              : s.state === "en_curso"
              ? "border-orange-400/60 bg-orange-500/10 shadow-[0_0_25px_rgba(255,138,61,0.18)]"
              : s.state === "listo"
              ? "border-violet-400/40 bg-violet-500/5"
              : s.state === "error"
              ? "border-rose-500/50 bg-rose-500/10"
              : "border-white/10 bg-[#101018]/70";
          return (
            <div key={s.key} className={`rounded-2xl border p-3.5 flex flex-col justify-between gap-2 ${border}`}>
              <div className="flex items-center justify-between gap-1">
                <span className="text-xs font-semibold text-white truncate">{s.label}</span>
                {s.state === "listo" && <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />}
                {isOverdue && <AlertTriangle className="w-4 h-4 text-rose-400 animate-pulse shrink-0" />}
                {s.state === "en_curso" && !isOverdue && <RefreshCw className="w-4 h-4 text-orange-400 animate-spin shrink-0" />}
                {s.state === "error" && <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />}
                {s.state === "pendiente" && <Clock className="w-3.5 h-3.5 text-zinc-500 shrink-0" />}
              </div>
              {agentInfo ? (
                <div className="flex flex-col gap-1">
                  <span
                    className={`inline-flex items-center w-fit px-2 py-0.5 rounded-md text-[10px] font-mono ${
                      isAgy ? "bg-emerald-500/15 text-emerald-300" : "bg-violet-500/15 text-violet-300"
                    }`}
                  >
                    {isAgy ? "AGY" : "CLAUDE"} · {agentInfo.model}
                  </span>
                </div>
              ) : (
                <span className="text-[10px] font-mono text-zinc-500">local / manual</span>
              )}
              <div className="space-y-1.5">
                <div className="text-[11px] font-mono text-zinc-400 flex items-center justify-between gap-1">
                  <span className={isOverdue ? "text-rose-300 font-semibold" : ""}>
                    {s.state === "en_curso"
                      ? fmtSecs(liveSecs)
                      : s.secs != null
                      ? fmtSecs(s.secs)
                      : s.resumed
                      ? "previo"
                      : s.avg
                      ? `~${fmtEst(s.avg)}`
                      : s.state}
                  </span>
                  {s.state === "en_curso" && expectedS > 0 ? (
                    <span className={`text-[10px] ${isOverdue ? "text-rose-300 font-semibold" : "text-orange-300/80"}`}>
                      {isOverdue ? `+${fmtSecs(overtimeS)}` : `~${fmtEst(expectedS)} est.`}
                    </span>
                  ) : null}
                </div>
                {isOverdue && (
                  <div className="text-[10px] font-semibold text-rose-300 leading-tight">
                    Más tiempo del esperado (esp. ~{fmtEst(expectedS)})
                  </div>
                )}
                {s.state === "en_curso" && expectedS > 0 ? (
                  <div className="w-full h-1.5 bg-white/10 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ${
                        isOverdue
                          ? "bg-gradient-to-r from-amber-400 to-rose-500 animate-pulse"
                          : "bg-gradient-to-r from-orange-400 to-violet-400"
                      }`}
                      style={{
                        width: isOverdue
                          ? "100%"
                          : `${Math.min(95, Math.max(8, Math.round((liveSecs / Math.max(30, expectedS)) * 100)))}%`,
                      }}
                    />
                  </div>
                ) : null}
              </div>
            </div>
          );
        })}
      </div>

      {/* Console + Telemetry/Recommendations */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 glass-card rounded-2xl p-4 flex flex-col h-[420px]">
          <div className="flex items-center justify-between pb-3 border-b border-white/10">
            <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
              <Terminal className="w-4 h-4 text-violet-400" />
              Consola en vivo {status?.log ? <span className="font-mono text-xs text-zinc-400">({status.log})</span> : null}
              {status?.active_worker ? (
                <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
                  ● {status.active_worker.name}
                  {status.active_worker.model ? ` (${status.active_worker.model})` : ""} activo
                </span>
              ) : null}
            </div>
            <button onClick={onRefresh} className="text-xs text-zinc-400 hover:text-white flex items-center gap-1">
              <RefreshCw className="w-3.5 h-3.5" /> Actualizar
            </button>
          </div>
          <div
            ref={logContainerRef}
            onScroll={(e) => {
              const el = e.currentTarget;
              wasAtBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 64;
            }}
            className="flex-1 overflow-y-auto mt-3 font-mono text-xs space-y-1.5 pr-2"
          >
            {displayedLines.map((line, i) => (
              <div
                key={i}
                className={`leading-relaxed break-words ${
                  line.includes("✓")
                    ? "text-emerald-300"
                    : line.toLowerCase().includes("error") || line.includes("Traceback")
                    ? "text-rose-300"
                    : line.includes("Failover")
                    ? "text-amber-300"
                    : "text-zinc-300"
                }`}
              >
                {line}
              </div>
            ))}
            {displayedLines.length === 0 && (
              <div className="text-zinc-500 py-8 text-center">Sin logs todavía. Lanza una prueba Mock o inicia la cola.</div>
            )}
          </div>
        </div>

        <div className="space-y-4">
          <div className="glass-card rounded-2xl p-4 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Activity className="w-4 h-4 text-emerald-400" /> Uso de Tokens & Failover
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              {Object.entries(status?.telemetry?.by_provider || {}).map(([prov, st]) => (
                <div key={prov} className="bg-black/40 border border-white/10 rounded-xl p-3">
                  <div className={`font-mono font-semibold ${prov === "agy" ? "text-emerald-300" : "text-violet-300"}`}>
                    {prov === "agy" ? "Antigravity" : prov === "claude_code" ? "Claude Code" : prov}
                  </div>
                  <div className="text-lg font-bold mt-1">{st.calls} llamadas</div>
                  <div className="text-zinc-400">
                    {st.ok} OK · {st.avg_s}s prom
                  </div>
                </div>
              ))}
              {Object.keys(status?.telemetry?.by_provider || {}).length === 0 && (
                <div className="col-span-2 text-xs text-zinc-500">Aún no hay llamadas registradas en telemetry.jsonl.</div>
              )}
            </div>
            {(status?.telemetry?.failovers ?? 0) > 0 && (
              <div className="text-xs text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded-xl p-2.5">
                Failovers automáticos ejecutados: <b>{status?.telemetry?.failovers}</b>
              </div>
            )}
          </div>

          <div className="glass-card rounded-2xl p-4 space-y-2.5">
            <div className="text-sm font-semibold">Estado y Recomendaciones</div>
            {(status?.recs || []).map((r, idx) => (
              <div
                key={idx}
                className={`text-xs rounded-xl p-2.5 border ${
                  r.lvl === "alta"
                    ? "bg-rose-500/10 border-rose-500/30 text-rose-200"
                    : r.lvl === "media"
                    ? "bg-amber-500/10 border-amber-500/30 text-amber-200"
                    : "bg-emerald-500/10 border-emerald-500/25 text-emerald-200"
                }`}
              >
                {r.txt}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
