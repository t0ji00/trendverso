import React, { useEffect, useState, useRef } from "react";
import { Calendar, Check, Edit3, Film, Lock, RefreshCw, RotateCcw, Upload } from "lucide-react";
import { api } from "../api";
import type { RunSummary } from "../types";

interface Props {
  onNotify: (msg: string) => void;
  onScheduleRun?: (r: RunSummary) => void;
}

export const RunsView: React.FC<Props> = ({ onNotify, onScheduleRun }) => {
  const [source, setSource] = useState<"all" | "local" | "archive">("all");
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [selected, setSelected] = useState<RunSummary | null>(null);
  const [detail, setDetail] = useState<any>(null);
  const [editingLine, setEditingLine] = useState<{ sc: number; ln: number; text: string; say: string } | null>(null);
  const [veoFile, setVeoFile] = useState<File | null>(null);
  const [veoToma, setVeoToma] = useState(1);
  const [veoPrueba, setVeoPrueba] = useState(true);
  const [redoing, setRedoing] = useState(false);
  const panel = useRef<HTMLDivElement>(null);

  const loadRuns = async (src = source) => {
    const res = await api.runs(src);
    setRuns(res.items);
    if (res.items.length > 0 && !selected) {
      selectRun(res.items[0]);
    }
  };

  const selectRun = async (r: RunSummary) => {
    setSelected(r);
    setDetail(null);
    const d = await api.runDetail(r.source, r.run);
    setDetail(d);
  };

  useEffect(() => {
    loadRuns(source).catch((e) => onNotify(`Error: ${e.message}`));
  }, [source]);

  const saveLine = async () => {
    if (!selected || !editingLine || selected.readonly) return;
    const res = await api.patchLine(selected.run, {
      scene_index: editingLine.sc,
      line_index: editingLine.ln,
      text: editingLine.text,
      say: editingLine.say,
      action: "save_only",
    });
    setDetail((prev: any) => ({ ...prev, story: res.story }));
    setEditingLine(null);
    onNotify(res.detail);
  };

  const uploadVeo = async () => {
    if (!selected || !veoFile || selected.readonly) return;
    const res = await api.uploadVeoClip(selected.run, veoFile, veoToma, veoPrueba);
    setVeoFile(null);
    onNotify("Clip de Veo montado y enviado a cola de re-render");
    console.log(res.output);
  };

  const approve = async () => {
    if (!selected || selected.readonly) return;
    await api.approveRun(selected.run, {
      platform: selected.platform === "multi" ? "youtube" : selected.platform,
      date: new Date().toISOString().slice(0, 10),
      time: "08:00",
      notes: "Aprobado desde Trendverso Studio",
    });
    onNotify("Video aprobado y agregado al calendario");
  };

  const redoFull = async () => {
    if (!selected) return;
    if (
      !window.confirm(
        `¿Rehacer el video completo desde cero (Investigador → Productor → Guionista → Editor → Miniatura)?\n\n"${selected.title}"\n\nEl video original no se borra.`
      )
    ) {
      return;
    }
    setRedoing(true);
    try {
      const res = await api.redoFullRun(selected.source, selected.run, true);
      onNotify(res.detail);
    } catch (e: any) {
      onNotify(`Error rehaciendo video: ${e.message || e}`);
    } finally {
      setRedoing(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          {[
            { id: "all", label: "Todos" },
            { id: "local", label: "Nuevos (trendverso)" },
            { id: "archive", label: "Archivo (solo lectura)" },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => {
                setSelected(null);
                setSource(f.id as any);
              }}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border ${
                source === f.id
                  ? "bg-violet-500/20 border-violet-400/40 text-violet-200"
                  : "bg-white/5 border-white/10 text-zinc-400"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <button onClick={() => loadRuns(source)} className="text-xs text-zinc-400 hover:text-white flex items-center gap-1">
          <RefreshCw className="w-3.5 h-3.5" /> Recargar
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Lista izquierda */}
        <div className="glass-card rounded-2xl p-3 space-y-2 max-h-[45vh] lg:max-h-[75vh] overflow-y-auto">
          {runs.map((r) => {
            const active = selected?.run === r.run && selected?.source === r.source;
            return (
              <button
                key={`${r.source}-${r.run}`}
                onClick={() => {
                  selectRun(r);
                  // En el teléfono el detalle queda debajo de la lista
                  if (window.innerWidth < 1024) panel.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                }}
                className={`w-full text-left p-3 rounded-xl border transition ${
                  active ? "bg-violet-500/15 border-violet-400/40" : "bg-black/30 border-white/5 hover:border-white/15"
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-[11px] font-mono">
                  <span className={r.readonly ? "text-zinc-400 flex items-center gap-1" : "text-emerald-300"}>
                    {r.readonly && <Lock className="w-3 h-3" />}
                    {r.source === "archive" ? "ARCHIVO" : "NUEVO"} · {r.platform}
                  </span>
                  <span className="text-zinc-500">{r.date}</span>
                </div>
                <div className="font-semibold text-sm text-white mt-1 line-clamp-2">{r.title}</div>
                <div className="flex items-center gap-2 mt-1.5 text-[11px] font-mono text-zinc-400">
                  {r.has_video && <span className="text-emerald-400">MP4</span>}
                  {r.score != null && <span>Nota: {r.score}/10</span>}
                </div>
              </button>
            );
          })}
          {runs.length === 0 && <div className="text-center py-10 text-sm text-zinc-500">Sin ejecuciones encontradas.</div>}
        </div>

        {/* Inspector derecho */}
        <div ref={panel} className="lg:col-span-2 glass-card rounded-2xl p-4 md:p-5 space-y-5 min-w-0 scroll-mt-28 lg:max-h-[75vh] lg:overflow-y-auto">
          {!selected ? (
            <div className="text-center py-20 text-zinc-500 text-sm">Selecciona un video de la lista para revisarlo.</div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/10 pb-4">
                <div>
                  <div className="flex items-center gap-2 text-xs font-mono">
                    {selected.readonly ? (
                      <span className="px-2 py-0.5 rounded bg-zinc-700/60 text-zinc-300 flex items-center gap-1">
                        <Lock className="w-3 h-3" /> Solo lectura (archivo)
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300">Editable (Trendverso)</span>
                    )}
                    <span className="text-zinc-400">{selected.run}</span>
                  </div>
                  <h3 className="text-xl font-bold mt-1">{selected.title}</h3>
                </div>
                <div className="flex flex-wrap gap-2">
                  {onScheduleRun && (
                    <button
                      onClick={() => onScheduleRun(selected)}
                      className="px-3.5 py-1.5 rounded-xl bg-gradient-to-r from-violet-600 to-orange-500 text-white text-xs font-bold flex items-center gap-1.5 hover:brightness-110"
                    >
                      <Calendar className="w-3.5 h-3.5" /> Programar en YouTube / Meta
                    </button>
                  )}
                  <button
                    disabled={redoing}
                    onClick={redoFull}
                    className="px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-400/35 text-amber-200 text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
                  >
                    <RotateCcw className={`w-3.5 h-3.5 ${redoing ? "animate-spin" : ""}`} />{" "}
                    {redoing ? "Iniciando..." : "Rehacer video completo"}
                  </button>
                  {!selected.readonly && (
                    <>
                      <button
                        onClick={() => api.enqueueRehacer(selected.run).then(() => onNotify("Encolado en rehacer"))}
                        className="px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold"
                      >
                        Rehacer desde Editor
                      </button>
                      <button
                        onClick={() => api.enqueueRerender(selected.run).then(() => onNotify("Encolado en re-render"))}
                        className="px-3 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold"
                      >
                        Re-renderizar
                      </button>
                      <button
                        onClick={approve}
                        className="px-3.5 py-1.5 rounded-xl bg-emerald-500/25 hover:bg-emerald-500/35 border border-emerald-400/40 text-emerald-200 text-xs font-bold flex items-center gap-1"
                      >
                        <Check className="w-3.5 h-3.5" /> Aprobar → Calendario
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Video Player & Evaluacion */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-black/60 rounded-2xl border border-white/10 overflow-hidden flex items-center justify-center min-h-[260px]">
                  {selected.video ? (
                    <video key={selected.video} src={selected.video} controls playsInline preload="metadata" className="max-h-[420px] w-full object-contain" />
                  ) : (
                    <div className="text-zinc-500 text-xs flex flex-col items-center gap-2">
                      <Film className="w-8 h-8" /> Sin video MP4 aún
                    </div>
                  )}
                </div>

                <div className="space-y-3">
                  {detail?.evaluacion && (
                    <div className="bg-black/40 border border-white/10 rounded-xl p-3 text-xs space-y-1.5">
                      <div className="font-semibold text-white">Evaluación: {detail.evaluacion.nota ?? "?"}/10</div>
                      <p className="text-zinc-300">{detail.evaluacion.resumen}</p>
                    </div>
                  )}
                  {selected.minis.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-xs font-semibold text-zinc-400">Miniaturas</div>
                      <div className="grid grid-cols-2 gap-2">
                        {selected.minis.map((m) => (
                          <img key={m} src={m} alt="Miniatura" className="rounded-xl border border-white/10 object-cover max-h-32 w-full" />
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Guion y Parches */}
              {detail?.story?.scenes && (
                <div className="space-y-2">
                  <div className="text-sm font-semibold">Guion y corrección por línea</div>
                  <div className="space-y-2">
                    {detail.story.scenes.map((sc: any) => (
                      <div key={sc.index} className="bg-black/35 border border-white/10 rounded-xl p-3 space-y-1.5">
                        <div className="text-xs font-mono text-violet-300">
                          Escena {sc.index} {sc.on_screen_text ? `· "${sc.on_screen_text}"` : ""}
                        </div>
                        {(sc.lines || []).map((ln: any, idx: number) => (
                          <div key={idx} className="flex items-start justify-between gap-2 text-xs text-zinc-200">
                            <div>
                              <span className="text-zinc-500 font-mono mr-1.5">[{sc.index}.{idx}]</span>
                              {ln.text}
                            </div>
                            {!selected.readonly && (
                              <button
                                onClick={() =>
                                  setEditingLine({ sc: sc.index, ln: idx, text: ln.text || "", say: ln.say || ln.text || "" })
                                }
                                className="text-zinc-400 hover:text-white shrink-0"
                                title="Editar frase"
                              >
                                <Edit3 className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Modal inline edición de línea */}
              {editingLine && (
                <div className="bg-violet-950/40 border border-violet-400/40 rounded-2xl p-4 space-y-3">
                  <div className="text-xs font-semibold text-violet-200">
                    Editando escena {editingLine.sc}, línea {editingLine.ln}
                  </div>
                  <input
                    value={editingLine.text}
                    onChange={(e) => setEditingLine({ ...editingLine, text: e.target.value })}
                    className="w-full bg-black/60 border border-white/15 rounded-xl px-3 py-2 text-sm"
                    placeholder="Texto en pantalla"
                  />
                  <input
                    value={editingLine.say}
                    onChange={(e) => setEditingLine({ ...editingLine, say: e.target.value })}
                    className="w-full bg-black/60 border border-white/15 rounded-xl px-3 py-2 text-sm font-mono"
                    placeholder="Cómo se pronuncia (say)"
                  />
                  <div className="flex gap-2">
                    <button onClick={saveLine} className="px-3.5 py-1.5 rounded-xl bg-violet-600 text-xs font-bold">
                      Guardar en story.json
                    </button>
                    <button
                      onClick={() => setEditingLine(null)}
                      className="px-3.5 py-1.5 rounded-xl bg-white/10 text-xs font-medium"
                    >
                      Cancelar
                    </button>
                  </div>
                </div>
              )}

              {/* Veo Clip Uploader (solo runs locales) */}
              {!selected.readonly && (
                <div className="bg-black/40 border border-white/10 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="text-xs">
                    <div className="font-semibold text-white">Reemplazar toma 3D con clip de Veo</div>
                    <div className="text-zinc-400">Sube un .mp4 de Gemini/Flow para montarlo sobre toma3d_N</div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <input
                      type="file"
                      accept="video/mp4"
                      onChange={(e) => setVeoFile(e.target.files?.[0] || null)}
                      className="text-xs text-zinc-300"
                    />
                    <input
                      type="number"
                      min={1}
                      max={4}
                      value={veoToma}
                      onChange={(e) => setVeoToma(Number(e.target.value))}
                      className="w-16 bg-black/60 border border-white/15 rounded-lg px-2 py-1"
                    />
                    <label className="flex items-center gap-1">
                      <input type="checkbox" checked={veoPrueba} onChange={(e) => setVeoPrueba(e.target.checked)} />
                      Prueba
                    </label>
                    <button
                      disabled={!veoFile}
                      onClick={uploadVeo}
                      className="px-3 py-1.5 rounded-xl bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 font-semibold flex items-center gap-1 disabled:opacity-40"
                    >
                      <Upload className="w-3.5 h-3.5" /> Montar Veo
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
