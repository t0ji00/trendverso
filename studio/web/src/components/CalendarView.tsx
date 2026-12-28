import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Calendar as CalIcon,
  CheckCircle2,
  Clock,
  ExternalLink,
  Image as ImageIcon,
  KeyRound,
  Play,
  Plus,
  RefreshCw,
  Scissors,
  Send,
  ShieldAlert,
  Subtitles,
  Trash2,
  XCircle,
} from "lucide-react";
import { api } from "../api";
import type { RunSummary, SocialJob, SocialPlatform, SocialPreview, SocialStatus } from "../types";

interface Props {
  onNotify: (msg: string) => void;
  preselectedRun?: { source: "local" | "archive"; run: string } | null;
}

const PLATFORM_META: Array<{ id: SocialPlatform; label: string; modeHint: string }> = [
  { id: "youtube", label: "YouTube Shorts", modeHint: "Nativo API" },
  { id: "facebook", label: "Facebook Reel", modeHint: "Nativo API" },
  { id: "instagram", label: "Instagram Reel", modeHint: "Cola automática local" },
];

export const CalendarView: React.FC<Props> = ({ onNotify, preselectedRun }) => {
  const [social, setSocial] = useState<SocialStatus | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [jobs, setJobs] = useState<SocialJob[]>([]);
  const [manualItems, setManualItems] = useState<any[]>([]);
  const [jobFilter, setJobFilter] = useState<string>("all");

  // Formulario de programación automática
  const [selectedRunKey, setSelectedRunKey] = useState<string>("");
  const [selectedPlatforms, setSelectedPlatforms] = useState<Record<SocialPlatform, boolean>>({
    youtube: true,
    facebook: true,
    instagram: true,
  });
  const [slotByPlat, setSlotByPlat] = useState<Record<SocialPlatform, string>>({
    youtube: "",
    facebook: "",
    instagram: "",
  });
  const [activePreviewPlat, setActivePreviewPlat] = useState<SocialPlatform>("youtube");
  const [previewsByPlat, setPreviewsByPlat] = useState<Record<string, SocialPreview>>({});
  const [titleByPlat, setTitleByPlat] = useState<Record<string, string>>({});
  const [captionByPlat, setCaptionByPlat] = useState<Record<string, string>>({});
  const [thumbRelByPlat, setThumbRelByPlat] = useState<Record<string, string>>({});
  const [busySchedule, setBusySchedule] = useState(false);

  // Modales conexión Meta / YouTube
  const [showMetaModal, setShowMetaModal] = useState(false);
  const [metaUserToken, setMetaUserToken] = useState("");
  const [metaAppSecret, setMetaAppSecret] = useState("");
  const [metaPageName, setMetaPageName] = useState("Mi canal");

  // Calendario manual rápido
  const [manualTitle, setManualTitle] = useState("");
  const [manualPlatform, setManualPlatform] = useState("youtube");
  const [manualMarca, setManualMarca] = useState("");
  const [marcas, setMarcas] = useState<Array<{ id: string; nombre: string }>>([]);
  const rdToday = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Santo_Domingo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  const [manualDate, setManualDate] = useState(rdToday);
  const [manualTime, setManualTime] = useState("08:00");

  const loadAll = async (verifyLive = false) => {
    if (verifyLive) setVerifying(true);
    try {
      const [st, rs, jb, cal] = await Promise.all([
        api.socialStatus(verifyLive),
        api.runs("all"),
        api.socialJobs(),
        api.calendar(),
      ]);
      setSocial(st);
      setRuns(rs.items);
      setJobs(jb.jobs);
      setManualItems((cal.items || []).filter((x: any) => !x.job_id));
      if (!selectedRunKey && rs.items.length > 0) {
        const first = rs.items[0];
        setSelectedRunKey(`${first.source}::${first.run}`);
      }
    } catch (e: any) {
      onNotify(`Error cargando publicación: ${e.message}`);
    } finally {
      setVerifying(false);
    }
  };

  useEffect(() => {
    loadAll(false);
    api.cuentas().then((c) => setMarcas(c.marcas)).catch(() => {});
  }, []);

  useEffect(() => {
    if (preselectedRun) {
      setSelectedRunKey(`${preselectedRun.source}::${preselectedRun.run}`);
    }
  }, [preselectedRun]);

  const fillNextSlots = async () => {
    const [src = "", runName = ""] = selectedRunKey.split("::");
    const entries = await Promise.all(
      PLATFORM_META.map(async (p) => {
        const res = await api.socialNextSlot(p.id, src, runName);
        return [p.id, res.scheduled_at] as const;
      })
    );
    const next: any = {};
    for (const [k, v] of entries) next[k] = v;
    setSlotByPlat(next);
  };

  useEffect(() => {
    fillNextSlots().catch(() => {});
  }, [jobs.length, selectedRunKey]);

  useEffect(() => {
    if (!selectedRunKey || !selectedRunKey.includes("::")) return;
    const [source, run] = selectedRunKey.split("::");
    Promise.all(
      PLATFORM_META.map(async (p) => {
        try {
          const prev = await api.socialPreview(source, run, p.id);
          return [p.id, prev] as const;
        } catch {
          return [p.id, null] as const;
        }
      })
    ).then((list) => {
      const prevMap: Record<string, SocialPreview> = {};
      const titles: Record<string, string> = {};
      const caps: Record<string, string> = {};
      const thumbs: Record<string, string> = {};
      for (const [plat, prev] of list) {
        if (!prev) continue;
        prevMap[plat] = prev;
        titles[plat] = prev.title;
        caps[plat] = prev.caption;
        thumbs[plat] = prev.thumb_rel || "";
      }
      setPreviewsByPlat(prevMap);
      setTitleByPlat(titles);
      setCaptionByPlat(caps);
      setThumbRelByPlat(thumbs);
    });
  }, [selectedRunKey]);

  const toggleSetting = async (patch: { auto_scheduler_enabled?: boolean; global_dry_run?: boolean }) => {
    const res = await api.saveSocialSettings(patch);
    setSocial((prev) => (prev ? { ...prev, config: res.config } : prev));
    onNotify("Preferencias del programador guardadas");
  };

  const handleShorten = async (plat: SocialPlatform) => {
    const txt = captionByPlat[plat] || "";
    const res = await api.shortenCaption(txt, 390);
    setCaptionByPlat((prev) => ({ ...prev, [plat]: res.caption }));
    onNotify(`Descripción acortada a ${res.length} caracteres`);
  };

  const handleSchedule = async (forceDryRun: boolean) => {
    if (!selectedRunKey.includes("::")) return;
    const [source, run] = selectedRunKey.split("::");
    const chosen = PLATFORM_META.filter((p) => selectedPlatforms[p.id]);
    if (chosen.length === 0) {
      onNotify("Elige al menos una red para programar");
      return;
    }
    for (const p of chosen) {
      if (!(captionByPlat[p.id] || "").trim()) {
        onNotify(`Falta la descripción para ${p.label}`);
        return;
      }
    }
    setBusySchedule(true);
    try {
      const res = await api.socialSchedule({
        source,
        run,
        dry_run: forceDryRun,
        items: chosen.map((p) => ({
          platform: p.id,
          scheduled_at: slotByPlat[p.id] || "",
          title: titleByPlat[p.id] || "",
          caption: captionByPlat[p.id] || "",
          thumb_rel: thumbRelByPlat[p.id] || "",
        })),
      });
      onNotify(
        forceDryRun
          ? `Simulación lista (${res.jobs.length} redes)`
          : `Programado en ${res.jobs.length} redes correctamente`
      );
      await loadAll(false);
    } catch (e: any) {
      onNotify(`Error al programar: ${e.message}`);
    } finally {
      setBusySchedule(false);
    }
  };

  const handleMetaConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.connectMeta({
        user_token: metaUserToken,
        app_secret: metaAppSecret,
        page_name: metaPageName,
      });
      setShowMetaModal(false);
      setMetaUserToken("");
      setMetaAppSecret("");
      onNotify(`Meta conectado: ${res.page_name || "Página OK"}`);
      await loadAll(true);
    } catch (err: any) {
      onNotify(`Error Meta: ${err.message}`);
    }
  };

  const handleYouTubeOAuth = async () => {
    try {
      onNotify("Abriendo navegador para autorizar YouTube...");
      await api.youtubeOAuth();
      onNotify("YouTube OAuth conectado");
      await loadAll(true);
    } catch (err: any) {
      onNotify(`Error YouTube OAuth: ${err.message}`);
    }
  };

  const addManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualTitle.trim()) return;
    await api.addCalendarItem({
      title: manualTitle,
      platform: manualPlatform,
      ...(manualMarca ? { marca: manualMarca } : {}),
      date: manualDate,
      time: manualTime,
      status: "manual",
    });
    setManualTitle("");
    await loadAll(false);
    onNotify("Recordatorio manual guardado");
  };

  const activePreview = previewsByPlat[activePreviewPlat];
  const activeCaption = captionByPlat[activePreviewPlat] || "";
  const activeCaptionLen = activeCaption.trim().length;
  const isMetaPlat = activePreviewPlat === "facebook" || activePreviewPlat === "instagram";
  const selectedThumbRel = thumbRelByPlat[activePreviewPlat] || activePreview?.thumb_rel || "";
  const selectedThumbObj = activePreview?.available_thumbs?.find((t) => t.rel === selectedThumbRel);
  const previewImageUrl = selectedThumbObj?.url || activePreview?.thumb_url;

  const liveChecks = React.useMemo(() => {
    if (!activePreview) return [];
    const hasCta = /\?|etiqueta|comenta|guarda|comparte|like|opinas|tú qué|sigue/i.test(activeCaption);
    return (activePreview.recommendations || []).map((rec) => {
      if (rec.id === "caption_length") {
        if (isMetaPlat) {
          if (activeCaptionLen === 0) return { ...rec, status: "fail" as const, detail: "Falta descripción." };
          if (activeCaptionLen <= 400) return { ...rec, status: "ok" as const, detail: `${activeCaptionLen}/400 chars (óptimo Meta Insights).` };
          return { ...rec, status: "warn" as const, detail: `${activeCaptionLen}/400 chars: acórtala debajo de 400.` };
        }
        return { ...rec, status: activeCaptionLen > 0 ? ("ok" as const) : ("fail" as const), detail: `${activeCaptionLen} chars` };
      }
      if (rec.id === "engagement_cta") {
        return {
          ...rec,
          status: hasCta ? ("ok" as const) : ("warn" as const),
          detail: hasCta ? "Incluye pregunta o CTA (impulsa Like rate)." : "Agrega una pregunta corta o CTA.",
        };
      }
      if (rec.id === "thumbnail") {
        const hasThumb = Boolean(selectedThumbRel || activePreview.thumb_path);
        return {
          ...rec,
          status: hasThumb ? ("ok" as const) : ("fail" as const),
          detail: hasThumb ? `Portada: ${selectedThumbRel || "miniatura"}` : "Falta miniatura del video.",
        };
      }
      return rec;
    });
  }, [activePreview, activeCaption, activeCaptionLen, isMetaPlat, selectedThumbRel]);

  const filteredJobs = jobs.filter((j) => jobFilter === "all" || j.status === jobFilter);
  const dryRun = social?.config?.global_dry_run ?? true;

  return (
    <div className="space-y-6">
      {/* Tarjetas de Conexión + Controles */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="glass-card rounded-2xl p-4 border border-rose-400/25 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono text-xs">YouTube Data API v3</span>
                {social?.youtube?.connected ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                ) : (
                  <XCircle className="w-4 h-4 text-amber-400" />
                )}
              </div>
              <div className="font-bold mt-1.5">
                {social?.youtube?.channel_title || (social?.youtube?.has_token ? "Token listo (pulsa Verificar)" : "Sin token OAuth")}
              </div>
              <div className="text-xs text-zinc-400 font-mono mt-0.5">
                {social?.youtube?.error || `Archivo: ${social?.youtube?.token_file || "ninguno"}`}
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <button
                disabled={verifying}
                onClick={() => loadAll(true)}
                className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-semibold flex items-center gap-1"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${verifying ? "animate-spin" : ""}`} /> Verificar en vivo
              </button>
              <button
                onClick={handleYouTubeOAuth}
                className="px-3 py-1.5 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 border border-rose-400/30 text-rose-200 text-xs font-semibold flex items-center gap-1"
              >
                <KeyRound className="w-3.5 h-3.5" /> Autorizar OAuth
              </button>
            </div>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-4 border border-sky-400/25 flex flex-col justify-between gap-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 font-mono text-xs">Meta Graph API v27</span>
                {social?.meta?.connected ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                ) : (
                  <XCircle className="w-4 h-4 text-amber-400" />
                )}
              </div>
              <div className="font-bold mt-1.5">
                {social?.meta?.page_name
                  ? `FB: ${social.meta.page_name}${social.meta.instagram_username ? ` · IG: @${social.meta.instagram_username}` : ""}`
                  : social?.meta?.configured
                  ? "Credenciales listas (pulsa Verificar)"
                  : "Meta sin conectar"}
              </div>
              <div className="text-xs text-zinc-400 font-mono mt-0.5">
                {social?.meta?.error ||
                  `Page ID: ${social?.meta?.page_id || "—"} · IG ID: ${social?.meta?.instagram_id || "—"}`}
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <button
                disabled={verifying}
                onClick={() => loadAll(true)}
                className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-semibold flex items-center gap-1"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${verifying ? "animate-spin" : ""}`} /> Verificar en vivo
              </button>
              <button
                onClick={() => setShowMetaModal(true)}
                className="px-3 py-1.5 rounded-xl bg-sky-500/20 hover:bg-sky-500/30 border border-sky-400/30 text-sky-200 text-xs font-semibold flex items-center gap-1"
              >
                <KeyRound className="w-3.5 h-3.5" /> Conectar / Renovar
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Barra de Seguridad y Automatización */}
      <div className="glass-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <label className="flex items-center gap-2 text-sm cursor-pointer">
          <input
            type="checkbox"
            checked={social?.config?.auto_scheduler_enabled ?? true}
            onChange={(e) => toggleSetting({ auto_scheduler_enabled: e.target.checked })}
          />
          <Clock className="w-4 h-4 text-emerald-400" />
          <span>
            <b>Programador automático activo</b> (revisa cada 60s y publica Instagram Reels a su hora)
          </span>
        </label>

        <label className="flex items-center gap-2 text-sm cursor-pointer">
          <input
            type="checkbox"
            checked={dryRun}
            onChange={(e) => toggleSetting({ global_dry_run: e.target.checked })}
          />
          <ShieldAlert className={`w-4 h-4 ${dryRun ? "text-amber-300" : "text-rose-400"}`} />
          <span>
            Modo Simulación por defecto:{" "}
            <b className={dryRun ? "text-amber-300" : "text-emerald-300"}>
              {dryRun ? "ACTIVADO (seguro)" : "DESACTIVADO (publica real)"}
            </b>
          </span>
        </label>
      </div>

      {/* Formulario Principal + Lista de Trabajos */}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        {/* Programar Video */}
        <div className="xl:col-span-2 glass-card rounded-2xl p-5 space-y-4 h-fit">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-bold flex items-center gap-2">
              <CalIcon className="w-5 h-5 text-violet-400" /> Programar video automáticamente
            </h3>
            <button
              type="button"
              onClick={fillNextSlots}
              className="text-xs font-mono text-emerald-300 hover:underline"
            >
              Siguiente hueco
            </button>
          </div>

          <div>
            <label className="block text-xs text-zinc-400 mb-1">Video (Nuevos o Archivo)</label>
            <select
              value={selectedRunKey}
              onChange={(e) => setSelectedRunKey(e.target.value)}
              className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-sm"
            >
              {runs.map((r) => (
                <option key={`${r.source}::${r.run}`} value={`${r.source}::${r.run}`}>
                  [{r.source === "archive" ? "ARCHIVO" : "NUEVO"}] {r.title} ({r.platform})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <label className="block text-xs text-zinc-400">Redes y horario programado</label>
            {PLATFORM_META.map((p) => (
              <div key={p.id} className="bg-black/35 border border-white/10 rounded-xl p-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <label className="flex items-center gap-2 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={selectedPlatforms[p.id]}
                    onChange={(e) => setSelectedPlatforms({ ...selectedPlatforms, [p.id]: e.target.checked })}
                  />
                  <div>
                    <div className="font-semibold text-white">{p.label}</div>
                    <div className="text-[10px] font-mono text-zinc-400">{p.modeHint}</div>
                  </div>
                </label>
                <input
                  type="datetime-local"
                  value={slotByPlat[p.id] || ""}
                  onChange={(e) => setSlotByPlat({ ...slotByPlat, [p.id]: e.target.value })}
                  className="bg-black/60 border border-white/15 rounded-lg px-2 py-1 text-xs font-mono"
                />
              </div>
            ))}
          </div>

          {/* Preview editable + Miniatura + Checklist Meta Insights */}
          <div className="space-y-3 border-t border-white/10 pt-3">
            <div className="flex flex-wrap gap-1.5">
              {PLATFORM_META.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setActivePreviewPlat(p.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-mono ${
                    activePreviewPlat === p.id ? "bg-violet-500/25 text-violet-200 border border-violet-400/40" : "bg-white/5 text-zinc-400"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>

            {/* Miniatura asignada + selector */}
            <div className="bg-black/40 border border-white/10 rounded-xl p-3 flex items-center gap-3">
              {previewImageUrl ? (
                <img
                  src={previewImageUrl}
                  alt="Miniatura"
                  className="w-20 h-28 object-cover rounded-lg border border-white/15 shrink-0"
                />
              ) : (
                <div className="w-20 h-28 rounded-lg border border-dashed border-rose-400/40 bg-rose-500/10 flex flex-col items-center justify-center text-[10px] text-rose-200 text-center p-1 shrink-0">
                  <ImageIcon className="w-4 h-4 mb-1" /> Sin miniatura
                </div>
              )}
              <div className="flex-1 min-w-0 space-y-1.5">
                <div className="text-xs font-semibold text-white flex items-center justify-between">
                  <span>Miniatura para esta red</span>
                  {activePreview?.has_srt && (
                    <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 font-mono text-[10px] flex items-center gap-1">
                      <Subtitles className="w-3 h-3" /> SRT listo
                    </span>
                  )}
                </div>
                {(activePreview?.available_thumbs?.length || 0) > 0 && (
                  <select
                    value={selectedThumbRel}
                    onChange={(e) => setThumbRelByPlat({ ...thumbRelByPlat, [activePreviewPlat]: e.target.value })}
                    className="w-full bg-black/60 border border-white/15 rounded-lg px-2 py-1 text-[11px] font-mono"
                  >
                    {activePreview!.available_thumbs.map((t) => (
                      <option key={t.rel} value={t.rel}>
                        {t.rel}
                      </option>
                    ))}
                  </select>
                )}
                <div className="text-[11px] text-zinc-400">
                  {activePreview?.duration_s ? `Duración: ${activePreview.duration_s}s` : "Duración desconocida"}
                </div>
              </div>
            </div>

            {activePreviewPlat === "youtube" && (
              <input
                value={titleByPlat[activePreviewPlat] || ""}
                onChange={(e) => setTitleByPlat({ ...titleByPlat, [activePreviewPlat]: e.target.value })}
                placeholder="Título YouTube Shorts (máx. 100 chars)"
                className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-xs"
              />
            )}

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-zinc-400">Descripción obligatoria</span>
                <div className="flex items-center gap-2">
                  <span
                    className={`font-mono ${
                      isMetaPlat
                        ? activeCaptionLen > 400
                          ? "text-amber-300 font-bold"
                          : "text-emerald-300"
                        : "text-zinc-300"
                    }`}
                  >
                    {activeCaptionLen}
                    {isMetaPlat ? " / 400 chars" : " chars"}
                  </span>
                  {isMetaPlat && activeCaptionLen > 400 && (
                    <button
                      type="button"
                      onClick={() => handleShorten(activePreviewPlat)}
                      className="px-2 py-0.5 rounded bg-amber-500/20 border border-amber-400/40 text-amber-200 font-semibold flex items-center gap-1"
                    >
                      <Scissors className="w-3 h-3" /> Acortar a &lt;400
                    </button>
                  )}
                </div>
              </div>
              <textarea
                value={activeCaption}
                onChange={(e) => setCaptionByPlat({ ...captionByPlat, [activePreviewPlat]: e.target.value })}
                rows={4}
                placeholder="Descripción / Copy de la publicación..."
                className="w-full bg-black/50 border border-white/15 rounded-xl px-3 py-2 text-xs"
              />
            </div>

            {/* Checklist Meta Insights */}
            {liveChecks.length > 0 && (
              <div className="bg-black/35 border border-white/10 rounded-xl p-2.5 space-y-1.5">
                <div className="text-[11px] font-mono uppercase text-zinc-400">Recomendaciones Meta Insights & Calidad</div>
                {liveChecks.map((c) => (
                  <div key={c.id} className="flex items-start gap-2 text-[11px]">
                    {c.status === "ok" ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    ) : c.status === "warn" ? (
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-rose-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <span className="font-semibold text-white">{c.label}: </span>
                      <span className="text-zinc-400">{c.detail}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <button
              disabled={busySchedule}
              onClick={() => handleSchedule(true)}
              className="py-2.5 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 font-semibold text-xs flex items-center justify-center gap-1.5 disabled:opacity-50"
            >
              Simular (Dry Run)
            </button>
            <button
              disabled={busySchedule}
              onClick={() => handleSchedule(false)}
              className="py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-orange-500 hover:brightness-110 font-bold text-xs flex items-center justify-center gap-1.5 disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5" /> Programar en Real
            </button>
          </div>
        </div>

        {/* Lista de Trabajos Programados + Recordatorios */}
        <div className="xl:col-span-3 space-y-5">
          <div className="glass-card rounded-2xl p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
              <h3 className="text-lg font-bold">Cola de Publicación Automática ({jobs.length})</h3>
              <div className="flex flex-wrap gap-1.5 text-xs">
                {[
                  ["all", "Todos"],
                  ["scheduled_native", "Nativo YT/FB"],
                  ["scheduled_local", "Cola IG"],
                  ["published", "Publicados"],
                  ["dry_run", "Simulación"],
                  ["failed", "Error"],
                ].map(([k, lbl]) => (
                  <button
                    key={k}
                    onClick={() => setJobFilter(k)}
                    className={`px-2.5 py-1 rounded-lg font-mono ${
                      jobFilter === k ? "bg-white/15 text-white" : "bg-white/5 text-zinc-400"
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2.5 max-h-[560px] overflow-y-auto pr-1">
              {filteredJobs.map((j) => (
                <div key={j.id} className="bg-black/40 border border-white/10 rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                      <span className="px-2 py-0.5 rounded bg-violet-500/20 text-violet-200 uppercase">{j.platform}</span>
                      <span className="text-zinc-300">{j.scheduled_at.replace("T", " ")}</span>
                      <span
                        className={`px-2 py-0.5 rounded ${
                          j.status === "published" || j.status === "scheduled_native"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : j.status === "scheduled_local"
                            ? "bg-sky-500/20 text-sky-300"
                            : j.status === "failed"
                            ? "bg-rose-500/20 text-rose-300"
                            : "bg-amber-500/20 text-amber-200"
                        }`}
                      >
                        {j.status}
                      </span>
                      {j.thumb_path && (
                        <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300">Miniatura</span>
                      )}
                      {j.srt_path && (
                        <span className="px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300">SRT</span>
                      )}
                      {j.caption_length != null && (
                        <span
                          className={`px-1.5 py-0.5 rounded ${
                            j.caption_length <= 400 ? "bg-white/10 text-zinc-300" : "bg-amber-500/15 text-amber-200"
                          }`}
                        >
                          {j.caption_length} chars
                        </span>
                      )}
                    </div>
                    <div className="text-sm font-semibold text-white truncate">{j.title}</div>
                    <div className="text-xs text-zinc-400 break-words">{j.error || j.detail}</div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {j.remote_url && (
                      <a
                        href={j.remote_url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-2 rounded-lg bg-white/5 hover:bg-white/10 text-emerald-300"
                        title="Abrir enlace"
                      >
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    )}
                    <button
                      onClick={() =>
                        api.socialRunNow(j.id, false).then((res) => {
                          onNotify(`${res.job.platform}: ${res.job.status}`);
                          loadAll(false);
                        })
                      }
                      className="p-2 rounded-lg bg-white/5 hover:bg-emerald-500/20 text-zinc-300 hover:text-emerald-300"
                      title="Ejecutar ahora (real)"
                    >
                      <Play className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() =>
                        api.socialDeleteJob(j.id).then(() => {
                          onNotify("Trabajo eliminado");
                          loadAll(false);
                        })
                      }
                      className="p-2 rounded-lg bg-white/5 hover:bg-rose-500/20 text-zinc-400 hover:text-rose-300"
                      title="Cancelar / Eliminar"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
              {filteredJobs.length === 0 && (
                <div className="text-center py-10 text-sm text-zinc-500">Sin trabajos en esta vista.</div>
              )}
            </div>
          </div>

          {/* Recordatorios manuales */}
          <div className="glass-card rounded-2xl p-4 space-y-3">
            <div className="text-sm font-bold">Recordatorios manuales del calendario ({manualItems.length})</div>
            <form onSubmit={addManual} className="flex flex-wrap gap-2">
              <input
                value={manualTitle}
                onChange={(e) => setManualTitle(e.target.value)}
                placeholder="Título o nota manual..."
                className="flex-1 min-w-[180px] bg-black/50 border border-white/15 rounded-xl px-3 py-1.5 text-xs"
              />
              <select
                value={manualMarca}
                onChange={(e) => setManualMarca(e.target.value)}
                aria-label="Marca del recordatorio"
                className="bg-black/50 border border-white/15 rounded-xl px-2.5 py-1.5 text-xs"
              >
                <option value="">Marca de siempre</option>
                {marcas.map((m) => (
                  <option key={m.id} value={m.id}>{m.nombre.replace("Mi canal - ", "")}</option>
                ))}
              </select>
              <select
                value={manualPlatform}
                onChange={(e) => setManualPlatform(e.target.value)}
                className="bg-black/50 border border-white/15 rounded-xl px-2.5 py-1.5 text-xs"
              >
                <option value="youtube">YouTube</option>
                <option value="facebook">Facebook</option>
                <option value="instagram">Instagram</option>
                <option value="tiktok">TikTok</option>
              </select>
              <input
                type="date"
                value={manualDate}
                onChange={(e) => setManualDate(e.target.value)}
                className="bg-black/50 border border-white/15 rounded-xl px-2.5 py-1.5 text-xs"
              />
              <input
                type="time"
                value={manualTime}
                onChange={(e) => setManualTime(e.target.value)}
                className="bg-black/50 border border-white/15 rounded-xl px-2.5 py-1.5 text-xs"
              />
              <button type="submit" className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-semibold flex items-center gap-1">
                <Plus className="w-3.5 h-3.5" /> Añadir
              </button>
            </form>
            {manualItems.length > 0 && (
              <div className="space-y-1.5 text-xs">
                {manualItems.map((it, idx) => (
                  <div key={idx} className="flex items-center justify-between bg-black/30 rounded-lg px-3 py-2">
                    <span>
                      <b className="uppercase text-violet-300 mr-2">{it.platform}</b>
                      {it.marca && <span className="text-zinc-400 mr-2">{marcas.find((m) => m.id === it.marca)?.nombre || it.marca}</span>}
                      {it.date} {it.time} — {it.title}
                    </span>
                    <button
                      onClick={() => api.deleteCalendarItem(idx).then(() => loadAll(false))}
                      className="text-zinc-500 hover:text-rose-300"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Modal Conectar Meta */}
      {showMetaModal && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <form onSubmit={handleMetaConnect} className="glass-card rounded-2xl p-6 max-w-md w-full space-y-4">
            <h3 className="text-lg font-bold">Conectar / Renovar Meta (Facebook + Instagram)</h3>
            <p className="text-xs text-zinc-400">
              Pega el Token de Usuario del Explorador de Graph API y la Clave Secreta de tu app para generar un token de página que no caduca en <code>.env</code>.
            </p>
            <input
              type="password"
              required
              value={metaUserToken}
              onChange={(e) => setMetaUserToken(e.target.value)}
              placeholder="Token de Usuario (Graph API Explorer)"
              className="w-full bg-black/60 border border-white/15 rounded-xl px-3 py-2 text-xs"
            />
            <input
              type="password"
              required
              value={metaAppSecret}
              onChange={(e) => setMetaAppSecret(e.target.value)}
              placeholder="Clave secreta de la App Meta"
              className="w-full bg-black/60 border border-white/15 rounded-xl px-3 py-2 text-xs"
            />
            <input
              value={metaPageName}
              onChange={(e) => setMetaPageName(e.target.value)}
              placeholder="Nombre de la página (ej. Mi canal)"
              className="w-full bg-black/60 border border-white/15 rounded-xl px-3 py-2 text-xs"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowMetaModal(false)}
                className="px-4 py-2 rounded-xl bg-white/10 text-xs font-semibold"
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-xs font-bold"
              >
                Conectar Meta
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
