import React, { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, Dices, Lightbulb, Mic, MicOff, Pause, Play, Plus, Sparkles, Trash2, X } from "lucide-react";
import { api, type Voz } from "../api";
import { ELIGE_VOZ, VOCES, VozSelector } from "./VozSelector";
import type { Idea, QueueData, QueueItem } from "../types";

type Carpeta = "temas" | "rehacer" | "rerender" | "esperando";
const SIN_VOZ = ["satisfactorio", "construcciones"];

interface Props {
  onNotify: (msg: string) => void;
}

export const QueueView: React.FC<Props> = ({ onNotify }) => {
  const [queue, setQueue] = useState<QueueData | null>(null);
  const [tab, setTab] = useState<Carpeta>("temas");
  const [platform, setPlatform] = useState("facebook");
  const [title, setTitle] = useState("");
  const [prompt, setPrompt] = useState("");
  const [animation, setAnimation] = useState("");
  const [cierre, setCierre] = useState("");
  const [voiceMode, setVoiceMode] = useState("default");
  const [voz, setVoz] = useState<Voz>("con");
  const [rolling, setRolling] = useState(false);
  const [nicheHint, setNicheHint] = useState("");
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [inspiracion, setInspiracion] = useState("");
  const [thinking, setThinking] = useState(false);
  const eligeVoz = ELIGE_VOZ.includes(platform);
  const vozActual: Voz = eligeVoz ? voz : "con";
  // Primero las ideas pensadas para lo que está elegido
  const ideasEnOrden = [...ideas].sort((a, b) => Number(b.sin_voz === (vozActual === "sin")) - Number(a.sin_voz === (vozActual === "sin")));
  const platRef = useRef(platform);
  platRef.current = platform;

  const load = async () => {
    try {
      setQueue(await api.queue());
    } catch (e: any) {
      onNotify(`Error cargando cola: ${e.message}`);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const loadIdeas = async (plat: string) => {
    try {
      const res = await api.ideas(plat);
      if (platRef.current === plat) setIdeas(res.ideas);
    } catch {
      if (platRef.current === plat) setIdeas([]);
    }
  };

  useEffect(() => {
    setIdeas([]);
    loadIdeas(platform);
  }, [platform]);

  const handleGenerate = async () => {
    const plat = platform;
    setThinking(true);
    try {
      const res = await api.generateIdeas(plat, inspiracion);
      await loadIdeas(plat);
      onNotify(
        `${res.ideas.length} ideas nuevas${res.repetidas ? ` (${res.repetidas} descartadas por repetidas)` : ""}`
      );
    } catch (err: any) {
      onNotify(`Error generando ideas: ${err.message}`);
    } finally {
      setThinking(false);
    }
  };

  const editIdea = (i: Idea) => {
    setTitle(i.title);
    setPrompt(i.prompt);
    setCierre(i.cierre);
    setVoiceMode(i.voice_mode || "default");
    setVoz(i.sin_voz ? "sin" : "con");
    onNotify("Idea cargada en el formulario");
  };

  const enqueueIdea = async (i: Idea, conVoz: Voz) => {
    try {
      const res = await api.addTopic({
        platform: i.platform,
        title: i.title,
        prompt: i.prompt,
        animation,
        cierre: i.cierre,
        voice_mode: i.voice_mode || "default",
        voz: conVoz,
      });
      setQueue(res.queue);
      setIdeas((prev) => prev.filter((x) => x.id !== i.id));
      onNotify(`Idea encolada ${conVoz} voz: ${i.title}`);
    } catch (err: any) {
      onNotify(`Error: ${err.message}`);
    }
  };

  const discardIdea = async (i: Idea) => {
    try {
      await api.discardIdea(i.platform, i.id);
      setIdeas((prev) => prev.filter((x) => x.id !== i.id));
    } catch (err: any) {
      onNotify(`Error: ${err.message}`);
    }
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    try {
      const res = await api.addTopic({ platform, title, prompt, animation, cierre, voice_mode: voiceMode, voz: vozActual });
      setQueue(res.queue);
      setTitle("");
      setPrompt("");
      setCierre("");
      loadIdeas(platform);
      onNotify(res.queue.esperando.some((x) => x.name === res.name) ? "Tema guardado: entra solo a la cola cuando haya canal conectado y las islas estén aprobadas" : `Tema encolado: ${res.name}`);
    } catch (err: any) {
      onNotify(`Error: ${err.message}`);
    }
  };

  const handleRollRandom = async () => {
    setRolling(true);
    try {
      const res = await api.randomTopic(platform, title, vozActual);
      setTitle(res.title);
      setPrompt(res.prompt || "");
      setCierre(res.cierre || "");
      setVoiceMode(res.voice_mode || "default");
      setNicheHint(`${res.niche} · ${res.available_count}/${res.pool_size} sin usar`);
      onNotify(`Tema random cargado (${res.niche})`);
    } catch (err: any) {
      onNotify(`Error generando tema random: ${err.message}`);
    } finally {
      setRolling(false);
    }
  };

  const handleEnqueueRandomDirect = async () => {
    setRolling(true);
    try {
      const picked = await api.randomTopic(platform, title, vozActual);
      const res = await api.addTopic({
        platform,
        title: picked.title,
        prompt: picked.prompt || "",
        animation,
        cierre: picked.cierre || "",
        voice_mode: picked.voice_mode || voiceMode,
        voz: vozActual,
      });
      setQueue(res.queue);
      setNicheHint(`${picked.niche} · ${picked.available_count}/${picked.pool_size} sin usar`);
      loadIdeas(platform);
      onNotify(`Tema random encolado: ${picked.title}`);
    } catch (err: any) {
      onNotify(`Error encolando tema random: ${err.message}`);
    } finally {
      setRolling(false);
    }
  };

  const move = async (idx: number, dir: -1 | 1) => {
    if (!queue) return;
    const list = [...queue.temas];
    const target = idx + dir;
    if (target < 0 || target >= list.length) return;
    [list[idx], list[target]] = [list[target], list[idx]];
    const res = await api.reorderTopics(list.map((x) => x.name));
    setQueue(res.queue);
  };

  const cambiarVoz = async (item: QueueItem) => {
    try {
      const res = await api.setTopicVoice(item.name, !item.sin_voz);
      setQueue(res.queue);
      onNotify(item.sin_voz ? "Este tema ahora va con voz" : "Este tema ahora va sin voz");
    } catch (err: any) {
      onNotify(`Error: ${err.message}`);
      load();
    }
  };

  const remove = async (name: string, folder: Carpeta) => {
    const res = await api.deleteTopic(name, folder);
    setQueue(res.queue);
    onNotify(`Eliminado ${name}`);
  };

  const togglePause = async () => {
    if (!queue) return;
    await api.pausePipeline(!queue.paused);
    await load();
    onNotify(queue.paused ? "Cola reanudada" : "Cola en pausa");
  };

  const currentList = queue ? queue[tab] : [];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <form onSubmit={handleAdd} className="glass-card rounded-2xl p-5 space-y-4 h-fit">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-bold">Nuevo tema en cola</h3>
          <button
            type="button"
            onClick={togglePause}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-1.5 border ${
              queue?.paused
                ? "bg-amber-500/20 border-amber-400/40 text-amber-200"
                : "bg-white/5 border-white/10 text-zinc-300"
            }`}
          >
            {queue?.paused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {queue?.paused ? "Reanudar cola" : "Pausar cola"}
          </button>
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">Marca / Nicho</label>
          <select
            value={platform}
            onChange={(e) => {
              setPlatform(e.target.value);
              setNicheHint("");
            }}
            className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
          >
            <option value="facebook">Finanzas (Pro + Cotidianas · 60-70s)</option>
            <option value="youtube">Cine (con voz: 2 partes)</option>
            <option value="instagram">Comics y anime · análisis con enseñanza (60-70s)</option>
            <option value="satisfactorio">My Marble World · canicas, en inglés, sin voz (70-78s)</option>
            <option value="construcciones">My Marble World · 10 islas que se construyen solas, en inglés, sin voz (65-80s)</option>
            <option value="tiktok">TikTok (Resumen / Tendencia)</option>
          </select>
          {eligeVoz && (
            <div className="mt-3">
              <VozSelector value={voz} onChange={setVoz} name="voz-cola" />
            </div>
          )}
          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={rolling}
              onClick={handleRollRandom}
              className="px-3 py-1.5 rounded-xl bg-violet-500/20 hover:bg-violet-500/30 border border-violet-400/40 text-violet-200 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
            >
              <Dices className="w-3.5 h-3.5" /> {rolling ? "Eligiendo..." : "Tema random"}
            </button>
            <button
              type="button"
              disabled={rolling}
              onClick={handleEnqueueRandomDirect}
              className="px-3 py-1.5 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/40 text-emerald-200 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5" /> Encolar random
            </button>
            {nicheHint && <span className="text-[11px] font-mono text-zinc-400">{nicheHint}</span>}
          </div>
          {platform !== "tiktok" && !SIN_VOZ.includes(platform) && (
            <div className="mt-3 rounded-xl border border-amber-400/25 bg-amber-500/5 p-3 space-y-2.5">
              <input
                value={inspiracion}
                onChange={(e) => setInspiracion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    if (!thinking) handleGenerate();
                  }
                }}
                placeholder="¿Por dónde van las ideas? (opcional)"
                aria-label="Dirección para las ideas (opcional)"
                className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-xs"
              />
              <button
                type="button"
                disabled={thinking}
                onClick={handleGenerate}
                className="w-full px-3 py-2 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/40 text-amber-100 text-xs font-semibold flex items-center justify-center gap-1.5 disabled:opacity-60"
              >
                <Lightbulb className="w-3.5 h-3.5" />
                {thinking ? "Pensando ideas, puede tardar unos minutos..." : "Generar 8 ideas originales"}
              </button>
              {ideas.length > 0 && (
                <div className="space-y-2 max-h-[28rem] overflow-y-auto pr-1">
                  {ideasEnOrden.map((i) => (
                    <div key={i.id} className="rounded-lg border border-white/10 bg-black/40 p-2.5 space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm text-zinc-100 leading-snug break-words">{i.title}</p>
                        <button
                          type="button"
                          onClick={() => discardIdea(i)}
                          title="Descartar"
                          aria-label={`Descartar: ${i.title}`}
                          className="p-1 rounded text-zinc-500 hover:text-rose-300 shrink-0"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      {i.por_que && <p className="text-xs text-zinc-400">{i.por_que}</p>}
                      <p className="text-[11px] text-amber-200/70">
                        {[i.subtema, i.formato].filter(Boolean).join(" · ")}
                      </p>
                      {i.sin_voz && <p className="text-xs text-violet-200">Pensada para un video sin voz</p>}
                      <div className="flex flex-wrap gap-2">
                        {VOCES.map((v) => (
                          <button
                            key={v.id}
                            type="button"
                            onClick={() => enqueueIdea(i, v.id)}
                            aria-label={`Encolar ${v.nombre.toLowerCase()}: ${i.title}`}
                            className="min-h-6 [@media(pointer:coarse)]:min-h-11 px-2.5 py-1 rounded-lg bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 text-xs font-semibold flex items-center gap-1.5"
                          >
                            {v.id === "con" ? <Mic className="w-3.5 h-3.5" aria-hidden="true" /> : <MicOff className="w-3.5 h-3.5" aria-hidden="true" />}
                            Encolar {v.nombre.toLowerCase()}
                          </button>
                        ))}
                        <button
                          type="button"
                          onClick={() => editIdea(i)}
                          className="min-h-6 [@media(pointer:coarse)]:min-h-11 px-2.5 py-1 rounded-lg bg-white/5 border border-white/10 text-zinc-300 text-xs font-semibold"
                        >
                          Editar primero
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">Título o idea principal *</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Ej: Interés compuesto vs. inflación: el costo real de dejar $10,000 sin invertir"
            className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
            required
          />
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">Indicaciones extra para el Investigador</label>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            rows={3}
            placeholder="Ángulo, datos que quieres destacar o referencia viral..."
            className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
          />
        </div>

        {vozActual === "con" && <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Animación</label>
            <select
              value={animation}
              onChange={(e) => setAnimation(e.target.value)}
              className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
            >
              <option value="">Auto (Productor elige)</option>
              <option value="hf:film">hf:film (HyperFrames Cine)</option>
              <option value="hf:story">hf:story (HyperFrames Historia)</option>
              <option value="hf:motion">hf:motion (HyperFrames Motion)</option>
              <option value="hf:look">hf:look (HyperFrames Look)</option>
              <option value="hf:overlays">hf:overlays</option>
              <option value="hf:film+3d">hf:film + 3D Blender</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Ritmo de voz</label>
            <select
              value={voiceMode}
              onChange={(e) => setVoiceMode(e.target.value)}
              className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
            >
              <option value="default">Según red</option>
              <option value="normal">Narración continua</option>
            </select>
          </div>
        </div>}

        <div>
          <label className="block text-xs text-zinc-400 mb-1">Pregunta de cierre (opcional)</label>
          <input
            value={cierre}
            onChange={(e) => setCierre(e.target.value)}
            placeholder="¿Ya aplicas esta estrategia o qué cambiarías?"
            className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
          />
        </div>

        <button
          type="submit"
          className="w-full py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-emerald-500 font-semibold text-sm flex items-center justify-center gap-2 hover:brightness-110"
        >
          <Plus className="w-4 h-4" /> Agregar a la cola
        </button>
      </form>

      <div className="lg:col-span-2 glass-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-3">
          <div className="flex gap-2">
            {(["temas", "rehacer", "rerender", ...(queue?.esperando.length ? (["esperando"] as const) : [])] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold capitalize ${
                  tab === t ? "bg-violet-500/25 text-violet-200 border border-violet-400/40" : "bg-white/5 text-zinc-400"
                }`}
              >
                {t} ({queue ? queue[t].length : 0})
              </button>
            ))}
          </div>
          <button
            onClick={() => api.startPipeline("queue").then(() => onNotify("Ejecución de cola iniciada"))}
            className="px-3.5 py-1.5 rounded-xl bg-orange-500/20 border border-orange-400/40 text-orange-200 text-xs font-semibold flex items-center gap-1.5"
          >
            <Play className="w-3.5 h-3.5" /> Procesar Cola Ahora
          </button>
        </div>

        <div className="space-y-2.5">
          {tab === "esperando" && currentList.length > 0 && (
            <p className="text-sm text-amber-200">Estos temas esperan dos cosas: un canal conectado en Conexiones y tu visto bueno al nivel de las islas. No gastan ni detienen la cola, y entran solos cuando estén las dos.</p>
          )}
          {currentList.map((item, idx) => (
            <div
              key={item.name}
              className="bg-black/40 border border-white/10 rounded-xl p-3.5 flex items-start justify-between gap-4"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-white/10 text-zinc-200 uppercase">
                    {item.platform}
                  </span>
                  <span className="text-xs font-mono text-zinc-400 truncate">{item.name}</span>
                </div>
                <p className="text-sm text-zinc-200 break-words">{item.summary}</p>
                {tab === "temas" && item.elige_voz && (
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <span
                      className={`px-2 py-0.5 rounded-md text-xs font-semibold flex items-center gap-1 ${
                        item.sin_voz ? "bg-amber-500/20 text-amber-200" : "bg-violet-500/20 text-violet-200"
                      }`}
                    >
                      {item.sin_voz ? <MicOff className="w-3.5 h-3.5" aria-hidden="true" /> : <Mic className="w-3.5 h-3.5" aria-hidden="true" />}
                      {item.sin_voz ? "Sin voz" : "Con voz"}
                    </span>
                    <button
                      type="button"
                      onClick={() => cambiarVoz(item)}
                      className="min-h-6 [@media(pointer:coarse)]:min-h-11 px-2 py-0.5 rounded-md text-xs text-zinc-300 underline underline-offset-2 hover:text-white"
                    >
                      Cambiar a {item.sin_voz ? "con voz" : "sin voz"}
                    </button>
                  </div>
                )}
              </div>
              <div className="flex items-center gap-1 shrink-0">
                {tab === "temas" && (
                  <>
                    <button
                      onClick={() => move(idx, -1)}
                      className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-400 hover:text-white"
                      title="Subir prioridad"
                    >
                      <ArrowUp className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => move(idx, 1)}
                      className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-400 hover:text-white"
                      title="Bajar prioridad"
                    >
                      <ArrowDown className="w-4 h-4" />
                    </button>
                  </>
                )}
                <button
                  onClick={() => remove(item.name, tab)}
                  className="p-1.5 rounded-lg hover:bg-rose-500/20 text-zinc-400 hover:text-rose-300"
                  title="Eliminar"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
          {currentList.length === 0 && (
            <div className="text-center py-12 text-sm text-zinc-500">No hay elementos en {tab}.</div>
          )}
        </div>
      </div>
    </div>
  );
};
