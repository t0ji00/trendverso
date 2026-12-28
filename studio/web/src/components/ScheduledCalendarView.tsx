import React, { useEffect, useMemo, useState } from "react";
import {
  Calendar as CalIcon,
  ChevronLeft,
  ChevronRight,
  Clock,
  Copy,
  ExternalLink,
  LayoutGrid,
  Rows3,
  List,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api";
import type { SocialJob } from "../types";

interface Props {
  onNotify: (msg: string) => void;
}

interface CalendarEntry {
  key: string;
  jobId?: string;
  manualIndex?: number;
  title: string;
  platform: string;
  marca: string;
  date: string; // YYYY-MM-DD
  time: string; // HH:MM
  status: string;
  dryRun: boolean;
  caption?: string;
  durationS?: number | null;
  remoteUrl?: string | null;
  error?: string | null;
  runName?: string;
  source?: string;
  isManual: boolean;
}

const MONTH_NAMES = [
  "Enero",
  "Febrero",
  "Marzo",
  "Abril",
  "Mayo",
  "Junio",
  "Julio",
  "Agosto",
  "Septiembre",
  "Octubre",
  "Noviembre",
  "Diciembre",
];

const WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

const PLATFORM_STYLE: Record<string, { label: string; chip: string; dot: string }> = {
  youtube: {
    label: "YouTube",
    chip: "bg-red-500/15 border-red-500/35 text-red-200 hover:bg-red-500/25",
    dot: "bg-red-400",
  },
  facebook: {
    label: "Facebook",
    chip: "bg-blue-500/15 border-blue-500/35 text-blue-200 hover:bg-blue-500/25",
    dot: "bg-blue-400",
  },
  instagram: {
    label: "Instagram",
    chip: "bg-pink-500/15 border-pink-500/35 text-pink-200 hover:bg-pink-500/25",
    dot: "bg-pink-400",
  },
  tiktok: {
    label: "TikTok",
    chip: "bg-emerald-500/15 border-emerald-500/35 text-emerald-200 hover:bg-emerald-500/25",
    dot: "bg-emerald-400",
  },
};

const MARCA_META: Record<string, { label: string; cls: string }> = {
  finanzas: { label: "Finanzas", cls: "text-emerald-300" },
  marvel: { label: "Comics", cls: "text-rose-300" },
  cine: { label: "Cine", cls: "text-amber-300" },
  satisfactorio: { label: "My Marble World", cls: "text-cyan-300" },
};
// Lo anterior al 22 dic no lleva marca: esto dice en qué canal salió (igual que MARCA_LEGADO en src/cuentas.rs).
const MARCA_LEGADO: Record<string, string> = { facebook: "finanzas", instagram: "marvel", youtube: "marvel" };

type Marcas = Awaited<ReturnType<typeof api.cuentas>>["marcas"];

const etiqueta = (m: { id: string; nombre: string }) => MARCA_META[m.id]?.label || m.nombre;

const STATUS_META: Record<string, { label: string; cls: string }> = {
  scheduled_native: { label: "Programado (API)", cls: "bg-violet-500/20 text-violet-200 border-violet-500/40" },
  scheduled_local: { label: "Cola automática", cls: "bg-amber-500/20 text-amber-200 border-amber-500/40" },
  scheduled: { label: "Programado", cls: "bg-violet-500/20 text-violet-200 border-violet-500/40" },
  programado: { label: "Programado", cls: "bg-violet-500/20 text-violet-200 border-violet-500/40" },
  published: { label: "Publicado", cls: "bg-emerald-500/20 text-emerald-200 border-emerald-500/40" },
  dry_run: { label: "Simulación", cls: "bg-zinc-500/20 text-zinc-200 border-zinc-500/40" },
  failed: { label: "Error", cls: "bg-red-500/20 text-red-200 border-red-500/40" },
};

const RD_TZ = "America/Santo_Domingo";

function pad2(n: number) {
  return String(n).padStart(2, "0");
}

function toDateKey(d: Date) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function rdTodayKey() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: RD_TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function lunesDe(dateKey: string) {
  const [y, m, d] = dateKey.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() - ((dt.getDay() + 6) % 7));
  return dt;
}

export const ScheduledCalendarView: React.FC<Props> = ({ onNotify }) => {
  const todayKey = rdTodayKey();
  const [cursor, setCursor] = useState<Date>(() => {
    const [y, m] = todayKey.split("-").map(Number);
    return new Date(y, m - 1, 1);
  });
  const [viewMode, setViewMode] = useState<"canales" | "month" | "list">("canales");
  const [semana, setSemana] = useState<Date>(() => lunesDe(todayKey));
  const [marcas, setMarcas] = useState<Marcas>([]);
  const [horas, setHoras] = useState<Record<string, string[]>>({});
  const [marcaFilter, setMarcaFilter] = useState<string>("all");
  const [platformFilter, setPlatformFilter] = useState<string>("all");
  const [includeDryRun, setIncludeDryRun] = useState<boolean>(true);
  const [loading, setLoading] = useState(false);
  const [entries, setEntries] = useState<CalendarEntry[]>([]);
  const [selected, setSelected] = useState<CalendarEntry | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [jb, cal, cu] = await Promise.all([api.socialJobs(), api.calendar(), api.cuentas()]);
      setMarcas(cu.marcas);
      setHoras(cu.horas);
      const jobEntries: CalendarEntry[] = (jb.jobs || [])
        .filter((j: SocialJob) => j.status !== "cancelled" && String(j.platform) !== "facebook_meme")
        .map((j: SocialJob) => {
          const dt = String(j.scheduled_at || "");
          return {
            key: `job:${j.id}`,
            jobId: j.id,
            title: j.title || j.run_name || "Sin título",
            platform: j.platform || "youtube",
            marca: j.marca || MARCA_LEGADO[j.platform] || "",
            date: dt.length >= 10 ? dt.slice(0, 10) : todayKey,
            time: dt.length >= 16 ? dt.slice(11, 16) : "08:00",
            status: j.status,
            dryRun: Boolean(j.dry_run),
            caption: j.caption,
            durationS: j.duration_s,
            remoteUrl: j.remote_url,
            error: j.error,
            runName: j.run_name,
            source: j.source,
            isManual: false,
          };
        });

      const manualEntries: CalendarEntry[] = [];
      (cal.items || []).forEach((it: any, idx: number) => {
        if (it && !it.job_id) {
          const rawDate = String(it.date || it.fecha || todayKey).slice(0, 10);
          const rawTime = String(it.time || it.hora || "08:00").slice(0, 5);
          const rawPlat = String(it.platform || it.red || "youtube").toLowerCase();
          const rawType = String(it.tipo || it.type || "").toLowerCase();
          if (rawPlat === "facebook" && rawType === "post") return; // memes: ya no se usan
          const rawTitle = String(it.title || it.titulo || it.run || "Publicación manual");
          const displayTitle =
            rawType === "historia" && !rawTitle.toLowerCase().includes("historia")
              ? `Historia: ${rawTitle}`
              : rawTitle;
          const rawUrl =
            it.remote_url || it.url || (it.id ? `https://youtube.com/shorts/${it.id}` : null);
          const rawStatus = String(it.status || it.estado || "").toLowerCase();
          const inferredStatus =
            rawStatus || (rawDate < todayKey ? "published" : "programado");
          manualEntries.push({
            key: `manual:${idx}:${rawDate}:${rawTime}:${rawPlat}:${rawTitle}`,
            manualIndex: idx,
            title: displayTitle,
            platform: rawPlat,
            marca: String(it.marca || MARCA_LEGADO[rawPlat] || ""),
            date: rawDate,
            time: rawTime,
            status: inferredStatus,
            dryRun: Boolean(it.dry_run),
            caption: it.nota ? `Nota: ${it.nota}` : undefined,
            remoteUrl: rawUrl,
            runName: it.run,
            isManual: true,
          });
        }
      });

      const combined = [...jobEntries, ...manualEntries].sort((a, b) =>
        `${a.date} ${a.time}`.localeCompare(`${b.date} ${b.time}`)
      );
      setEntries(combined);
    } catch (e: any) {
      onNotify(`Error cargando calendario: ${e.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const id = setInterval(() => {
      if (!document.hidden) loadData();
    }, 15000);
    return () => clearInterval(id);
  }, []);

  const filtered = useMemo(() => {
    return entries.filter((e) => {
      if (marcaFilter !== "all" && e.marca !== marcaFilter) return false;
      if (platformFilter !== "all" && e.platform !== platformFilter) return false;
      if (!includeDryRun && (e.dryRun || e.status === "dry_run")) return false;
      return true;
    });
  }, [entries, marcaFilter, platformFilter, includeDryRun]);

  const byDate = useMemo(() => {
    const map: Record<string, CalendarEntry[]> = {};
    for (const e of filtered) {
      if (!map[e.date]) map[e.date] = [];
      map[e.date].push(e);
    }
    return map;
  }, [filtered]);

  const stats = useMemo(() => {
    let scheduled = 0;
    let published = 0;
    let dry = 0;
    let failed = 0;
    for (const e of filtered) {
      if (e.status === "published") published++;
      else if (e.status === "dry_run") dry++;
      else if (e.status === "failed") failed++;
      else scheduled++;
    }
    return { scheduled, published, dry, failed };
  }, [filtered]);

  const diasSemana = useMemo(
    () =>
      WEEKDAYS.map((nombre, i) => {
        const d = new Date(semana);
        d.setDate(d.getDate() + i);
        return { nombre, dia: d.getDate(), dateKey: toDateKey(d) };
      }),
    [semana]
  );
  const finSemana = new Date(semana);
  finSemana.setDate(finSemana.getDate() + 6);
  const mesCorto = (d: Date) => MONTH_NAMES[d.getMonth()].slice(0, 3).toLowerCase();

  const mover = (paso: number) => {
    if (viewMode === "canales") {
      const d = new Date(semana);
      d.setDate(d.getDate() + paso * 7);
      setSemana(d);
    } else setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + paso, 1));
  };

  const verCanal = (marca: string, red: string) => {
    setMarcaFilter(marca);
    setPlatformFilter(red);
    setCursor(new Date(semana.getFullYear(), semana.getMonth(), 1));
    setViewMode("month");
  };

  const calendarCells = useMemo(() => {
    const year = cursor.getFullYear();
    const month = cursor.getMonth();
    const first = new Date(year, month, 1);
    const startOffset = (first.getDay() + 6) % 7; // Lunes = 0
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const cells: Array<{ dateKey: string; day: number; inMonth: boolean }> = [];

    const prevDays = new Date(year, month, 0).getDate();
    for (let i = startOffset - 1; i >= 0; i--) {
      const d = new Date(year, month - 1, prevDays - i);
      cells.push({ dateKey: toDateKey(d), day: d.getDate(), inMonth: false });
    }
    for (let day = 1; day <= daysInMonth; day++) {
      const d = new Date(year, month, day);
      cells.push({ dateKey: toDateKey(d), day, inMonth: true });
    }
    while (cells.length % 7 !== 0) {
      const extra = cells.length - (startOffset + daysInMonth) + 1;
      const d = new Date(year, month + 1, extra);
      cells.push({ dateKey: toDateKey(d), day: d.getDate(), inMonth: false });
    }
    return cells;
  }, [cursor]);

  const listGroups = useMemo(() => {
    const keys = Object.keys(byDate).sort();
    return keys.map((date) => ({ date, items: byDate[date] }));
  }, [byDate]);

  const handleDelete = async (entry: CalendarEntry) => {
    try {
      if (entry.jobId) {
        await api.socialDeleteJob(entry.jobId);
        onNotify("Programación eliminada.");
      } else if (typeof entry.manualIndex === "number") {
        await api.deleteCalendarItem(entry.manualIndex);
        onNotify("Entrada manual eliminada.");
      }
      setSelected(null);
      await loadData();
    } catch (e: any) {
      onNotify(`No se pudo eliminar: ${e.message}`);
    }
  };

  const copyCaption = async (txt: string) => {
    try {
      await navigator.clipboard.writeText(txt);
      onNotify("Descripción copiada.");
    } catch {
      onNotify("No se pudo copiar.");
    }
  };

  return (
    <div className="space-y-5">
      {/* Encabezado */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <CalIcon className="w-5 h-5 text-violet-400" />
            Calendario de Videos Programados
          </h1>
          <p className="text-xs text-zinc-400 mt-0.5">
            Cada canal por separado · Hora de República Dominicana (UTC-4).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded-xl border border-white/10 bg-white/5 p-0.5">
            <button
              onClick={() => setViewMode("canales")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                viewMode === "canales" ? "bg-white/15 text-white" : "text-zinc-400 hover:text-white"
              }`}
            >
              <Rows3 className="w-3.5 h-3.5" /> Canales
            </button>
            <button
              onClick={() => setViewMode("month")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                viewMode === "month" ? "bg-white/15 text-white" : "text-zinc-400 hover:text-white"
              }`}
            >
              <LayoutGrid className="w-3.5 h-3.5" /> Mes
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                viewMode === "list" ? "bg-white/15 text-white" : "text-zinc-400 hover:text-white"
              }`}
            >
              <List className="w-3.5 h-3.5" /> Lista
            </button>
          </div>

          <button
            onClick={loadData}
            disabled={loading}
            className="px-3 py-2 rounded-xl text-xs font-semibold border border-white/10 bg-white/5 hover:bg-white/10 text-zinc-200 flex items-center gap-1.5 transition disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Actualizar
          </button>
        </div>
      </div>

      {/* Resumen compacto */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded-2xl border border-violet-500/25 bg-violet-500/10 p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-violet-300/80 font-mono">Programados</div>
          <div className="text-2xl font-extrabold text-white mt-0.5">{stats.scheduled}</div>
        </div>
        <div className="rounded-2xl border border-emerald-500/25 bg-emerald-500/10 p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-emerald-300/80 font-mono">Publicados</div>
          <div className="text-2xl font-extrabold text-white mt-0.5">{stats.published}</div>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-zinc-400 font-mono">Simulaciones</div>
          <div className="text-2xl font-extrabold text-white mt-0.5">{stats.dry}</div>
        </div>
        <div className="rounded-2xl border border-red-500/25 bg-red-500/10 p-3.5">
          <div className="text-[11px] uppercase tracking-wider text-red-300/80 font-mono">Con error</div>
          <div className="text-2xl font-extrabold text-white mt-0.5">{stats.failed}</div>
        </div>
      </div>

      {/* Controles de mes y filtros */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3">
        <div className="flex items-center gap-2">
          <button
            onClick={() => mover(-1)}
            className="p-1.5 rounded-lg border border-white/10 bg-white/5 hover:bg-white/10 text-zinc-200"
            title="Anterior"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>
          <div className="min-w-[160px] text-center font-bold text-sm">
            {viewMode === "canales"
              ? `${semana.getDate()} ${mesCorto(semana)} – ${finSemana.getDate()} ${mesCorto(finSemana)} ${finSemana.getFullYear()}`
              : `${MONTH_NAMES[cursor.getMonth()]} ${cursor.getFullYear()}`}
          </div>
          <button
            onClick={() => mover(1)}
            className="p-1.5 rounded-lg border border-white/10 bg-white/5 hover:bg-white/10 text-zinc-200"
            title="Siguiente"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
          <button
            onClick={() => {
              const [y, m] = todayKey.split("-").map(Number);
              setCursor(new Date(y, m - 1, 1));
              setSemana(lunesDe(todayKey));
            }}
            className="ml-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold border border-white/10 bg-white/5 hover:bg-white/10 text-zinc-300"
          >
            Hoy
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {[{ id: "all", label: "Todas las marcas" }, ...marcas.map((m) => ({ id: m.id, label: etiqueta(m) }))].map((m) => (
            <button
              key={m.id}
              onClick={() => setMarcaFilter(m.id)}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition border ${
                marcaFilter === m.id
                  ? "bg-white/15 border-white/25 text-white"
                  : "bg-white/[0.03] border-white/10 text-zinc-400 hover:text-white"
              }`}
            >
              {m.label}
            </button>
          ))}
          <span className="mx-1 h-4 w-px bg-white/15" />
          {[
            { id: "all", label: "Todas las redes" },
            { id: "youtube", label: "YouTube" },
            { id: "facebook", label: "Facebook" },
            { id: "instagram", label: "Instagram" },
            { id: "tiktok", label: "TikTok" },
          ].map((p) => (
            <button
              key={p.id}
              onClick={() => setPlatformFilter(p.id)}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold transition border ${
                platformFilter === p.id
                  ? "bg-white/15 border-white/25 text-white"
                  : "bg-white/[0.03] border-white/10 text-zinc-400 hover:text-white"
              }`}
            >
              {p.label}
            </button>
          ))}

          <label className="ml-2 flex items-center gap-1.5 text-[11px] text-zinc-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeDryRun}
              onChange={(e) => setIncludeDryRun(e.target.checked)}
              className="rounded accent-violet-500"
            />
            Ver simulaciones
          </label>
        </div>
      </div>

      {/* Vista Canales: una fila por canal, semana a semana */}
      {viewMode === "canales" ? (
        <div className="space-y-4">
          {marcas
            .filter((m) => marcaFilter === "all" || m.id === marcaFilter)
            .map((m) => (
              <div key={m.id} className="rounded-2xl border border-white/10 bg-[#0b0b12]/80 overflow-x-auto">
                <div className="min-w-[1040px]">
                  <div className="grid grid-cols-[190px_repeat(7,minmax(0,1fr))] border-b border-white/10 bg-white/[0.03]">
                    <div className={`px-3 py-2.5 text-sm font-bold ${MARCA_META[m.id]?.cls || "text-white"}`}>
                      {etiqueta(m)}
                    </div>
                    {diasSemana.map((d) => (
                      <div
                        key={d.dateKey}
                        className={`px-2 py-2.5 text-center text-[11px] font-mono ${
                          d.dateKey === todayKey ? "bg-violet-500/25 text-white font-bold" : "text-zinc-400"
                        }`}
                      >
                        {d.nombre} {d.dia}
                      </div>
                    ))}
                  </div>
                  {m.canales
                    .filter((c) => platformFilter === "all" || c.red === platformFilter)
                    .map((c) => {
                      const st = PLATFORM_STYLE[c.red] || PLATFORM_STYLE.youtube;
                      return (
                        <div
                          key={c.red}
                          className="grid grid-cols-[190px_repeat(7,minmax(0,1fr))] border-b border-white/[0.06] last:border-b-0"
                        >
                          <button
                            onClick={() => verCanal(m.id, c.red)}
                            title="Ver el mes de este canal"
                            className="text-left px-3 py-2.5 hover:bg-white/[0.04] transition"
                          >
                            <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
                              <span className={`w-2 h-2 rounded-full shrink-0 ${st.dot}`} />
                              {st.label}
                            </div>
                            {c.usuario && <div className="text-[11px] text-zinc-400 truncate">@{c.usuario}</div>}
                            {!c.conectada && <div className="text-[11px] text-amber-300">{c.usuario ? "Sin conectar" : "Por agregar en Conexiones"}</div>}
                          </button>
                          {diasSemana.map((d) => {
                            const items = (byDate[d.dateKey] || []).filter((e) => e.marca === m.id && e.platform === c.red);
                            const libres =
                              d.dateKey >= todayKey && c.conectada
                                ? (horas[c.red] || []).filter((h) => !items.some((e) => e.time === h))
                                : [];
                            return (
                              <div
                                key={d.dateKey}
                                className={`border-l border-white/[0.06] p-1.5 flex flex-col gap-1 ${
                                  d.dateKey === todayKey ? "bg-violet-500/[0.08]" : ""
                                }`}
                              >
                                {items.map((e) => {
                                  const err = e.status === "failed";
                                  return (
                                    <button
                                      key={e.key}
                                      onClick={() => setSelected(e)}
                                      title={`${e.time} · ${e.title}`}
                                      className={`w-full text-left px-1.5 py-1 rounded-lg border text-[11px] leading-tight transition ${
                                        err ? "bg-red-500/20 border-red-500/60 text-red-200" : st.chip
                                      }`}
                                    >
                                      <div className="font-mono opacity-90">
                                        {e.time}
                                        {err ? " · ERROR" : e.status === "published" ? " · publicado" : ""}
                                      </div>
                                      <div className="line-clamp-2 font-semibold text-white/95 mt-0.5">{e.title}</div>
                                    </button>
                                  );
                                })}
                                {libres.map((h) => (
                                  <div
                                    key={h}
                                    className="px-1.5 py-1 rounded-lg border border-dashed border-white/15 text-[11px] font-mono text-zinc-500"
                                  >
                                    {h} libre
                                  </div>
                                ))}
                              </div>
                            );
                          })}
                        </div>
                      );
                    })}
                </div>
              </div>
            ))}
        </div>
      ) : /* Vista Mes */
      viewMode === "month" ? (
        <div className="rounded-2xl border border-white/10 bg-[#0b0b12]/80 overflow-hidden">
          <div className="grid grid-cols-7 border-b border-white/10 bg-white/[0.03]">
            {WEEKDAYS.map((wd) => (
              <div key={wd} className="px-2 py-2.5 text-center text-[11px] font-mono uppercase tracking-wider text-zinc-400">
                {wd}
              </div>
            ))}
          </div>

          <div className="grid grid-cols-7 auto-rows-[minmax(112px,auto)]">
            {calendarCells.map((cell) => {
              const items = byDate[cell.dateKey] || [];
              const isToday = cell.dateKey === todayKey;
              return (
                <div
                  key={cell.dateKey}
                  className={`border-b border-r border-white/[0.06] p-2 flex flex-col gap-1.5 transition ${
                    !cell.inMonth ? "bg-black/25 opacity-45" : ""
                  } ${isToday ? "bg-violet-500/[0.08] ring-1 ring-inset ring-violet-400/50" : ""}`}
                >
                  <div className="flex items-center justify-between">
                    <span
                      className={`text-xs font-mono font-bold ${
                        isToday
                          ? "px-1.5 py-0.5 rounded-md bg-violet-500 text-white"
                          : cell.inMonth
                          ? "text-zinc-200"
                          : "text-zinc-500"
                      }`}
                    >
                      {cell.day}
                    </span>
                    {items.length > 0 && (
                      <span className="text-[10px] font-mono text-zinc-400">{items.length}</span>
                    )}
                  </div>

                  <div className="flex flex-col gap-1">
                    {items.map((item) => {
                      const st = PLATFORM_STYLE[item.platform] || PLATFORM_STYLE.youtube;
                      const isFailed = item.status === "failed";
                      const chipCls = isFailed
                        ? "bg-red-500/20 border-red-500/60 text-red-200 hover:bg-red-500/30"
                        : st.chip;
                      const dotCls = isFailed ? "bg-red-400" : st.dot;
                      return (
                        <button
                          key={item.key}
                          onClick={() => setSelected(item)}
                          className={`w-full text-left px-1.5 py-1 rounded-lg border text-[10px] leading-tight transition ${chipCls}`}
                          title={`${item.time} · ${st.label}${isFailed ? " (ERROR)" : ""} · ${item.title}`}
                        >
                          <div className="flex items-center gap-1 font-mono opacity-90">
                            <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotCls}`} />
                            <span>{item.time}</span>
                            <span className="truncate">
                              {MARCA_META[item.marca]?.label ? `${MARCA_META[item.marca].label} · ` : ""}
                              {isFailed ? `${st.label} · ERROR` : st.label}
                            </span>
                          </div>
                          <div className="truncate font-semibold text-white/95 mt-0.5">{item.title}</div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        /* Vista Lista */
        <div className="space-y-3">
          {listGroups.length === 0 ? (
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-10 text-center text-sm text-zinc-400">
              No hay videos programados que coincidan con el filtro actual.
            </div>
          ) : (
            listGroups.map((group) => (
              <div key={group.date} className="rounded-2xl border border-white/10 bg-white/[0.03] overflow-hidden">
                <div
                  className={`px-4 py-2 text-xs font-mono font-bold border-b border-white/10 flex items-center gap-2 ${
                    group.date === todayKey ? "bg-violet-500/15 text-violet-200" : "bg-white/[0.02] text-zinc-300"
                  }`}
                >
                  <CalIcon className="w-3.5 h-3.5" />
                  {group.date}
                  {group.date === todayKey && <span className="text-[10px] px-1.5 py-0.5 rounded bg-violet-500 text-white">HOY</span>}
                </div>
                <div className="divide-y divide-white/[0.06]">
                  {group.items.map((item) => {
                    const st = PLATFORM_STYLE[item.platform] || PLATFORM_STYLE.youtube;
                    const sm = STATUS_META[item.status] || {
                      label: item.status,
                      cls: "bg-zinc-500/20 text-zinc-200 border-zinc-500/40",
                    };
                    return (
                      <button
                        key={item.key}
                        onClick={() => setSelected(item)}
                        className="w-full text-left px-4 py-3 hover:bg-white/[0.04] transition flex flex-wrap items-center justify-between gap-3"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="font-mono text-xs text-zinc-300 flex items-center gap-1 shrink-0">
                            <Clock className="w-3.5 h-3.5 text-zinc-500" />
                            {item.time}
                          </span>
                          <span className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold shrink-0 ${st.chip}`}>
                            {MARCA_META[item.marca]?.label ? `${MARCA_META[item.marca].label} · ` : ""}{st.label}
                          </span>
                          <span className="text-sm font-semibold text-white truncate">{item.title}</span>
                        </div>
                        <span className={`px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${sm.cls}`}>
                          {sm.label}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Modal de detalle */}
      {selected && (
        <div
          className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setSelected(null)}
        >
          <div
            className="w-full max-w-lg rounded-2xl border border-white/15 bg-[#101018] shadow-2xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-4 border-b border-white/10 flex items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold ${
                      (PLATFORM_STYLE[selected.platform] || PLATFORM_STYLE.youtube).chip
                    }`}
                  >
                    {MARCA_META[selected.marca]?.label ? `${MARCA_META[selected.marca].label} · ` : ""}
                    {(PLATFORM_STYLE[selected.platform] || PLATFORM_STYLE.youtube).label}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${
                      (STATUS_META[selected.status] || STATUS_META.dry_run).cls
                    }`}
                  >
                    {(STATUS_META[selected.status] || { label: selected.status }).label}
                  </span>
                </div>
                <h2 className="text-base font-bold text-white mt-2">{selected.title}</h2>
                <div className="text-xs font-mono text-zinc-400 mt-1 flex items-center gap-2">
                  <Clock className="w-3.5 h-3.5" />
                  {selected.date} · {selected.time}
                  {selected.durationS ? ` · ${Math.round(selected.durationS)} s` : ""}
                </div>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4 text-sm">
              {selected.caption && (
                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-[11px] font-mono uppercase tracking-wider text-zinc-400">
                      Descripción ({selected.caption.length} caracteres)
                    </span>
                    <button
                      onClick={() => copyCaption(selected.caption || "")}
                      className="text-[11px] text-violet-300 hover:text-violet-200 flex items-center gap-1"
                    >
                      <Copy className="w-3 h-3" /> Copiar
                    </button>
                  </div>
                  <div className="rounded-xl border border-white/10 bg-black/30 p-3 text-xs text-zinc-200 whitespace-pre-wrap max-h-48 overflow-y-auto">
                    {selected.caption}
                  </div>
                </div>
              )}

              {selected.error && (
                <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
                  {selected.error}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-white/10">
                {selected.remoteUrl ? (
                  <a
                    href={selected.remoteUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-2 rounded-xl text-xs font-semibold bg-emerald-500/20 border border-emerald-500/40 text-emerald-200 hover:bg-emerald-500/30 flex items-center gap-1.5"
                  >
                    <ExternalLink className="w-3.5 h-3.5" /> Abrir publicación
                  </a>
                ) : (
                  <span className="text-[11px] font-mono text-zinc-500 truncate max-w-[260px]">
                    {selected.runName || ""}
                  </span>
                )}

                <button
                  onClick={() => handleDelete(selected)}
                  className="px-3 py-2 rounded-xl text-xs font-semibold bg-red-500/15 border border-red-500/30 text-red-200 hover:bg-red-500/25 flex items-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Eliminar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
