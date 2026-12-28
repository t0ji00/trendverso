import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, KeyRound, Loader2, Pencil, Plus, RefreshCw, RotateCcw, X, XCircle } from "lucide-react";
import { api } from "../api";
import type { Conexiones, CuentaConectada, MarcaConectada } from "../types";

const RED: Record<string, { label: string; dot: string }> = {
  youtube: { label: "YouTube", dot: "bg-red-400" },
  facebook: { label: "Facebook", dot: "bg-blue-400" },
  instagram: { label: "Instagram", dot: "bg-pink-400" },
  tiktok: { label: "TikTok", dot: "bg-emerald-400" },
};
const ESTADO = {
  conectada: { label: "Conectada", cls: "text-emerald-300", Icon: CheckCircle2 },
  sin_revisar: { label: "Por revisar", cls: "text-zinc-300", Icon: RefreshCw },
  error: { label: "Con error", cls: "text-rose-300", Icon: XCircle },
  falta: { label: "Por agregar", cls: "text-zinc-400", Icon: Plus },
  sin_conectar: { label: "Sin conectar", cls: "text-amber-300", Icon: AlertTriangle },
};
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const fecha = (s: string) => (s.length < 10 ? "" : `${Number(s.slice(8, 10))} ${MESES[Number(s.slice(5, 7)) - 1]}${s.length >= 16 ? `, ${s.slice(11, 16)}` : ""}`);
const porVencer = (s: string) => Boolean(s) && new Date(`${s}T00:00:00`).getTime() - Date.now() < 14 * 864e5;
const mensaje = (e: any) => {
  try {
    return String(JSON.parse(e.message).detail || e.message);
  } catch {
    return String(e.message || e);
  }
};
const campo = "w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm";
const boton = "px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-50";
const principal = "px-4 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-sm font-bold inline-flex items-center justify-center gap-1.5 disabled:opacity-50";

const CUENTA: Record<string, { pide: string; ejemplo: string; ayuda: string }> = {
  youtube: { pide: "", ejemplo: "", ayuda: "Eliges el canal en la ventana de Google; no hay que escribir nada." },
  facebook: { pide: "Nombre o usuario de la página", ejemplo: "como sale en Facebook", ayuda: "Crea la página con tu misma cuenta de Facebook y escribe aquí su nombre." },
  instagram: { pide: "Usuario de Instagram", ejemplo: "sin @", ayuda: "La cuenta debe ser profesional y estar vinculada a la página de Facebook." },
  tiktok: { pide: "Usuario de TikTok", ejemplo: "sin @", ayuda: "Primero conecta la cuenta de TikTok en Buffer; después escribe aquí su usuario." },
};

type Panel = null | { tipo: "cuenta"; marca: MarcaConectada; red: string } | { tipo: "tiktok" } | { tipo: "meta" } | { tipo: "marca"; marca?: MarcaConectada };
const VACIA = { nombre: "", youtube_usuario: "", youtube: "", facebook: "", instagram: "", tiktok: "" };

export const ConnectionsView: React.FC<{ onNotify: (msg: string) => void; visible: boolean }> = ({ onNotify, visible }) => {
  const [data, setData] = useState<Conexiones | null>(null);
  const [error, setError] = useState("");
  const [panel, setPanel] = useState<Panel>(null);
  const [clave, setClave] = useState("");
  const [secreto, setSecreto] = useState("");
  const [datos, setDatos] = useState<Record<string, string>>(VACIA);
  const [ocupado, setOcupado] = useState(false);
  const [falla, setFalla] = useState("");
  const [esperando, setEsperando] = useState<Record<string, string>>({});
  const pedida = useRef(false);

  const cargar = async () => {
    try {
      const d = await api.conexiones();
      setData(d);
      setError("");
      const fechas = d.marcas.flatMap((m) => m.cuentas).filter((c) => c.estado !== "sin_conectar" && c.estado !== "falta").map((c) => c.revisada);
      const vieja = fechas.some((f) => !f || Date.now() - new Date(f).getTime() > 6 * 36e5);
      if (vieja && !d.revisando && !pedida.current) {
        pedida.current = true;
        await api.revisarConexiones();
      }
    } catch (e: any) {
      setError(mensaje(e));
    }
  };

  useEffect(() => {
    if (!visible) return;
    cargar();
    const id = setInterval(() => !document.hidden && cargar(), 5000);
    return () => clearInterval(id);
  }, [visible]);

  const marcasEsperando = Object.keys(esperando).join(",");
  useEffect(() => {
    if (!marcasEsperando) return;
    const id = setInterval(async () => {
      for (const m of marcasEsperando.split(",")) {
        try {
          const r = await api.seguirYoutube(m);
          if (r.estado === "esperando") continue;
          setEsperando((p) => Object.fromEntries(Object.entries(p).filter(([k]) => k !== m)));
          onNotify(r.estado === "conectada" ? `YouTube conectado: ${r.detalle}` : `YouTube no se conectó. ${r.detalle}`);
          if (r.estado === "conectada") await api.revisarConexiones(m, "youtube");
          cargar();
        } catch {
          // se intenta de nuevo en la próxima vuelta
        }
      }
    }, 2500);
    return () => clearInterval(id);
  }, [marcasEsperando]);

  const abrir = (p: Panel) => {
    setPanel(p);
    setClave("");
    setSecreto("");
    setFalla("");
    setDatos(p?.tipo === "marca" && p.marca ? { ...VACIA, ...p.marca.datos } : VACIA);
  };

  useEffect(() => {
    if (!panel) return;
    const cerrar = (e: KeyboardEvent) => e.key === "Escape" && abrir(null);
    window.addEventListener("keydown", cerrar);
    return () => window.removeEventListener("keydown", cerrar);
  }, [panel]);

  const conectar = async (m: MarcaConectada, c: CuentaConectada) => {
    if (c.estado === "falta" && c.red !== "youtube") return abrir({ tipo: "cuenta", marca: m, red: c.red });
    if (c.red === "tiktok") return abrir({ tipo: "tiktok" });
    if (c.red !== "youtube") return abrir({ tipo: "meta" });
    const w = window.open("", "_blank"); // se abre con el clic para que el navegador no la bloquee
    setEsperando((p) => ({ ...p, [m.id]: "" }));
    try {
      const { url } = await api.conectarYoutube(m.id);
      setEsperando((p) => ({ ...p, [m.id]: url }));
      if (w) {
        w.opener = null;
        w.location.href = url;
      }
    } catch (e: any) {
      w?.close();
      setEsperando((p) => Object.fromEntries(Object.entries(p).filter(([k]) => k !== m.id)));
      onNotify(mensaje(e));
    }
  };

  const guardar = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!panel) return;
    setOcupado(true);
    setFalla("");
    try {
      if (panel.tipo === "tiktok") onNotify((await api.conectarTiktok(clave)).detalle);
      else if (panel.tipo === "meta") {
        const { lineas, sin_comentarios } = await api.conectarMeta(clave, secreto);
        const faltan = lineas.filter((l) => l.includes("FALTA")).length;
        onNotify(faltan ? `Meta conectado. Faltan ${faltan} cuentas por autorizar.` : sin_comentarios?.length ? "Meta conectado para publicar. Todavía faltan los permisos de comentarios." : "Meta conectado: Facebook e Instagram al día.");
      } else if (panel.tipo === "cuenta") {
        const r = await api.agregarCuenta(panel.marca.id, panel.red, clave);
        cargar();
        if (!r.ok) {
          abrir({ tipo: r.falta === "tiktok" ? "tiktok" : "meta" });
          setFalla(r.falta === "tiktok" ? "La cuenta quedó guardada. Falta la clave de Buffer." : "La cuenta quedó guardada, pero la clave de Meta todavía no la ve. Genera otra clave marcando también esta página.");
          return;
        }
        onNotify(`${RED[panel.red].label} de ${panel.marca.nombre} conectado.`);
      } else {
        await api.guardarMarca(datos, panel.marca?.id || "");
        onNotify("Marca guardada.");
      }
      abrir(null);
      cargar();
    } catch (e: any) {
      setFalla(mensaje(e));
    } finally {
      setOcupado(false);
    }
  };

  const reintentar = async () => {
    try {
      const r = await api.reintentarSubidas();
      onNotify(r.ok ? "Reintentando las subidas con error. Puede tardar varios minutos." : "Ya hay un reintento en marcha.");
      cargar();
    } catch (e: any) {
      onNotify(mensaje(e));
    }
  };

  const todas = data?.marcas.flatMap((m) => m.cuentas).filter((c) => c.estado !== "falta") || [];
  const fallidos = todas.reduce((n, c) => n + c.fallidos, 0);
  const bien = todas.filter((c) => c.estado === "conectada").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold">Conexiones</h1>
          <p className="text-sm text-zinc-400 mt-0.5">{data ? `${bien} de ${todas.length} cuentas conectadas y revisadas` : "Cargando cuentas…"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {fallidos > 0 && (
            <button className={boton} disabled={data?.reintentando} onClick={reintentar}>
              <RotateCcw className={`w-3.5 h-3.5 ${data?.reintentando ? "animate-spin" : ""}`} />
              {data?.reintentando ? "Reintentando…" : `Reintentar ${fallidos} ${fallidos === 1 ? "subida" : "subidas"}`}
            </button>
          )}
          <button className={boton} disabled={data?.revisando} onClick={() => api.revisarConexiones().then(cargar).catch((e) => onNotify(mensaje(e)))}>
            <RefreshCw className={`w-3.5 h-3.5 ${data?.revisando ? "animate-spin" : ""}`} /> {data?.revisando ? "Revisando…" : "Revisar todas"}
          </button>
          <button className={boton} onClick={() => abrir({ tipo: "meta" })}>
            <KeyRound className="w-3.5 h-3.5" /> Clave de Meta
          </button>
          <button className={boton} onClick={() => abrir({ tipo: "tiktok" })}>
            <KeyRound className="w-3.5 h-3.5" /> Clave de Buffer
          </button>
          <button className={boton} onClick={() => abrir({ tipo: "marca" })}>
            <Plus className="w-3.5 h-3.5" /> Nueva marca
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">No pude leer las cuentas: {error}</div>}

      {data?.marcas.map((m) => (
        <section key={m.id} className="glass-card rounded-2xl overflow-hidden">
          <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-white/10 bg-white/[0.03]">
            <h2 className="text-base font-bold">{m.nombre}</h2>
            <button className="p-2 rounded-lg text-zinc-400 hover:text-white hover:bg-white/10" title={`Editar ${m.nombre}`} aria-label={`Editar ${m.nombre}`} onClick={() => abrir({ tipo: "marca", marca: m })}>
              <Pencil className="w-4 h-4" />
            </button>
          </div>
          {m.cuentas.length > 0 && m.cuentas.every((c) => c.estado === "falta") && (
            <p className="px-4 py-3 text-sm text-zinc-400 border-b border-white/[0.06]">Cuando crees el canal, agrega aquí sus cuentas. Con la primera conectada, sus temas entran solos a la cola.</p>
          )}
          {m.cuentas.map((c) => {
            const st = ESTADO[c.estado];
            const espera = m.id in esperando && c.red === "youtube";
            const aviso = c.estado === "error" ? c.detalle : c.error;
            return (
              <div key={c.red} className="grid grid-cols-1 md:grid-cols-[210px_150px_minmax(0,1fr)_auto] gap-x-4 gap-y-2 items-center px-4 py-3 border-b border-white/[0.06] last:border-b-0">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-sm font-semibold">
                    <span className={`w-2 h-2 rounded-full shrink-0 ${RED[c.red].dot}`} /> {RED[c.red].label}
                  </div>
                  {c.enlace ? (
                    <a href={c.enlace} target="_blank" rel="noreferrer" className="text-xs text-zinc-400 hover:text-white inline-flex items-center gap-1 max-w-full">
                      <span className="truncate">{c.usuario}</span> <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                  ) : (
                    <span className="text-xs text-zinc-400">{c.usuario}</span>
                  )}
                </div>
                <div>
                  <div className={`flex items-center gap-1.5 text-sm font-semibold ${st.cls}`}>
                    <st.Icon className="w-4 h-4" /> {st.label}
                  </div>
                  {c.vence && <div className={`text-xs ${porVencer(c.vence) ? "text-amber-300" : "text-zinc-500"}`}>{porVencer(c.vence) ? "Por vencer: " : "Vence "}{fecha(c.vence)}</div>}
                </div>
                <div className="min-w-0 text-xs space-y-1">
                  {c.ultimo && <div className="truncate text-zinc-300" title={c.ultimo.titulo}><span className="text-zinc-500">Último, {fecha(c.ultimo.fecha)}:</span> {c.ultimo.titulo}</div>}
                  {c.proximo && <div className="truncate text-zinc-300" title={c.proximo.titulo}><span className="text-zinc-500">Próximo, {fecha(c.proximo.fecha)}:</span> {c.proximo.titulo}{c.programados > 1 ? ` (y ${c.programados - 1} más)` : ""}</div>}
                  {!c.ultimo && !c.proximo && <div className="text-zinc-500">{c.estado === "falta" ? CUENTA[c.red].ayuda : "Todavía no hay videos en esta cuenta."}</div>}
                  {aviso && <div className="text-rose-300">{c.fallidos > 0 && c.estado !== "error" ? `${c.fallidos} sin subir. ` : ""}{aviso}</div>}
                  {espera && (
                    <div className="text-amber-200">
                      Elige la cuenta y el canal de {m.nombre} en la ventana de Google.{" "}
                      {esperando[m.id] && <a className="underline" href={esperando[m.id]} target="_blank" rel="noreferrer">Abrir otra vez</a>}
                    </div>
                  )}
                </div>
                <button className={boton} onClick={() => conectar(m, c)}>
                  {espera && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  {c.estado === "falta" ? (c.red === "youtube" ? "Conectar" : "Agregar") : c.estado === "sin_conectar" ? "Conectar" : "Reconectar"}
                </button>
              </div>
            );
          })}
        </section>
      ))}

      {panel && (
        <div className="fixed inset-0 z-40 bg-black/70 flex items-center justify-center p-4" onMouseDown={(e) => e.target === e.currentTarget && abrir(null)}>
          <form onSubmit={guardar} role="dialog" aria-modal="true" className="w-full max-w-lg max-h-[90vh] overflow-y-auto rounded-2xl border border-white/15 bg-[#101018] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold">
                {panel.tipo === "cuenta" ? `${RED[panel.red].label} de ${panel.marca.nombre}` : panel.tipo === "tiktok" ? "Clave de Buffer (TikTok)" : panel.tipo === "meta" ? "Clave de Meta (Facebook e Instagram)" : panel.marca ? `Editar ${panel.marca.nombre}` : "Nueva marca"}
              </h2>
              <button type="button" aria-label="Cerrar" className="p-2 rounded-lg hover:bg-white/10" onClick={() => abrir(null)}>
                <X className="w-4 h-4" />
              </button>
            </div>

            {panel.tipo === "cuenta" && (
              <>
                <p className="text-sm text-zinc-300">
                  {CUENTA[panel.red].ayuda}{" "}
                  {panel.red === "tiktok" && <a className="underline" href="https://publish.buffer.com/channels" target="_blank" rel="noreferrer">Abrir Buffer</a>}
                </p>
                <label className="block text-xs text-zinc-400 space-y-1">
                  <span>{CUENTA[panel.red].pide}</span>
                  <input autoFocus required placeholder={CUENTA[panel.red].ejemplo} value={clave} onChange={(e) => setClave(e.target.value)} className={`${campo} text-white`} />
                </label>
              </>
            )}

            {panel.tipo === "tiktok" && (
              <>
                <ol className="list-decimal pl-5 space-y-1 text-sm text-zinc-300">
                  <li>En <a className="underline" href="https://publish.buffer.com/channels" target="_blank" rel="noreferrer">Buffer</a>, conecta la cuenta de TikTok.</li>
                  <li>Crea la clave con «+ New Key» en <a className="underline" href="https://publish.buffer.com/settings/api" target="_blank" rel="noreferrer">Settings, API</a>.</li>
                  <li>Pégala aquí. La pruebo antes de guardarla.</li>
                </ol>
                <input autoFocus required type="password" autoComplete="off" aria-label="Clave de Buffer" placeholder="Clave de Buffer" value={clave} onChange={(e) => setClave(e.target.value)} className={campo} />
              </>
            )}

            {panel.tipo === "meta" && (
              <>
                <p className="text-sm text-zinc-300">
                  Una sola clave sirve para todas las páginas de Facebook y sus Instagram.{" "}
                  {data?.claves.meta ? "Si creaste o cambiaste una página, prueba primero sin pegar nada: vuelvo a leerlas con la clave que ya tienes." : ""}
                </p>
                <ol className="list-decimal pl-5 space-y-1 text-sm text-zinc-300">
                  <li>Abre el <a className="underline" href="https://developers.facebook.com/tools/explorer/" target="_blank" rel="noreferrer">Explorador de Graph</a> y elige tu aplicación.</li>
                  <li>
                    Deja los permisos que ya están y agrega estos para la pestaña Comunidad:{" "}
                    <code className="text-xs text-violet-200 break-words select-all">pages_read_user_content, pages_manage_engagement, instagram_manage_comments, instagram_manage_insights</code>
                  </li>
                  <li>Presiona «Generate Access Token» y marca todas las páginas.</li>
                  <li>Pega la clave. Con la clave secreta de la aplicación dura unos 60 días; sin ella, unas horas.</li>
                </ol>
                <input autoFocus type="password" autoComplete="off" aria-label="Clave de acceso de Meta" placeholder={data?.claves.meta ? "Clave nueva (opcional)" : "Clave de acceso"} value={clave} onChange={(e) => setClave(e.target.value)} className={campo} />
                {clave && <input type="password" autoComplete="off" aria-label="Clave secreta de la aplicación" placeholder="Clave secreta de la aplicación (no se guarda)" value={secreto} onChange={(e) => setSecreto(e.target.value)} className={campo} />}
              </>
            )}

            {panel.tipo === "marca" && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {(
                  [
                    ["nombre", "Nombre de la marca", "Mi marca"],
                    ["facebook", "Página de Facebook", "nombre o usuario"],
                    ["instagram", "Usuario de Instagram", "sin @"],
                    ["tiktok", "Usuario de TikTok", "sin @"],
                    ["youtube_usuario", "Usuario de YouTube", "sin @"],
                    ["youtube", "Id. del canal de YouTube", "UC… (opcional)"],
                  ] as const
                ).map(([k, l, p]) => (
                  <label key={k} className="text-xs text-zinc-400 space-y-1">
                    <span>{l}</span>
                    <input required={k === "nombre"} placeholder={p} value={datos[k] || ""} onChange={(e) => setDatos({ ...datos, [k]: e.target.value })} className={`${campo} text-white`} />
                  </label>
                ))}
                <p className="sm:col-span-2 text-xs text-zinc-400">Deja vacías las redes que no uses. Después conecta cada cuenta con su botón.</p>
              </div>
            )}

            {falla && <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">{falla}</div>}
            <div className="flex justify-end gap-2">
              <button type="button" className={boton} onClick={() => abrir(null)}>Cancelar</button>
              <button type="submit" disabled={ocupado} className={principal}>
                {ocupado && <Loader2 className="w-4 h-4 animate-spin" />}
                {panel.tipo === "cuenta" ? "Agregar y conectar" : panel.tipo === "marca" ? "Guardar" : panel.tipo === "meta" && !clave ? "Volver a leer mis páginas" : "Probar y guardar"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
