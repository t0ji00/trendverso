import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, RefreshCw, Save, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { api } from "../api";
import type { AgentRoleConfig, AgentsConfig, HealthData, ModelOption, TelemetrySummary } from "../types";

const EFFORTS: Record<string, string> = { low: "Bajo", medium: "Medio", high: "Alto", xhigh: "Muy alto" };
const NEEDS: Record<string, string> = {
  web: "Busca en internet",
  imagenes: "Mira imágenes",
  archivos: "Escribe y prueba archivos: solo Claude",
};

interface Props {
  onNotify: (msg: string) => void;
}

export const AgentsView: React.FC<Props> = ({ onNotify }) => {
  const [config, setConfig] = useState<AgentsConfig | null>(null);
  const [catalogs, setCatalogs] = useState<{ claude_code: ModelOption[]; agy: ModelOption[] }>({ claude_code: [], agy: [] });
  const [recommended, setRecommended] = useState<Array<AgentRoleConfig & { id: string }>>([]);
  const [health, setHealth] = useState<HealthData["providers"] | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetrySummary | null>(null);
  const [testResult, setTestResult] = useState<Record<string, any>>({});
  const [testing, setTesting] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);

  const load = async () => {
    const [ag, tel] = await Promise.all([api.agents(), api.telemetry()]);
    setConfig(ag.config);
    setCatalogs(ag.catalogs);
    setRecommended(ag.recommended);
    setHealth(ag.providers_health);
    setTelemetry(tel);
    setDirty(false);
  };

  useEffect(() => {
    load().catch((e) => onNotify(`Error: ${e.message}`));
  }, []);

  const setRole = (key: string, patch: Partial<AgentRoleConfig>) => {
    if (!config) return;
    setConfig({ ...config, roles: { ...config.roles, [key]: { ...config.roles[key], ...patch } } });
    setDirty(true);
  };

  // Gemini lleva el esfuerzo dentro del nombre del modelo («gemini-4-neon-medium»); en pantalla van por separado.
  const family = (provider: string, model: string) =>
    provider === "agy" ? model.replace(/-(low|medium|high|xhigh)$/, "") : model;
  const find = (provider: string, model: string) =>
    (provider === "agy" ? catalogs.agy : catalogs.claude_code).find((m) => m.id === family(provider, model));

  /** Lo que se guarda al elegir un modelo con un esfuerzo; si ese modelo no tiene ese esfuerzo, usa el más alto que tenga. */
  const pick = (choice: string, effort: string) => {
    const [provider, id] = choice.split(":");
    const levels = find(provider, id)?.esfuerzos || ["medium"];
    const e = levels.includes(effort) ? effort : levels[levels.length - 1];
    return { provider: provider as AgentRoleConfig["provider"], model: provider === "agy" ? `${id}-${e}` : id, effort: e };
  };

  const changePrimary = (key: string, choice: string, effort: string) => setRole(key, pick(choice, effort));
  const changeFallback = (key: string, choice: string) => {
    if (!choice) return setRole(key, { fallback_provider: "", fallback_model: "" });
    const f = pick(choice, "medium");
    setRole(key, { fallback_provider: f.provider, fallback_model: f.model });
  };

  const restore = () => {
    if (!config) return;
    setConfig({ ...config, roles: Object.fromEntries(recommended.map((r) => [r.id, r])) });
    setDirty(true);
  };

  const options = (r: AgentRoleConfig) => (
    <>
      <optgroup label="Claude (tu suscripción)">
        {catalogs.claude_code.map((m) => (
          <option key={m.id} value={`claude_code:${m.id}`}>
            {m.label}
          </option>
        ))}
      </optgroup>
      {r.necesita !== "archivos" && (
        <optgroup label="Gemini (tu cuenta de Google)">
          {catalogs.agy.map((m) => (
            <option key={m.id} value={`agy:${m.id}`}>
              {m.label}
            </option>
          ))}
        </optgroup>
      )}
    </>
  );

  const save = async () => {
    if (!config) return;
    try {
      await api.saveAgents(config);
      setDirty(false);
      onNotify("Modelos guardados: se usan desde la próxima llamada de cada agente");
    } catch (e) {
      onNotify(`No se guardó: ${(e as Error).message}`);
    }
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
              title: "Claude (suscripción)",
              color: "border-violet-400/35",
              badge: "text-violet-300 bg-violet-500/15",
              defaultModel: "haiku",
            },
            {
              key: "agy" as const,
              title: "Gemini (Antigravity)",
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
            <span>Si un modelo llega a su límite, usar el de respaldo</span>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={restore}
            className="px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-medium flex items-center gap-1"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-300" /> Volver a lo recomendado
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
            <Save className="w-3.5 h-3.5" /> Guardar cambios
          </button>
        </div>
      </div>

      {/* Agentes */}
      <div className="glass-card rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs block md:table">
            <thead className="hidden md:table-header-group bg-white/5 text-zinc-400 uppercase font-mono">
              <tr>
                <th className="px-4 py-3">Agente</th>
                <th className="px-3 py-3">Modelo</th>
                <th className="px-3 py-3">Esfuerzo</th>
                <th className="px-3 py-3">Respaldo</th>
              </tr>
            </thead>
            <tbody className="block md:table-row-group divide-y divide-white/5">
              {Object.entries(config.roles).map(([key, r]) => {
                const gemini = r.provider === "agy";
                const current = `${r.provider}:${family(r.provider, r.model)}`;
                const known = find(r.provider, r.model);
                const fallback = r.fallback_provider ? `${r.fallback_provider}:${family(r.fallback_provider, r.fallback_model)}` : "";
                const knownFallback = !fallback || find(r.fallback_provider, r.fallback_model);
                return (
                  <tr key={key} className="grid grid-cols-2 gap-x-3 gap-y-2 p-4 md:table-row md:p-0 hover:bg-white/[0.02]">
                    <td className="col-span-2 md:px-4 md:py-3">
                      <div className="font-semibold text-white flex items-center gap-1.5">
                        <Cpu className="w-3.5 h-3.5 text-zinc-500" /> {r.label}
                      </div>
                      <div className="text-[11px] text-zinc-400">
                        {r.team} · {r.description}
                      </div>
                      {r.necesita && <div className="text-[11px] text-zinc-500">{NEEDS[r.necesita]}</div>}
                    </td>
                    <td className="col-span-2 md:px-3 md:py-3">
                      <select
                        aria-label={`Modelo de ${r.label}`}
                        value={current}
                        onChange={(e) => changePrimary(key, e.target.value, r.effort)}
                        className={`w-full md:w-auto rounded-lg px-2.5 py-1.5 border bg-black/50 ${
                          gemini ? "border-emerald-500/40 text-emerald-300" : "border-violet-500/40 text-violet-300"
                        }`}
                      >
                        {!known && <option value={current}>{r.model} (ya no está en la lista)</option>}
                        {options(r)}
                      </select>
                    </td>
                    <td className="min-w-0 md:px-3 md:py-3">
                      <div className="md:hidden text-[11px] text-zinc-500 mb-1">Esfuerzo</div>
                      <select
                        aria-label={`Esfuerzo de ${r.label}`}
                        value={r.effort}
                        onChange={(e) => changePrimary(key, current, e.target.value)}
                        className="w-full md:w-auto rounded-lg px-2 py-1.5 border border-white/10 bg-black/50 text-zinc-300"
                      >
                        {(known?.esfuerzos || [r.effort]).map((e) => (
                          <option key={e} value={e}>
                            {EFFORTS[e] || e}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="min-w-0 md:px-3 md:py-3">
                      <div className="md:hidden text-[11px] text-zinc-500 mb-1">Respaldo</div>
                      <select
                        aria-label={`Respaldo de ${r.label}`}
                        value={fallback}
                        onChange={(e) => changeFallback(key, e.target.value)}
                        className="w-full md:w-auto rounded-lg px-2 py-1.5 border border-white/10 bg-black/50 text-zinc-400"
                      >
                        <option value="">Ninguno</option>
                        {!knownFallback && <option value={fallback}>{r.fallback_model} (ya no está en la lista)</option>}
                        {options(r)}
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
