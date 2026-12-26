"""Películas y series en DOS PARTES (el autor, 24 dic 2026: «hagamos dos partes para que duren menos»).

- La parte 1 se produce como siempre. Al terminar bien, deja la parte 2 de primera en la cola (logs/temas/000-…-parte2.txt).
- La parte 2 corre con `python -m trendverso.partes`: reutiliza la investigación, sabe qué se contó y mantiene personajes y estilo.
- «VIDEO ÚNICO» en el tema = una sola parte. La marca queda en parte.json dentro de cada carpeta."""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
log = logging.getLogger("trendverso.partes")


def _j(f: Path, d=None):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return d


def datos(run: Path) -> dict:
    return _j(Path(run) / "parte.json", {}) or {}


def actual() -> int:
    v = os.getenv("TV_PARTE", "")
    return int(v) if os.getenv("TV_PLATAFORMA") == "youtube" and v in ("1", "2") else 0


def iniciar(run: Path) -> None:
    """Video nuevo de cine: es la parte 1, salvo que el tema pida VIDEO ÚNICO."""
    if os.getenv("TV_PLATAFORMA") != "youtube" or os.getenv("TV_PARTE") == "0":
        return
    nf = os.getenv("TV_NICHO_FILE", "")
    if nf and Path(nf).is_file() and "VIDEO ÚNICO" in Path(nf).read_text(encoding="utf-8", errors="ignore"):
        os.environ["TV_PARTE"] = "0"
        return
    os.environ["TV_PARTE"] = "1"
    (Path(run) / "parte.json").write_text(json.dumps({"parte": 1}), encoding="utf-8")


def retomar(run: Path) -> None:
    d = datos(run)
    if d.get("parte"):
        os.environ["TV_PARTE"] = str(d["parte"])
        if d.get("de"):
            os.environ["TV_PARTE_DE"] = str(ROOT / "output" / d["de"])
    else:
        os.environ["TV_PARTE"] = "0"


def lineas(run: Path) -> list[str]:
    s = _j(Path(run) / "story.json", {}) or {}
    return [l.get("text", "") for sc in s.get("scenes", []) for l in sc.get("lines", []) if l.get("text")]


def regla() -> str:
    n = actual()
    if not n:
        return ""
    comun = ("PELÍCULA O SERIE EN DOS PARTES (el autor, 24 dic 2026; manda sobre cualquier otra duración, reparto o cierre de Cine y sobre la regla de cerrar cada video con la enseñanza explicada). Son DOS videos cortos de la misma obra, cada uno de 60 a 70 s, "
             "112-126 palabras y 6-8 escenas. Los dos dicen el NOMBRE de la obra en la primera frase, llevan «(Parte 1)» o «(Parte 2)» en el título, el texto «PARTE 1» o «PARTE 2» bien "
             "legible en pantalla durante los primeros 3 s y en la miniatura. Quien llega solo a uno sabe de qué obra se habla y qué pasa. Siguen sin revelar el final ni los giros de la obra. ")
    if n == 1:
        return comun + (
            "ESTE VIDEO ES LA PARTE 1: EL DILEMA. Quién es el protagonista, qué quiere y qué lo pone contra la pared. La tensión sube hasta la decisión difícil y el video corta JUSTO AHÍ. "
            "FINAL OBLIGATORIO (el autor, 24 dic 2026): SIEMPRE termina en un PROBLEMA INCOMPLETO que deja una DUDA concreta y crea la necesidad de buscar el segundo video. Se arma así: (1) aparece un "
            "problema que complica lo que parecía la salida («podía pagar la deuda o salvar a su hermana; y entonces descubrió que ya no le quedaba tiempo para las dos»); (2) se dice la duda en una frase corta "
            "que nombre lo que falta saber («hay un detalle que cambia toda la decisión»); (3) se corta sin responder. La duda nace de un hecho real y verificado de la obra, es específica "
            "(nada de «¿qué pasará?» ni «no vas a creer lo que sigue») y es una que la PARTE 2 SÍ puede responder sin revelar el final ni los giros: por qué esa decisión es tan difícil, qué error comete, qué detalle lo cambia todo. "
            "Prohibido cerrar con la enseñanza explicada, con una conclusión, un consejo o una frase que suene a final. La imagen también queda a medias: una acción que se detiene, una puerta sin abrir, un objeto sin revelar. "
            "La enseñanza se abre en el gancho y aquí se da la primera pista útil, para que quien solo vea esta parte también se lleve algo; la explicación "
            "completa se guarda. ORDEN DEL CIERRE: problema incompleto, duda, «¿qué harías tú?» aplicado a ese dilema y, como última frase, una invitación que une la duda con el segundo video («la respuesta está en la "
            "parte dos; síguenos en nuestras redes sociales para verla»). No digas el día ni la hora en que sale. No resumas lo que vendrá ni prometas contar el final de la obra.")
    p1 = Path(os.getenv("TV_PARTE_DE", ""))
    voz = " ".join(lineas(p1))[:2600] if p1.is_dir() else ""
    return comun + (
        "ESTE VIDEO ES LA PARTE 2: QUÉ NOS ENSEÑA. Abre con un gancho propio y, en UNA frase de como mucho 15 palabras, recuerda el dilema de la parte 1 para quien llega nuevo. RESPONDE LA DUDA que dejó abierta la parte 1, con claridad y antes de la mitad del video: quien vino por ella no se puede ir sin respuesta. Después explica la "
        "enseñanza con dos razones apoyadas en hechos verificados de la obra, un ejemplo de la vida diaria y qué hacer. No repitas frases, chistes ni la pregunta de la parte 1. CIERRE: la enseñanza en una "
        "frase, una pregunta distinta para comentar y síguenos en nuestras redes sociales. No anuncies una parte tres. Usa los MISMOS personajes (nombre, ropa, pelo), lugares y paleta de la parte 1."
        + (f"\nLO QUE SE DIJO EN LA PARTE 1 (título: «{(_j(p1 / 'story.json', {}) or {}).get('title', '')}»): {voz}" if voz else ""))


def control() -> str:
    """Comprobación del final para el Corrector de guion (antes de grabar la voz)."""
    n = actual()
    if n == 1:
        return ("CONTROL OBLIGATORIO, PARTE 1: lee las últimas 3-4 frases. ¿Queda un PROBLEMA INCOMPLETO y una DUDA concreta, sacada de la obra, que obligue a buscar la parte dos? Si el problema se resuelve, "
                "si se explica la enseñanza completa, si suena a conclusión o la duda es genérica («¿qué pasará?»), REESCRIBE esas frases usando solo datos que ya están en el guion. No es un «cierre flojo»: que quede "
                "abierto es lo que se busca. La última frase une la duda con la parte dos. Si no se puede lograr, la nota no pasa de 5.\n\n")
    if n == 2:
        return ("CONTROL OBLIGATORIO, PARTE 2: ¿responde con claridad, antes de la mitad, la duda con la que terminó la parte 1 (está en tus órdenes)? Si no, corrígelo con datos que ya están en el guion.\n\n")
    return ""


def titular(run: Path, story=None) -> None:
    """Asegura «(Parte N)» en el título del guion y en las descripciones."""
    n = actual()
    if not n:
        return
    def pon(t: str, tope: int) -> str:
        t = re.sub(r"\s*[-–—|·:]?\s*[\(\[]?\bparte\s*(?:[12]|uno|dos)\b[\)\]]?", "", t or "", flags=re.I).strip()
        tag = re.search(r"\s*(#\w+\s*)+$", t)
        cola = tag.group(0).strip() if tag else ""
        base = (t[:tag.start()] if tag else t).rstrip(" .")
        fin = f" (Parte {n})" + (f" {cola}" if cola else "")
        if len(base) + len(fin) > tope:
            base = base[:tope - len(fin) - 1].rsplit(" ", 1)[0].rstrip(" ,;:¿¡") + "…"
        return base + fin
    f = Path(run) / "story.json"
    s = _j(f)
    if s:
        s["title"] = pon(s.get("title", ""), 95)
        f.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        if story is not None:
            story.title = s["title"]
    f = Path(run) / "descripciones.json"
    d = _j(f)
    if d:
        if d.get("youtube_titulo"):
            d["youtube_titulo"] = pon(d["youtube_titulo"], 95)
        for k in ("facebook", "instagram", "youtube_descripcion", "tiktok"):
            if d.get(k) and not re.search(rf"\bparte\s*({n}|{'uno' if n == 1 else 'dos'})\b", d[k], re.I):
                d[k] = f"Parte {n} de 2. {d[k]}"
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def crear_segunda(run: Path) -> None:
    """Al terminar la parte 1, la parte 2 entra de primera en la cola."""
    run = Path(run)
    if datos(run).get("parte") != 1:
        return
    if (run / "retener.txt").exists():
        log.warning("La parte 1 quedó retenida: no pongo la parte 2 en la cola.")
        return
    if (run / "parte2.txt").exists():
        return
    t = (_j(run / "story.json", {}) or {}).get("title", run.name)
    t = re.sub(r"\s*\(Parte 1\)", "", t)
    f = ROOT / "logs" / "temas" / f"000-youtube-{re.sub(r'[^a-z0-9]+', '-', t.lower())[:40].strip('-')}-parte2.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"[YOUTUBE] TEMA FIJO: {t} (Parte 2).\nPARTE 2 DE: {run.name}\nVOZ: normal\n", encoding="utf-8")
    log.info("Parte 1 lista. La parte 2 va de primera en la cola: %s", f.name)


def fecha_minima(run: Path, red: str, jobs: list[dict]):
    """La parte 2 nunca sale antes que la parte 1 en la misma red."""
    d = datos(run)
    if d.get("parte") != 2:
        return None
    a = [j["scheduled_at"] for j in jobs if j.get("run_name") == d.get("de") and j.get("platform") == red and j.get("status") not in ("cancelled", "failed")]
    return datetime.fromisoformat(max(a)) if a else None


def _preparar(nf: Path) -> tuple[Path, str]:
    m = re.search(r"PARTE 2 DE:\s*(\S.*)", nf.read_text(encoding="utf-8"))
    p1 = ROOT / "output" / m.group(1).strip()
    if not p1.is_dir():
        raise SystemExit(f"No encuentro la parte 1: {p1.name}")
    ya = p1 / "parte2.txt"
    d = ROOT / "output" / ya.read_text(encoding="utf-8").strip() if ya.exists() else None
    if d and d.is_dir() and not (d / "video.mp4").exists():      # se cortó: sigue donde quedó
        paso = "montaje" if (d / "audio" / "mix.wav").exists() and (d / "storyboard.json").exists() else "editor" if (d / "revision_guion.json").exists() else "productor"
        return d, paso
    base = re.sub(r"-?parte-?1?$", "", re.sub(r"^\d{8}-\d{6}-", "", p1.name))
    d = ROOT / "output" / f"{datetime.now():%Y%m%d-%H%M%S}-{base[:40].strip('-')}-parte-2"
    d.mkdir(parents=True)
    for n in ("pick.json", "investigacion.json", "trends.json", "plataforma.txt", "marca.txt"):
        if (p1 / n).exists():
            shutil.copy(p1 / n, d / n)
    (d / "parte.json").write_text(json.dumps({"parte": 2, "de": p1.name}, ensure_ascii=False), encoding="utf-8")
    ya.write_text(d.name + "\n", encoding="utf-8")
    return d, "productor"


def referencias(run: Path, destino: Path) -> str:
    """Para el animador de la parte 2: el código, la hoja y los personajes de la parte 1."""
    d = datos(run)
    if d.get("parte") != 2:
        return ""
    p1, out = ROOT / "output" / d["de"], destino / "parte1"
    out.mkdir(parents=True, exist_ok=True)
    for f in [p1 / "libre_Actual.tsx", p1 / "hoja_contacto.jpg", p1 / "video3d" / "guion.py", *(p1 / "libre_src").glob("*.ts*")]:
        if f.is_file():
            shutil.copy(f, out / f.name)
    return (f"\nESTE VIDEO ES LA PARTE 2 de otro ya terminado. En {out} están su hoja de cuadros (hoja_contacto.jpg, mírala con Read) y su código. Reutiliza los MISMOS personajes, ropa, lugares y paleta: "
            "copia esas piezas y dales acciones y encuadres nuevos. No repitas escenas enteras.\n")


def main() -> int:
    from . import __main__ as M
    d, paso = _preparar(Path(os.environ["TV_NICHO_FILE"]))
    p1 = ROOT / "output" / datos(d)["de"]
    if (p1 / "video3d").is_dir():
        os.environ["TV_3D_COMPLETO"] = "1"
    else:
        a = (p1 / "animacion.txt").read_text(encoding="utf-8").strip() if (p1 / "animacion.txt").exists() else ""
        if a.startswith("hf:"):
            os.environ["ANIMACION"] = a.replace(" ", "")
    return M.main(["--live", "--resume", str(d), "--from", paso, "--until", "evaluador"])


if __name__ == "__main__":
    sys.exit(main())
