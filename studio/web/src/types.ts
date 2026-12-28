export interface StepStatus {
  key: string;
  label: string;
  state: "listo" | "en_curso" | "pendiente" | "error" | "pausa" | "omitido" | "manual";
  secs?: number;
  avg?: number;
  n?: number;
  expected_s?: number;
  overtime_s?: number;
  overdue?: boolean;
  resumed?: boolean;
}

export interface TelemetryEvent {
  ts: string;
  role: string;
  provider: string;
  model: string;
  kind: string;
  duration_s: number;
  status: string;
  fallback_from?: string | null;
  usage?: Record<string, number>;
  error?: string | null;
}

export interface TelemetrySummary {
  total_calls: number;
  failovers: number;
  by_provider: Record<
    string,
    { calls: number; ok: number; errors: number; quota_errors: number; total_s: number; avg_s: number; tokens: number }
  >;
  recent: TelemetryEvent[];
}

export interface StudioStatus {
  ok: boolean;
  idle: boolean;
  paused: boolean;
  running: boolean;
  processes: Array<{ pid: number; cmd: string }>;
  log?: string;
  kind?: string;
  finished?: boolean;
  error?: boolean;
  alive?: boolean;
  current?: string | null;
  overdue_step?: { key: string; label: string; secs: number; expected_s: number; overtime_s: number } | null;
  progress_pct?: number;
  active_worker?: { name: string; model?: string; pid: number; cpu: number; elapsed: string } | null;
  steps: StepStatus[];
  eta?: string | null;
  remaining?: number;
  descanso?: string;
  descanso_min?: number;
  info?: {
    run?: string;
    title?: string;
    hook?: string;
    format?: string;
    platform?: string;
    video?: string;
    evaluacion?: { nota?: number; resumen?: string };
    review?: { approved?: boolean; quality_score?: number; issues?: Array<Record<string, string>> };
  };
  activity: Array<{ t: string; who: string; msg: string }>;
  recs: Array<{ lvl: string; txt: string }>;
  power: string;
  queue_counts: { temas: number; rehacer: number; rerender: number; esperando: number };
  telemetry: TelemetrySummary;
  agents_summary: Record<string, { provider: string; model: string }>;
}

export interface QueueItem {
  name: string;
  platform: string;
  content: string;
  summary: string;
  /** Frases en pantalla y música, sin narrador. */
  sin_voz: boolean;
  /** Si se puede cambiar entre con voz y sin voz. */
  elige_voz: boolean;
}

export interface QueueData {
  paused: boolean;
  temas: QueueItem[];
  rehacer: QueueItem[];
  rerender: QueueItem[];
  /** Temas de un canal que todavía no está conectado. */
  esperando: QueueItem[];
}

export interface RandomTopic {
  ok: boolean;
  platform: string;
  niche: string;
  title: string;
  prompt: string;
  cierre: string;
  voice_mode: string;
  pool_size: number;
  available_count: number;
}

export interface Idea {
  id: string;
  platform: string;
  title: string;
  prompt: string;
  cierre: string;
  por_que: string;
  style: string;
  subtema: string;
  formato: string;
  voice_mode: string;
  sin_voz: boolean;
}

export interface ModelOption {
  id: string;
  label: string;
  esfuerzos: string[];
}

export interface AgentRoleConfig {
  label: string;
  team: string;
  provider: "claude_code" | "agy" | "auto" | "api";
  model: string;
  effort: string;
  fallback_provider: string;
  fallback_model: string;
  description: string;
  /** Qué necesita para trabajar: web, imagenes, archivos o nada. */
  necesita: string;
}

export interface AgentsConfig {
  auto_failover: boolean;
  default_primary: string;
  default_fallback: string;
  legacy_output_dir: string;
  roles: Record<string, AgentRoleConfig>;
}

export interface RunSummary {
  run: string;
  source: "local" | "archive";
  readonly: boolean;
  title: string;
  format?: string | null;
  platform: string;
  has_video: boolean;
  video?: string | null;
  minis: string[];
  score?: number | null;
  approved?: boolean | null;
  date: string;
  mtime: number;
}

export interface HealthData {
  ok: boolean;
  workspace: string;
  port: number;
  legacy_archive_available: boolean;
  legacy_archive_path?: string | null;
  power: string;
  providers: {
    claude_code: { installed: boolean; path?: string; authenticated: boolean; detail: string };
    agy: { installed: boolean; path?: string; authenticated: boolean; detail: string };
  };
  tools: Record<string, boolean>;
  keys: Record<string, boolean>;
  settings_mode: string;
  llm_backend: string;
}

export type SocialPlatform = "youtube" | "facebook" | "instagram";

export interface SocialConfig {
  auto_scheduler_enabled: boolean;
  global_dry_run: boolean;
  slots: Record<SocialPlatform, string[]>;
}

export interface SocialStatus {
  youtube: {
    configured: boolean;
    has_client_secret: boolean;
    has_token: boolean;
    token_file?: string | null;
    connected: boolean;
    channel_title?: string | null;
    channel_id?: string | null;
    scopes: string[];
    error?: string | null;
  };
  meta: {
    configured: boolean;
    has_page_id: boolean;
    has_page_token: boolean;
    has_instagram_id: boolean;
    page_id?: string | null;
    page_name?: string | null;
    instagram_id?: string | null;
    instagram_username?: string | null;
    connected: boolean;
    error?: string | null;
  };
  config: SocialConfig;
}

export interface CuentaConectada {
  red: string;
  usuario: string;
  enlace: string;
  estado: "conectada" | "sin_revisar" | "error" | "sin_conectar" | "falta";
  detalle: string;
  revisada: string;
  vence: string;
  ultimo: { titulo: string; fecha: string; enlace?: string | null } | null;
  proximo: { titulo: string; fecha: string; enlace?: string | null } | null;
  programados: number;
  fallidos: number;
  error: string;
}

export interface MarcaConectada {
  id: string;
  nombre: string;
  cuentas: CuentaConectada[];
  datos: Record<string, string>;
}

export interface Conexiones {
  marcas: MarcaConectada[];
  claves: { meta: boolean; buffer: boolean; google: boolean };
  revisando: boolean;
  reintentando: boolean;
}

export interface Comentario {
  id: string;
  marca: string;
  red: string;
  video: string;
  enlace: string;
  autor: string;
  texto: string;
  fecha: string;
  likes: number;
  estado: "nuevo" | "enviando" | "revisar" | "respondido" | "ignorado";
  tipo: string;
  sugerencia: string;
  idea: string;
  respuesta?: string;
  guion?: boolean;
}

export interface VideoVisto {
  id: string;
  red: string;
  titulo: string;
  fecha: string;
  enlace: string;
  vistas: number | null;
  likes: number | null;
  comentarios: number | null;
}

export interface Recomendacion {
  id: string;
  marca: string;
  red: string;
  titulo: string;
  por_que: string;
  que_hacer: string;
  prioridad: "alta" | "media" | "baja";
  confianza: "alta" | "media" | "baja";
  estado: "nueva" | "hecha" | "descartada";
}

export interface Comunidad {
  marcas: { id: string; nombre: string; guion: boolean }[];
  comentarios: Comentario[];
  cuentas: { marca: string; red: string; leer: boolean; responder: boolean; falta: string; error: string; fecha: string }[];
  resumen: { marca: string; videos: number; vistas: number; likes: number; comentarios: number; mejor: VideoVisto | null; cuentas: { red: string; usuario: string; seguidores: number; error: string; normal: number; ultimos: VideoVisto[] }[] }[];
  recomendaciones: Recomendacion[];
  recomendado: string;
  revisado: string;
  aviso: string;
  haciendo: "" | "leer" | "sugerir" | "recomendar";
}

export interface SocialRecommendation {
  id: string;
  label: string;
  status: "ok" | "warn" | "fail";
  detail: string;
}

export interface SocialThumbOption {
  rel: string;
  label: string;
  path: string;
  url: string;
}

export interface SocialJob {
  id: string;
  run_name: string;
  source: "local" | "archive";
  platform: SocialPlatform;
  marca?: string;
  mode: "native" | "local";
  scheduled_at: string;
  title: string;
  caption: string;
  caption_length?: number;
  thumb_rel?: string;
  thumb_path?: string | null;
  srt_path?: string | null;
  duration_s?: number | null;
  thumb_applied?: boolean;
  captions_applied?: boolean;
  recommendations?: SocialRecommendation[];
  dry_run: boolean;
  status: "scheduled_native" | "scheduled_local" | "published" | "dry_run" | "failed" | "cancelled";
  attempts: number;
  remote_id?: string | null;
  remote_url?: string | null;
  error?: string | null;
  detail?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SocialPreview {
  platform: SocialPlatform;
  title: string;
  caption: string;
  caption_length: number;
  max_recommended_caption: number;
  shortened_caption: string;
  tags: string[];
  video_path?: string | null;
  thumb_path?: string | null;
  thumb_rel: string;
  thumb_url?: string | null;
  available_thumbs: SocialThumbOption[];
  meme_path?: string | null;
  meme_url?: string | null;
  srt_path?: string | null;
  has_srt: boolean;
  duration_s?: number | null;
  recommendations: SocialRecommendation[];
  warnings: string[];
}
