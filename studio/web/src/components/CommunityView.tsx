import React, { useEffect, useRef, useState } from "react";
import { Check, ExternalLink, Lightbulb, Loader2, MessageCircle, RefreshCw, Send, Sparkles, ThumbsUp, Trophy, Undo2, X } from "lucide-react";
import { api } from "../api";
import type { Comentario, Comunidad } from "../types";

const RED: Record<string, { label: string; dot: string }> = {
  youtube: { label: "YouTube", dot: "bg-red-400" },
  facebook: { label: "Facebook", dot: "bg-blue-400" },
  instagram: { label: "Instagram", dot: "bg-pink-400" },
  tiktok: { label: "TikTok", dot: "bg-emerald-400" },
};
const TIPO: Record<string, { label: string; cls: string }> = {
  pregunta: { label: "Pregunta", cls: "bg-sky-500/15 text-sky-200" },
  opinion: { label: "Opinión", cls: "bg-white/10 text-zinc-200" },
  elogio: { label: "Elogio", cls: "bg-emerald-500/15 text-emerald-200" },
  critica: { label: "Crítica", cls: "bg-amber-500/15 text-amber-200" },
  idea: { label: "Idea", cls: "bg-violet-500/20 text-violet-200" },
  spam: { label: "Spam", cls: "bg-zinc-700/60 text-zinc-300" },
  delicado: { label: "Delicado: respóndelo tú", cls: "bg-rose-500/15 text-rose-200" },
};
const VISTAS = [
  { id: "nuevo", label: "Por responder" },
  { id: "respondido", label: "Respondidos" },
  { id: "ignorado", label: "Ignorados" },
  { id: "semana", label: "Resumen" },
  { id: "consejos", label: "Recomendaciones" },
] as const;
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const fecha = (s: string) => (s ? `${Number(s.slice(8, 10))} ${MESES[Number(s.slice(5, 7)) - 1]}, ${s.slice(11, 16)}` : "");
const num = (n: number) => n.toLocaleString("es-DO");
const mensaje = (e: any) => {
  try {
    return String(JSON.parse(e.message).detail || e.message);
  } catch {
    return String(e.message || e);
  }
};
const boton = "px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-50";
const principal = "px-3 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-xs font-bold inline-flex items-center justify-center gap-1.5 disabled:opacity-50";
const segura = (u: string) => (/^https:\/\//.test(u) ? u : undefined);

export const CommunityView: React.FC<{ onNotify: (msg: string) => void; visible: boolean; onConnect: () => void }> = ({ onNotify, visible, onConnect }) => {
  const [data, setData] = useState<Comunidad | null>(null);
  const [error, setError] = useState("");
  const [marca, setMarca] = useState("");
  const [vista, setVista] = useState<(typeof VISTAS)[number]["id"]>("nuevo");
  const [textos, setTextos] = useState<Record<string, string>>({});
  const [enviando, setEnviando] = useState("");
  const pedida = useRef(false);

  const cargar = async () => {
    try {
      const d = await api.comunidad();
      setData(d);
      setError("");
      const vieja = !d.revisado || Date.now() - new Date(`${d.revisado}:00-04:00`).getTime() > 2 * 36e5;
      if (vieja && !d.haciendo && !pedida.current) {
        pedida.current = true;
        await api.leerComunidad();
      }
    } catch (e: any) {
      setError(mensaje(e));
    }
  };

  useEffect(() => {
    if (!visible) return;
    cargar();
    const id = setInterval(() => !document.hidden && cargar(), 4000);
    return () => clearInterval(id);
  }, [visible]);

  const hacer = async (f: () => Promise<unknown>, bien = "") => {
    try {
      await f();
      if (bien) onNotify(bien);
    } catch (e: any) {
      onNotify(mensaje(e));
    }
    cargar();
  };

  const publicar = async (c: Comentario) => {
    setEnviando(c.id);
    await hacer(() => api.responderComentario(c.id, textos[c.id] ?? c.sugerencia), "Respuesta publicada.");
    setEnviando("");
  };

  const nombre = (id: string) => (data?.marcas.find((m) => m.id === id)?.nombre || id).replace("Trendversotv - ", "");
  const todos = data?.comentarios || [];
  const abierto = (c: Comentario) => c.estado === "nuevo" || c.estado === "revisar" || c.estado === "enviando";
  const deMarca = todos.filter((c) => !marca || c.marca === marca);
  const lista = deMarca.filter((c) => (vista === "nuevo" ? abierto(c) : c.estado === vista));
  const sinLeer = deMarca.filter((c) => c.estado === "nuevo" && !c.tipo);
  const consejos = (data?.recomendaciones || []).filter((x) => x.estado === "nueva" && (!marca || x.marca === marca));
  const cuentas = (data?.cuentas || []).filter((c) => !marca || c.marca === marca);
  const sinYoutube = cuentas.filter((c) => c.red === "youtube" && c.falta && !c.error).map((c) => nombre(c.marca));
  const sinMeta = cuentas.some((c) => c.red !== "youtube" && c.falta && !c.error);
  const conError = cuentas.filter((c) => c.error);
  const puede = (c: Comentario) => data?.cuentas.find((x) => x.marca === c.marca && x.red === c.red)?.responder;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Comunidad</h1>
          <p className="text-sm text-zinc-400 mt-0.5">
            {!data ? "Cargando comentarios…" : data.haciendo === "leer" ? "Leyendo los comentarios de tus cuentas…" : data.haciendo === "sugerir" ? "Claude está escribiendo sugerencias…" : data.haciendo === "recomendar" ? "Claude está analizando tus cuentas (1 a 3 minutos)…" : data.revisado ? `Leído el ${fecha(data.revisado)}` : "Todavía no se han leído."}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className={boton} disabled={!data || Boolean(data.haciendo)} onClick={() => hacer(api.leerComunidad)}>
            <RefreshCw className={`w-3.5 h-3.5 ${data?.haciendo === "leer" ? "animate-spin" : ""}`} /> Leer comentarios
          </button>
          {vista === "consejos" ? (
            <button className={principal} disabled={!data?.revisado || Boolean(data?.haciendo)} onClick={() => hacer(api.recomendarComunidad)}>
              {data?.haciendo === "recomendar" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />} {data?.recomendado ? "Actualizar recomendaciones" : "Analizar mis cuentas"}
            </button>
          ) : (
          <button className={principal} disabled={!sinLeer.length || Boolean(data?.haciendo)} onClick={() => hacer(() => api.sugerirRespuestas(sinLeer.map((c) => c.id)))}>
            {data?.haciendo === "sugerir" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />} Sugerir respuestas{sinLeer.length ? ` (${sinLeer.length})` : ""}
          </button>
          )}
        </div>
      </div>

      {(error || data?.aviso) && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{error || data?.aviso}</div>}

      <div className="flex flex-wrap items-center gap-2">
        {[{ id: "", nombre: "Todas" }, ...(data?.marcas || [])].map((m) => {
          const n = todos.filter((c) => abierto(c) && (!m.id || c.marca === m.id)).length;
          return (
            <button key={m.id} aria-pressed={marca === m.id} onClick={() => setMarca(m.id)} className={`px-3 py-1.5 rounded-full text-xs font-semibold border ${marca === m.id ? "bg-white/15 border-white/25 text-white" : "border-white/10 text-zinc-400 hover:text-white"}`}>
              {m.id ? nombre(m.id) : "Todas"}{n ? ` · ${n}` : ""}
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap gap-1 border-b border-white/10">
        {VISTAS.map((v) => (
          <button key={v.id} aria-pressed={vista === v.id} onClick={() => setVista(v.id)} className={`px-3 py-2 text-sm font-semibold border-b-2 -mb-px ${vista === v.id ? "border-violet-400 text-white" : "border-transparent text-zinc-400 hover:text-white"}`}>
            {v.label}
          </button>
        ))}
      </div>

      {(sinYoutube.length > 0 || sinMeta || conError.length > 0) && vista !== "semana" && vista !== "consejos" && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-100 space-y-1">
          {sinYoutube.length > 0 && <div><b>YouTube ({sinYoutube.join(", ")}):</b> presiona «Reconectar» en cada canal y acepta el permiso para administrar comentarios.</div>}
          {sinMeta && <div><b>Facebook e Instagram:</b> hace falta una clave de Meta nueva con permiso para leer y responder comentarios. Los pasos están en «Clave de Meta».</div>}
          {conError.map((a) => (
            <div key={a.marca + a.red}><b>{nombre(a.marca)}, {RED[a.red]?.label}:</b> {a.error}</div>
          ))}
          <button className="underline text-xs" onClick={onConnect}>Ir a Conexiones</button>
        </div>
      )}

      {vista === "semana" ? (
        <div className="space-y-6">
          {(data?.resumen || []).filter((r) => !marca || r.marca === marca).map((r) => (
            <section key={r.marca} className="space-y-3">
              <div>
                <h2 className="text-lg font-bold">{nombre(r.marca)}</h2>
                <p className="text-sm text-zinc-400">
                  Últimos 7 días: {r.videos} publicaciones · {num(r.vistas)} vistas · {num(r.likes)} me gusta · {num(r.comentarios)} comentarios
                </p>
                {r.mejor && (
                  <p className="text-sm text-amber-200 mt-1 flex items-start gap-1.5">
                    <Trophy className="w-4 h-4 shrink-0 mt-0.5" />
                    <span className="min-w-0 break-words">Lo más visto: {r.mejor.titulo} ({RED[r.mejor.red].label}, {num(r.mejor.vistas || 0)} vistas)</span>
                  </p>
                )}
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 2xl:grid-cols-3 gap-4 items-start">
                {r.cuentas.map((c) => (
                  <div key={c.red} className="glass-card rounded-2xl overflow-hidden">
                    <div className="px-4 py-3 border-b border-white/10 bg-white/[0.03] flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                      <h3 className="text-sm font-bold flex items-center gap-2 min-w-0">
                        <span className={`w-2 h-2 rounded-full shrink-0 ${RED[c.red].dot}`} /> {RED[c.red].label}
                        <span className="font-normal text-zinc-400 truncate">{c.usuario}</span>
                      </h3>
                      <span className="text-xs text-zinc-400">
                        {c.red === "tiktok" ? "Sin datos de vistas" : `${c.seguidores ? `${num(c.seguidores)} ${c.seguidores === 1 ? "seguidor" : "seguidores"} · ` : ""}lo normal: ${num(c.normal)} vistas`}
                      </span>
                    </div>
                    {c.error && <p className="px-4 pt-3 text-xs text-rose-300">{c.error}</p>}
                    <ol className="divide-y divide-white/[0.06]">
                      {c.ultimos.map((v) => (
                        <li key={v.id} className="px-4 py-2.5 grid grid-cols-[minmax(0,1fr)_auto] gap-3 items-start">
                          <div className="min-w-0">
                            {segura(v.enlace) ? (
                              <a href={segura(v.enlace)} target="_blank" rel="noreferrer" className="text-sm hover:underline line-clamp-2 break-words">{v.titulo}</a>
                            ) : (
                              <span className="text-sm line-clamp-2 break-words">{v.titulo}</span>
                            )}
                            <div className="text-xs text-zinc-500 mt-0.5">
                              {fecha(v.fecha)}
                              {v.likes !== null && ` · ${num(v.likes)} me gusta · ${num(v.comentarios || 0)} ${v.comentarios === 1 ? "comentario" : "comentarios"}`}
                            </div>
                          </div>
                          {v.vistas !== null && (
                            <div className="text-right">
                              <div className={`text-sm font-bold tabular-nums ${c.normal > 0 && v.vistas >= c.normal * 1.5 ? "text-emerald-300" : ""}`}>{num(v.vistas)}</div>
                              <div className="text-[11px] text-zinc-500">vistas</div>
                            </div>
                          )}
                        </li>
                      ))}
                    </ol>
                    {!c.ultimos.length && <p className="px-4 py-4 text-sm text-zinc-500">Todavía no ha salido ningún video en esta cuenta.</p>}
                  </div>
                ))}
              </div>
            </section>
          ))}
          <p className="text-xs text-zinc-500">«Lo normal» es la mediana de los últimos 20 videos de esa cuenta. En verde, los que la superan por mucho. Los videos de hoy todavía están sumando vistas. TikTok sale por Buffer, que no da esos datos.</p>
        </div>
      ) : vista === "consejos" ? (
        <div className="space-y-3">
          {data && !consejos.length && (
            <div className="glass-card rounded-2xl px-4 py-10 text-center text-sm text-zinc-400">
              <Lightbulb className="w-6 h-6 mx-auto mb-2 text-zinc-500" />
              {data.haciendo === "recomendar" ? "Analizando los números de cada cuenta…" : data.recomendado ? "No quedan recomendaciones pendientes aquí." : "Presiona «Analizar mis cuentas» y Claude te dirá qué repetir, qué cambiar y qué probar, con tus propios números."}
            </div>
          )}
          {data?.recomendado && <p className="text-xs text-zinc-500">Hechas el {fecha(data.recomendado)}. Son consejos: no cambian nada por su cuenta.</p>}
          {consejos.map((x) => (
            <article key={x.id} className="glass-card rounded-2xl p-4 space-y-2">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-zinc-400">
                <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-200">
                  {x.red && <span className={`w-2 h-2 rounded-full ${RED[x.red]?.dot}`} />} {nombre(x.marca)}{x.red ? ` · ${RED[x.red]?.label}` : ""}
                </span>
                <span className={`px-2 py-0.5 rounded-full font-semibold ${x.prioridad === "alta" ? "bg-violet-500/25 text-violet-100" : "bg-white/10 text-zinc-200"}`}>Prioridad {x.prioridad}</span>
                <span>{x.confianza === "alta" ? "Los datos lo respaldan" : x.confianza === "media" ? "Hay indicios" : "Pocos datos: tómalo como prueba"}</span>
              </div>
              <h3 className="text-base font-bold">{x.titulo}</h3>
              <p className="text-sm text-zinc-300"><b className="text-zinc-100">Por qué:</b> {x.por_que}</p>
              <p className="text-sm text-zinc-300"><b className="text-zinc-100">Qué hacer:</b> {x.que_hacer}</p>
              <div className="flex flex-wrap gap-2 pt-1">
                <button className={boton} onClick={() => hacer(() => api.marcarRecomendacion(x.id, "hecha"), "Marcada como hecha.")}><Check className="w-3.5 h-3.5" /> Hecha</button>
                <button className={boton} onClick={() => hacer(() => api.marcarRecomendacion(x.id, "descartada"), "Descartada: no volverá a salir.")}><X className="w-3.5 h-3.5" /> Descartar</button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {data && !lista.length && (
            <div className="glass-card rounded-2xl px-4 py-10 text-center text-sm text-zinc-400">
              <MessageCircle className="w-6 h-6 mx-auto mb-2 text-zinc-500" />
              {vista === "nuevo" ? (cuentas.some((c) => c.leer) ? "No hay comentarios por responder." : "Los comentarios aparecerán aquí cuando des los permisos de arriba.") : "Aquí no hay nada todavía."}
            </div>
          )}
          {lista.map((c) => (
            <article key={c.id} className="glass-card rounded-2xl p-4 space-y-3">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-zinc-400">
                <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-200"><span className={`w-2 h-2 rounded-full ${RED[c.red]?.dot}`} /> {nombre(c.marca)} · {RED[c.red]?.label}</span>
                <span>{fecha(c.fecha)}</span>
                {c.likes > 0 && <span className="inline-flex items-center gap-1"><ThumbsUp className="w-3 h-3" /> {c.likes}</span>}
                {c.tipo && <span className={`px-2 py-0.5 rounded-full font-semibold ${TIPO[c.tipo]?.cls || ""}`}>{TIPO[c.tipo]?.label || c.tipo}</span>}
                <a href={segura(c.enlace)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 hover:text-white min-w-0 max-w-full"><span className="truncate">{c.video}</span> <ExternalLink className="w-3 h-3 shrink-0" /></a>
              </div>
              <p className="text-sm whitespace-pre-wrap break-words"><b>{c.autor}:</b> {c.texto}</p>
              {c.estado === "respondido" && c.respuesta && <p className="text-sm text-emerald-200 border-l-2 border-emerald-500/50 pl-3 whitespace-pre-wrap break-words">{c.respuesta}</p>}
              {c.estado === "revisar" && <p className="text-xs text-amber-200">No se sabe si tu respuesta llegó. Míralo en la red antes de publicar otra vez.</p>}
              {abierto(c) && (
                <>
                  <textarea aria-label={`Respuesta para ${c.autor}`} rows={2} maxLength={1000} placeholder="Escribe la respuesta o pide una sugerencia" value={textos[c.id] ?? c.sugerencia} onChange={(e) => setTextos({ ...textos, [c.id]: e.target.value })} className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm" />
                  <div className="flex flex-wrap gap-2">
                    <button className={principal} title={puede(c) ? "" : "Falta el permiso para responder"} disabled={!puede(c) || c.estado === "enviando" || enviando === c.id || !(textos[c.id] ?? c.sugerencia).trim()} onClick={() => publicar(c)}>
                      {enviando === c.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />} Publicar respuesta
                    </button>
                    {data?.marcas.find((m) => m.id === c.marca)?.guion && (
                      <button className={boton} disabled={c.guion} onClick={() => hacer(() => api.comentarioAlGuionista(c.id), "Guardado para el guionista.")}>
                        {c.guion ? <Check className="w-3.5 h-3.5" /> : <Lightbulb className="w-3.5 h-3.5" />} {c.guion ? "En manos del guionista" : "Pasar al guionista"}
                      </button>
                    )}
                    <button className={boton} onClick={() => hacer(() => api.marcarComentario(c.id, "ignorado"))}><X className="w-3.5 h-3.5" /> Ignorar</button>
                  </div>
                  {c.idea && <p className="text-xs text-violet-200">Idea para un video: {c.idea}</p>}
                </>
              )}
              {c.estado === "ignorado" && <button className={boton} onClick={() => hacer(() => api.marcarComentario(c.id, "nuevo"))}><Undo2 className="w-3.5 h-3.5" /> Devolver a pendientes</button>}
            </article>
          ))}
        </div>
      )}
    </div>
  );
};
