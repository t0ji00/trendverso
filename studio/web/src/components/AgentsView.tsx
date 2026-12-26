import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, RefreshCw, Save, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { api } from "../api";
import type { AgentRoleConfig, AgentsConfig, HealthData, TelemetrySummary } from "../types";

interface Props {
  onNotify: (msg: string) => void;
}

export const AgentsView: React.FC<Props> = ({ onNotify }) => {
  const [config, setConfig] = useState<AgentsConfig | null>(null);
  const [catalogs, setCatalogs] = useState<{
    claude_code: Array<{ id: string; label: string }>;
    agy: Array<{ id: string; label: string }>;
  }>({ claude_code: [], agy: [] });
  const [health, setHealth] = useState<HealthData["providers"] | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetrySummary | null>(null);
  const [testResult, setTestResult] = useState<Record<string, any>>({});
  const [testing, setTesting] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);

  const load = async () => {
    const [ag, tel] = await Promise.all([api.agents(), api.telemetry()]);
    setConfig(ag.config);
    setCatalogs(ag.catalogs);
    setHealth(ag.providers_health);
    setTelemetry(tel);
    setDirty(false);
  };

  useEffect(() => {
    load().catch((e) => onNotify(`Error: ${e.message}`));
  }, []);

  const updateRole = (key: string, patch: Partial<AgentRoleConfig>) => {
    if (!config) return;
    const prev = config.roles[key];
    const next = { ...prev, ...patch };
    if (patch.provider && patch.provider !== prev.provider) {
      next.model = patch.provider === "agy" ? "gemini-4-carbon-high" : "sonnet";
      next.fallback_provider = "claude_code";
      next.fallback_model = "sonnet";
    }
    setConfig({ ...config, roles: { ...config.roles, [key]: next } });
    setDirty(true);
  };

  const applyPreset = (preset: "hybrid" | "all_claude" | "all_agy") => {
    if (!config) return;
    const opusRoles = ["revisor_guion", "director_arte", "director_escenas", "toma3d", "animador", "corrector_animacion"];
    const haikuRoles = ["verificador", "pronunciacion", "revisor_visual"];
    const nextRoles: Record<string, AgentRoleConfig> = {};
    for (const [k, r] of Object.entries(config.roles)) {
      if (preset === "all_claude") {
        const m = opusRoles.includes(k) ? "opus" : haikuRoles.includes(k) ? "haiku" : "sonnet";
        nextRoles[k] = {
          ...r,
          provider: "claude_code",
          model: m,
          fallback_provider: "claude_code",
          fallback_model: m,
        };
      } else if (preset === "all_agy") {
        nextRoles[k] = {
          ...r,
          provider: "agy",
          model: ["revisor_guion", "toma3d", "animador", "corrector_animacion"].includes(k)
            ? "gemini-4-neon-high"
            : "gemini-4-carbon-medium",
          fallback_provider: "claude_code",
          fallback_model: "sonnet",
        };
      } else {
        // Regla el autor (18 dic 2026): Gemini SOLO investiga; todo lo demás en Claude sin respaldo en Gemini.
        const useAgy = k === "investigador";
        const claudeModel = opusRoles.includes(k) ? "opus" : haikuRoles.includes(k) ? "haiku" : "sonnet";
        nextRoles[k] = {
          ...r,
          provider: useAgy ? "agy" : "claude_code",
          model: useAgy ? "gemini-4-carbon-high" : claudeModel,
          fallback_provider: "claude_code",
          fallback_model: useAgy ? "sonnet" : claudeModel,
        };
      }
    }
    setConfig({ ...config, roles: nextRoles });
    setDirty(true);
  };

  const save = async () => {
    if (!config) return;
    await api.saveAgents(config);
    setDirty(false);
    onNotify("Configuración de los 15 agentes guardada");
  };

  const runTest = async (provider: "claude_code" | "agy", model: string) => {
    setTesting(provider);
    try {
      const res = await api.testAgent(provider, model);
      setTestResult((prev) => ({ ...prev, [provider]: res }));
      onNotify(res.ok ? `${provider} respondió en ${res.duration_s}s` : `Fallo en ${provider}: ${res.error}`);
    } finally {
      setTesting(null);
    }
  };

  if (!config) return <div className="text-zinc-400 text-sm">Cargando matriz de agentes...</div>;

  return (
    <div className="space-y-5">
      {/* Provider Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {(
          [
            {
              key: "claude_code" as const,
              title: "Claude Code (Suscripción)",
              color: "border-violet-400/35",
              badge: "text-violet-300 bg-violet-500/15",
              defaultModel: "haiku",
            },
            {
              key: "agy" as const,
              title: "Antigravity CLI (agy · Gemini 4)",
              color: "border-emerald-400/35",
              badge: "text-emerald-300 bg-emerald-500/15",
              defaultModel: "gemini-4-hydrogen-low",
            },
          ] as const
        ).map((p) => {
          const info = health?.[p.key];
          const tr = testResult[p.key];
          return (
            <div key={p.key} className={`glass-card rounded-2xl p-4 border ${p.color} flex flex-col justify-between gap-3`}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className={`px-2 py-0.5 rounded-md text-xs font-mono ${p.badge}`}>{p.key}</span>
                    <h3 className="font-bold">{p.title}</h3>
                  </div>
                  <p className="text-xs text-zinc-400 mt-1">{info?.detail || "Verificando binario..."}</p>
                  {info?.path && <p className="text-[11px] font-mono text-zinc-500 mt-0.5">{info.path}</p>}
                </div>
                <button
                  disabled={testing === p.key || !info?.installed}
                  onClick={() => runTest(p.key, p.defaultModel)}
                  className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-40"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${testing === p.key ? "animate-spin" : ""}`} />
                  Probar conexión
                </button>
              </div>
              {tr && (
                <div
                  className={`text-xs font-mono rounded-xl px-3 py-2 flex items-center gap-2 ${
                    tr.ok ? "bg-emerald-500/10 text-emerald-300" : "bg-rose-500/10 text-rose-300"
                  }`}
                >
                  {tr.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <XCircle className="w-4 h-4 shrink-0" />}
                  {tr.ok ? `OK en ${tr.duration_s}s (${tr.model})` : tr.error}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Controls Bar */}
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 cursor-pointer text-sm">
            <input
              type="checkbox"
              checked={config.auto_failover}
              onChange={(e) => {
                setConfig({ ...config, auto_failover: e.target.checked });
                setDirty(true);
              }}
              className="rounded border-white/20 bg-black/50 text-emerald-400"
            />
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Failover automático si un proveedor llega a su límite</span>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => applyPreset("hybrid")}
            className="px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-medium flex items-center gap-1"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-300" /> Recomendado (Gemini investiga · resto Claude)
          </button>
          <button
            onClick={() => applyPreset("all_claude")}
            className="px-3 py-1.5 rounded-xl bg-violet-500/15 hover:bg-violet-500/25 border border-violet-400/30 text-violet-200 text-xs font-medium"
          >
            Todo Claude
          </button>
          <button
            onClick={() => applyPreset("all_agy")}
            className="px-3 py-1.5 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-400/30 text-emerald-200 text-xs font-medium"
          >
            Todo Antigravity
          </button>
          <button
            onClick={save}
            disabled={!dirty}
            className={`px-4 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 ${
              dirty
                ? "bg-gradient-to-r from-violet-600 to-emerald-500 text-white"
                : "bg-white/5 text-zinc-500 cursor-not-allowed"
            }`}
          >
            <Save className="w-3.5 h-3.5" /> Guardar Cambios
          </button>
        </div>
      </div>

      {/* 14 Agents Table */}
      <div className="glass-card rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-white/5 text-zinc-400 uppercase font-mono">
              <tr>
                <th className="px-4 py-3">Agente / Equipo</th>
                <th className="px-3 py-3">Proveedor Primario</th>
                <th className="px-3 py-3">Modelo</th>
                <th className="px-3 py-3">Esfuerzo</th>
                <th className="px-3 py-3">Fallback</th>
                <th className="px-3 py-3">Modelo Fallback</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {Object.entries(config.roles).map(([key, r]) => {
                const primCatalog = r.provider === "agy" ? catalogs.agy : catalogs.claude_code;
                const fbCatalog = r.fallback_provider === "agy" ? catalogs.agy : catalogs.claude_code;
                return (
                  <tr key={key} className="hover:bg-white/[0.02]">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-white flex items-center gap-1.5">
                        <Cpu className="w-3.5 h-3.5 text-zinc-500" /> {r.label}
                      </div>
                      <div className="text-[11px] text-zinc-400">{r.team} · {r.description}</div>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={r.provider}
                        onChange={(e) => updateRole(key, { provider: e.target.value as AgentRoleConfig["provider"] })}
                        className={`rounded-lg px-2.5 py-1.5 border bg-black/50 font-mono ${
                          r.provider === "agy" ? "border-emerald-500/40 text-emerald-300" : "border-violet-500/40 text-violet-300"
                        }`}
                      >
                        <option value="claude_code">claude_code</option>
                        <option value="agy">agy (Antigravity)</option>
                      </select>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={r.model}
                        onChange={(e) => updateRole(key, { model: e.target.value })}
                        className="rounded-lg px-2.5 py-1.5 border border-white/10 bg-black/50 font-mono text-zinc-200 max-w-[200px]"
                      >
                        {primCatalog.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={r.effort}
                        onChange={(e) => updateRole(key, { effort: e.target.value })}
                        className="rounded-lg px-2 py-1.5 border border-white/10 bg-black/50 font-mono text-zinc-300"
                      >
                        <option value="low">low</option>
                        <option value="medium">medium</option>
                        <option value="high">high</option>
                        {r.provider === "agy" && <option value="xhigh">xhigh</option>}
                      </select>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={r.fallback_provider}
                        onChange={(e) => updateRole(key, { fallback_provider: e.target.value })}
                        className="rounded-lg px-2 py-1.5 border border-white/10 bg-black/50 font-mono text-zinc-400"
                      >
                        <option value="">Ninguno</option>
                        <option value="claude_code">claude_code</option>
                        <option value="agy">agy</option>
                      </select>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={r.fallback_model}
                        disabled={!r.fallback_provider}
                        onChange={(e) => updateRole(key, { fallback_model: e.target.value })}
                        className="rounded-lg px-2 py-1.5 border border-white/10 bg-black/50 font-mono text-zinc-400 max-w-[180px] disabled:opacity-40"
                      >
                        {fbCatalog.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.label}
                          </option>
                        ))}
                      </select>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Recent Telemetry */}
      {telemetry && telemetry.recent.length > 0 && (
        <div className="glass-card rounded-2xl p-4 space-y-2">
          <h4 className="text-sm font-semibold">Últimas llamadas registradas ({telemetry.total_calls} totales)</h4>
          <div className="max-h-52 overflow-y-auto space-y-1 font-mono text-xs">
            {telemetry.recent.slice(0, 20).map((ev, i) => (
              <div key={i} className="flex flex-wrap items-center justify-between gap-2 bg-black/30 rounded-lg px-3 py-1.5">
                <div className="flex items-center gap-2">
                  <span className={ev.status === "ok" ? "text-emerald-400" : "text-rose-400"}>●</span>
                  <span className="text-white font-semibold">{ev.role}</span>
                  <span className={ev.provider === "agy" ? "text-emerald-300" : "text-violet-300"}>
                    {ev.provider}:{ev.model}
                  </span>
                  {ev.fallback_from && <span className="text-amber-300">(failover desde {ev.fallback_from})</span>}
                </div>
                <div className="text-zinc-400">
                  {ev.duration_s}s {ev.usage?.total_tokens ? `· ${ev.usage.total_tokens} tok` : ""}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
