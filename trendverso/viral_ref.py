"""Análisis del video viral REAL que vamos a replicar (10 dic 2026, idea tomada de OpenMontage).
Descarga el video de referencia (solo para analizarlo, nunca se publica), mide sus cortes y ritmo, saca una hoja
de cuadros y transcribe lo que dice. El resultado va al guionista y al animador para que repliquen el ritmo real."""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

from .config import ROOT

log = logging.getLogger("trendverso.viral_ref")
_FALLOS: list[str] = []


def _avisar(run_dir: Path) -> None:
    """Freddy (10 dic 2026): si yt-dlp falla, avisarle. Notificación del Mac + logs/avisos_ytdlp.md."""
    from datetime import datetime
    txt = f"## {datetime.now():%Y-%m-%d %H:%M} — {run_dir.name}\n" + "\n".join(f"- {x}" for x in _FALLOS) + "\n\n"
    with open(ROOT / "logs" / "avisos_ytdlp.md", "a", encoding="utf-8") as fh:
        fh.write(txt)
    try:
        subprocess.run(["osascript", "-e", 'display notification "No pude descargar el video viral de referencia; el video sigue con la descripción." with title "Trendverso: yt-dlp falló"'],
                       timeout=10, capture_output=True)
    except Exception:
        pass


def _descargar(url: str, dest: Path) -> Path | None:
    py = ROOT / ".venv-voz" / "bin" / "python"
    from .agents.crew import _ensure
    _ensure(py, ["yt-dlp"])
    out = dest / "ref.%(ext)s"
    # 16 dic 2026: YouTube exige un intérprete de JavaScript (deno) para yt-dlp; sin él faltan los formatos y falla.
    import shutil as _sh
    deno = next((d for d in (_sh.which("deno"), str(Path.home() / ".deno/bin/deno"), "/opt/homebrew/bin/deno", "/usr/local/bin/deno") if d and Path(d).exists()), None)
    js = ["--js-runtimes", f"deno:{deno}", "--remote-components", "ejs:github"] if deno else []
    r = subprocess.run([str(py), "-m", "yt_dlp", "-q", "--no-playlist", "--max-filesize", "150M", *js,
                        "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4",
                        "--match-filter", "duration < 240", "-o", str(out), url],
                       capture_output=True, text=True, timeout=300)
    f = next(iter(sorted(dest.glob("ref.*"))), None)
    if r.returncode != 0 or f is None:
        err = [l for l in (r.stderr or "").splitlines() if l.startswith("ERROR")] or [(r.stderr or "sin salida").strip()[-200:]]
        log.warning("yt-dlp FALLÓ con %s (%s)%s", url, err[-1][:240], "" if deno else " [sin deno: ejecuta scripts/_Instalar deno.command]")
        _FALLOS.append(f"{url}: {(r.stderr or 'sin salida').strip()[-200:]}")
        return None
    return f


def _cortes(f: Path) -> list[float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-vf", "select='gt(scene,0.20)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True, timeout=300)
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def _duracion(f: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def analizar(run_dir: Path, urls: list[str]) -> str:
    """Devuelve una línea «Desglose del video viral (MEDIDO…)» para el resumen del investigador, o "" si no se pudo."""
    dest = run_dir / "viral_ref"
    dest.mkdir(exist_ok=True)
    _FALLOS.clear()
    # 15 dic 2026: el investigador a veces deja páginas de estadísticas (vidIQ, hooked.so…) en vez de videos;
    # yt-dlp no las puede bajar. Solo se intentan enlaces que son de un video concreto.
    import re as _re
    _VIDEO = _re.compile(r"(youtube\.com/(watch|shorts/)|youtu\.be/|tiktok\.com/.+/video/|instagram\.com/(reel|reels|p)/|facebook\.com/(reel|watch|.+/videos/)|fb\.watch/)")
    descartadas = [u for u in urls if u and u.startswith("http") and not _VIDEO.search(u)]
    if descartadas:
        log.info("Video viral: descarto %d enlace(s) que no son de un video: %s", len(descartadas), ", ".join(descartadas)[:300])
    urls = [u for u in urls if u and u.startswith("http") and _VIDEO.search(u)][:3]
    if not urls:
        log.info("Video viral: el investigador no dejó enlaces para analizar.")
    for url in urls:
        f = _descargar(url, dest)
        if not f:
            continue
        dur = _duracion(f)
        cortes = _cortes(f)
        plano = round(dur / (len(cortes) + 1), 2) if dur else 0
        en3 = sum(1 for c in cortes if c <= 3)
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf", "fps=1/2,scale=180:320,tile=8x4",
                            "-frames:v", "1", str(dest / "hoja_viral.jpg")], check=True, timeout=120)
        except Exception:
            pass
        texto = ""
        try:
            from .providers.voices import ear_texts
            wav = dest / "ref.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-ac", "1", "-ar", "16000", str(wav)], check=True, timeout=120)
            t = ear_texts([wav])
            texto = " ".join(str(v.get("texto", v) if isinstance(v, dict) else v) for v in t.values())[:700]
        except Exception as e:
            log.info("Video viral: sin transcripción (%s)", str(e)[:120])
        datos = {"url": url, "duracion": round(dur, 1), "cortes": cortes, "plano_medio_s": plano,
                 "cortes_primeros_3s": en3, "transcripcion": texto}
        (dest / "analisis.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            f.unlink()   # no guardamos el video ajeno; solo el análisis y la hoja de cuadros
        except Exception:
            pass
        log.info("Video viral analizado: %s — %.0f s, %d cortes (uno cada %.1f s), %d en los 3 primeros s.",
                 url, dur, len(cortes), plano, en3)
        return (f"\nDesglose del video viral (MEDIDO del video real {url}): dura {dur:.0f} s, {len(cortes)} cortes, "
                f"un corte cada {plano:.1f} s, {en3} cortes en los 3 primeros segundos; tiempos de corte (s): "
                + ", ".join(str(c) for c in cortes[:40]) + (f". Lo que dice: «{texto[:500]}»" if texto else "")
                + ". REPLICA este ritmo de cortes y la estructura del gancho (con nuestro tema y datos).")
    if _FALLOS:
        _avisar(run_dir)
    return ""
