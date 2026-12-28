async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `HTTP ${res.status}`);
  }
  return res.json();
}

const enviar = <T,>(url: string, datos: unknown = {}) =>
  req<T>(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos) });

/** Con narrador, o solo frases en pantalla y música. */
export type Voz = "con" | "sin";

export const api = {
  conexiones: () => req<import("./types").Conexiones>("/api/conexiones"),
  revisarConexiones: (marca = "", red = "") => enviar<{ ok: boolean }>("/api/conexiones/revisar", { marca, red }),
  conectarYoutube: (marca: string) => enviar<{ url: string }>("/api/conexiones/youtube", { marca }),
  seguirYoutube: (marca: string) => req<{ estado: string; detalle: string }>(`/api/conexiones/youtube/${encodeURIComponent(marca)}`),
  conectarMeta: (clave: string, secreto: string) => enviar<{ ok: boolean; lineas: string[]; sin_comentarios?: string[] }>("/api/conexiones/meta", { clave, secreto }),
  conectarTiktok: (clave: string) => enviar<{ ok: boolean; detalle: string }>("/api/conexiones/tiktok", { clave }),
  guardarMarca: (datos: Record<string, string>, marca: string) => enviar<{ ok: boolean; marca: string }>("/api/conexiones/marca", { datos, marca }),
  agregarCuenta: (marca: string, red: string, usuario: string) => enviar<{ ok: boolean; falta: "" | "meta" | "tiktok" }>("/api/conexiones/agregar", { marca, red, usuario }),
  reintentarSubidas: () => enviar<{ ok: boolean }>("/api/conexiones/reintentar"),
  comunidad: () => req<import("./types").Comunidad>("/api/comunidad"),
  leerComunidad: () => enviar<{ ok: boolean }>("/api/comunidad/leer"),
  sugerirRespuestas: (ids: string[] = []) => enviar<{ ok: boolean }>("/api/comunidad/sugerir", { ids }),
  recomendarComunidad: () => enviar<{ ok: boolean }>("/api/comunidad/recomendar"),
  marcarRecomendacion: (id: string, estado: string) => enviar<import("./types").Recomendacion>("/api/comunidad/recomendacion", { id, estado }),
  responderComentario: (id: string, texto: string) => enviar<import("./types").Comentario>("/api/comunidad/responder", { id, texto }),
  marcarComentario: (id: string, estado: string) => enviar<import("./types").Comentario>("/api/comunidad/marcar", { id, estado }),
  comentarioAlGuionista: (id: string) => enviar<import("./types").Comentario>("/api/comunidad/guionista", { id }),
  health: () => req<import("./types").HealthData>("/api/health"),
  status: () => req<import("./types").StudioStatus>("/api/status"),
  startPipeline: (
    mode: "mock" | "single" | "queue",
    platform = "",
    until = "evaluador",
    options?: { topic_title?: string; topic_prompt?: string; topic_cierre?: string; random_topic?: boolean; voz?: Voz }
  ) =>
    req<{
      ok: boolean;
      pid: number;
      log: string;
      already_running?: boolean;
      unpaused?: boolean;
      detail?: string;
      topic?: Partial<import("./types").RandomTopic>;
    }>("/api/pipeline/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, platform, until, ...(options || {}) }),
    }),
  stopPipeline: () => req<{ ok: boolean; stopped_pids: number[] }>("/api/pipeline/stop", { method: "POST" }),
  pausePipeline: (paused: boolean) =>
    req<{ ok: boolean; paused: boolean }>("/api/pipeline/pause", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paused }),
    }),
  setDescanso: (minutos: number) =>
    req<{ ok: boolean; descanso_min: number }>("/api/pipeline/descanso", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ minutos }),
    }),
  resumePipeline: (run: string, start = "editor", until = "evaluador") =>
    req<{ ok: boolean; pid: number; log: string }>("/api/pipeline/resume", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run, start, until }),
    }),
  queue: () => req<import("./types").QueueData>("/api/queue"),
  randomTopic: (platform: string, exclude = "", voz: Voz = "con") =>
    req<import("./types").RandomTopic>(
      `/api/topics/random?platform=${encodeURIComponent(platform)}&exclude=${encodeURIComponent(exclude)}&voz=${voz}`
    ),
  ideas: (platform: string) =>
    req<{ ok: boolean; ideas: import("./types").Idea[] }>(`/api/topics/ideas?platform=${encodeURIComponent(platform)}`),
  generateIdeas: (platform: string, inspiracion: string) =>
    req<{ ok: boolean; ideas: import("./types").Idea[]; repetidas: number }>("/api/topics/ideas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, inspiracion, n: 8 }),
    }),
  discardIdea: (platform: string, id: string) =>
    req<{ ok: boolean; ideas: import("./types").Idea[] }>(`/api/topics/ideas/${platform}/${id}`, { method: "DELETE" }),
  addTopic: (payload: { platform: string; title: string; prompt: string; animation: string; cierre: string; voice_mode: string; voz: Voz }) =>
    req<{ ok: boolean; name: string; queue: import("./types").QueueData }>("/api/queue/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  setTopicVoice: (name: string, sinVoz: boolean) =>
    req<{ ok: boolean; queue: import("./types").QueueData }>(`/api/queue/topics/${encodeURIComponent(name)}/voz`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sin_voz: sinVoz }),
    }),
  deleteTopic: (name: string, folder = "temas") =>
    req<{ ok: boolean; queue: import("./types").QueueData }>(`/api/queue/topics/${encodeURIComponent(name)}?folder=${folder}`, {
      method: "DELETE",
    }),
  reorderTopics: (names: string[]) =>
    req<{ ok: boolean; queue: import("./types").QueueData }>("/api/queue/reorder", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ names }),
    }),
  enqueueRehacer: (run: string) =>
    req<{ ok: boolean }>("/api/queue/rehacer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run }),
    }),
  enqueueRerender: (run: string) =>
    req<{ ok: boolean }>("/api/queue/rerender", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run }),
    }),
  agents: () =>
    req<{
      config: import("./types").AgentsConfig;
      catalogs: { claude_code: import("./types").ModelOption[]; agy: import("./types").ModelOption[] };
      recommended: Array<import("./types").AgentRoleConfig & { id: string }>;
      providers_health: import("./types").HealthData["providers"];
    }>("/api/agents"),
  saveAgents: (config: import("./types").AgentsConfig) =>
    req<{ ok: boolean; config: import("./types").AgentsConfig }>("/api/agents", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    }),
  testAgent: (provider: string, model: string) =>
    req<{ ok: boolean; provider: string; model: string; duration_s: number; data?: unknown; error?: string }>("/api/agents/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, model }),
    }),
  telemetry: () => req<import("./types").TelemetrySummary>("/api/telemetry"),
  runs: (source = "all") => req<{ items: import("./types").RunSummary[]; archive_available: boolean }>(`/api/runs?source=${source}`),
  runDetail: (source: string, name: string) => req<any>(`/api/runs/${source}/${encodeURIComponent(name)}`),
  patchLine: (name: string, payload: { scene_index: number; line_index: number; text: string; say: string; action: string }) =>
    req<{ ok: boolean; detail: string; story: any }>(`/api/runs/${encodeURIComponent(name)}/patch-line`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadVeoClip: (name: string, file: File, toma: number, prueba: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("toma", String(toma));
    fd.append("prueba", String(prueba));
    return req<{ ok: boolean; output: string }>(`/api/runs/${encodeURIComponent(name)}/veo-clip`, { method: "POST", body: fd });
  },
  approveRun: (name: string, payload: { platform: string; date: string; time: string; notes: string }) =>
    req<{ ok: boolean; entry: any }>(`/api/runs/${encodeURIComponent(name)}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  redoFullRun: (source: string, name: string, startNow = true) =>
    req<{ ok: boolean; started: boolean; pid?: number; topic_file: string; title: string; platform: string; detail: string }>(
      `/api/runs/${source}/${encodeURIComponent(name)}/redo-full`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ start_now: startNow }),
      }
    ),
  calendar: () => req<{ items: any[] }>("/api/calendar"),
  cuentas: () =>
    req<{
      marcas: Array<{ id: string; nombre: string; canales: Array<{ red: string; usuario: string; conectada: boolean }> }>;
      horas: Record<string, string[]>;
    }>("/api/cuentas"),
  addCalendarItem: (item: any) =>
    req<{ ok: boolean; calendar: { items: any[] } }>("/api/calendar/item", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(item),
    }),
  deleteCalendarItem: (idx: number) =>
    req<{ ok: boolean; calendar: { items: any[] } }>(`/api/calendar/item/${idx}`, { method: "DELETE" }),
  brandFiles: () => req<{ files: Array<{ key: string; label: string; desc: string; exists: boolean; size: number }> }>("/api/brand/files"),
  brandFile: (key: string) => req<{ key: string; label: string; content: string }>(`/api/brand/file/${key}`),
  saveBrandFile: (key: string, content: string) =>
    req<{ ok: boolean; key: string; size: number }>(`/api/brand/file/${key}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    }),
  socialStatus: (verify = false) =>
    req<import("./types").SocialStatus>(`/api/social/status?verify=${verify ? "true" : "false"}`),
  saveSocialSettings: (payload: Partial<import("./types").SocialConfig>) =>
    req<{ ok: boolean; config: import("./types").SocialConfig }>("/api/social/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  connectMeta: (payload: { user_token: string; app_secret: string; app_id?: string; page_name?: string }) =>
    req<{ ok: boolean; page_name?: string; instagram_username?: string }>("/api/social/meta/connect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  youtubeOAuth: () => req<{ ok: boolean; youtube: any }>("/api/social/youtube/oauth", { method: "POST" }),
  socialNextSlot: (platform: string, source = "", run = "") =>
    req<{ platform: string; scheduled_at: string; utc_rfc3339: string }>(`/api/social/next-slot?platform=${platform}&source=${encodeURIComponent(source)}&run=${encodeURIComponent(run)}`),
  socialPreview: (source: string, name: string, platform: string) =>
    req<import("./types").SocialPreview>(`/api/social/preview/${source}/${encodeURIComponent(name)}?platform=${platform}`),
  socialJobs: () => req<{ jobs: import("./types").SocialJob[]; config: import("./types").SocialConfig }>("/api/social/jobs"),
  socialSchedule: (payload: {
    source: string;
    run: string;
    dry_run?: boolean;
    items: Array<{ platform: string; scheduled_at?: string; title?: string; caption?: string; tags?: string[]; thumb_rel?: string; mode?: string }>;
  }) =>
    req<{ ok: boolean; jobs: import("./types").SocialJob[] }>("/api/social/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  shortenCaption: (caption: string, maxChars = 390) =>
    req<{ ok: boolean; caption: string; length: number }>("/api/social/shorten-caption", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ caption, max_chars: maxChars }),
    }),
  socialRunNow: (jobId: string, dryRun?: boolean) =>
    req<{ ok: boolean; job: import("./types").SocialJob }>(
      `/api/social/jobs/${encodeURIComponent(jobId)}/run-now${dryRun !== undefined ? `?dry_run=${dryRun}` : ""}`,
      { method: "POST" }
    ),
  socialDeleteJob: (jobId: string) =>
    req<{ ok: boolean }>(`/api/social/jobs/${encodeURIComponent(jobId)}`, { method: "DELETE" }),
};
