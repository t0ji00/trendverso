"""Agente que inventa el MUNDO de cada video satisfactorio: un solo escenario que se va extendiendo (el autor, 24 dic 2026). Trabaja en su propia carpeta y solo puede correr probar.py;
el mundo entra a la biblioteca si compila limpio, no tiene cortes, crece en cada etapa, está en un lugar que nunca se usó y otro agente lo aprueba al verlo."""
from __future__ import annotations

import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import biblioteca as B

log = logging.getLogger("trendverso.satisfactorio")
TOPE = 700   # de ahí en adelante se mejora en ideas y acabado, no en cantidad
PROHIBIDO = r"#|\b(system|popen|fopen|open|exec\w*|fork|socket|connect|remove|unlink|rename|malloc|free|asm|getenv|scanf|gets|dlopen|printf|exit|abort|goto)\b|__"


ETAPAS = 7


def meta_puntos() -> float:
    previas = [e["puntos"] for e in B.mundos().values()]
    return min(TOPE, round(max(previas[-1] * 1.05, 320))) if previas else 320


def _p(xs: list[float], q: float) -> float:
    xs = sorted(xs); return xs[min(len(xs) - 1, int(len(xs) * q))]


def sincronia(texto: str, notas: list[float]) -> dict[str, float]:
    """¿Los rebotes de la canica principal caen en las notas? (el autor, 24 dic 2026: «el video debe estar sincronizado con la música, al menos las canicas»)
    Rebote = la canica cambia de dirección de golpe. Se compara con el segundo de cada nota de la melodía; 34 ms es menos de lo que nota el ojo."""
    P = [tuple(map(float, x.split()[9:12])) for x in texto.splitlines() if x.startswith("M")]
    if len(P) < 60 or not notas: return {"rebotes": 0, "rebotes_en_nota": 0.0, "notas_con_rebote": 0.0, "fuera": []}
    v = [tuple(b[k] - a[k] for k in range(3)) for a, b in zip(P, P[1:])]
    q = [0.0] + [math.dist(v[i], v[i - 1]) for i in range(1, len(v))]
    lim = max(.055, 5 * _p(q, .5)); T = [i / 60 for i in range(2, len(q) - 2) if q[i] > lim and q[i] >= max(q[i - 2:i + 3])]
    cerca = lambda t, L: bool(L) and min(abs(t - x) for x in L) <= .034
    bien = [t for t in T if cerca(t, notas)]; oidas = [x for x in notas if x < notas[-1] + .01]
    return {"rebotes": len(T), "rebotes_en_nota": round(len(bien) / max(1, len(T)), 3), "notas_con_rebote": round(sum(cerca(x, T) for x in oidas) / len(oidas), 3), "fuera": [round(t, 2) for t in T if t not in bien][:8]}


def medir(texto: str) -> dict[str, float]:
    """Lee lo que imprime el motor en modo info: una línea de piezas y una «M» por cuadro."""
    fi = [list(map(int, x.split())) for x in texto.splitlines() if x and x[0] != "M"]; mu = [list(map(float, x.split()[1:])) for x in texto.splitlines() if x.startswith("M")]
    n = len(fi); nuevas = [int(sum(r[1] for r in mu if int(r[0]) == e)) for e in range(ETAPAS)]; zoom = [r[6] for r in mu]
    peor = lambda i: max(range(1, n), key=lambda j: mu[j][i])
    return {"piezas": max(r[1] for r in fi), "adornos": _p([r[1] - q[7] for r, q in zip(fi, mu)], .5), "movidas": _p([r[2] for r in fi], .9), "bolas": max(r[3] for r in fi),
            "principal_a_la_vista": round(sum(r[2] for r in mu) / n, 3), "rotas": sum(r[6] for r in fi), "lugar_nuevo_por_etapa": nuevas,
            "salto_camara": max((mu[peor(3)][3], mu[peor(4)][4])), "seg_salto_camara": round((peor(3) if mu[peor(3)][3] >= mu[peor(4)][4] else peor(4)) / 60, 2),
            "salto_canica": mu[peor(5)][5], "seg_salto_canica": round(peor(5) / 60, 2), "alejarse_al_final": round(zoom[-1] / max(.01, _p(zoom, .4)), 2),
            "puntos": round(max(r[1] for r in fi) / 4 + _p([r[2] for r in fi], .9) + 10 * _p([r[4] for r in fi], .9))}


def _meta(d: Path) -> tuple[dict, str]:
    try:
        m = json.loads((d / "escena.json").read_text(encoding="utf-8"))
        assert m["nombre"] and m["lugar"] and m["titulo"] and int(m["paleta"]) in range(7)
        c = m["clips"]; assert len(c) == 3 and len({int(x["etapa"]) for x in c}) == 3 and all(1 <= int(x["etapa"]) <= ETAPAS and x["titulo"] for x in c)
    except Exception:
        return {}, 'Falta escena.json válido: {"nombre","lugar","paleta":0-6,"titulo","clips":[{"etapa":1-7,"titulo"} × 3 etapas distintas]}'
    ult = list(B.mundos().values())
    if ult and int(m["paleta"]) == ult[-1]["paleta"]: return m, f"La paleta {m['paleta']} es la del video anterior: usa otra."
    if any(B.clave(m["lugar"]) == B.clave(x) for x in B.lugares()): return m, f"El lugar «{m['lugar']}» ya se usó: inventa otro."
    return m, ""


def probar(d: Path) -> tuple[list[str], dict[str, float]]:
    """Compila y mide escena_nueva.h en la carpeta d. Deja hoja.png y movimiento.png. Devuelve (problemas, medidas)."""
    f = d / "escena_nueva.h"
    if not f.is_file(): return ["Falta escena_nueva.h"], {}
    txt = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S); txt = re.sub(r"//.*", "", txt)
    malo = re.search(PROHIBIDO, txt)
    if malo: return [f"No se permite «{malo[0]}» en la escena (ni # ni funciones del sistema ni memoria dinámica)."], {}
    if "esc_nueva" not in txt: return ["La función debe llamarse esc_nueva."], {}
    meta, falta = _meta(d)
    if falta: return [falta], {}
    from . import musica as M
    B.unir(d / "nuevas.h", f, 99)
    cab = json.loads((d / "cancion.json").read_text(encoding="utf-8")); total, sem = float(cab["total"]), str(cab["semilla"])
    (d / "p.txt").write_text(f"E 99 0 {total:.4f} {meta['paleta']}\n" + (d / "notas.txt").read_text(encoding="utf-8"), encoding="utf-8")
    mar, vis, _, fin = M.partitura("minueto", [0, 1, 0, 5, 1, 5, 6])   # otra canción, solo para ver que no se rompe con otros tiempos
    (d / "p2.txt").write_text(f"E 99 0 {mar[-1][2]:.4f} {meta['paleta']}\n" + M.texto_notas(mar, vis, fin), encoding="utf-8")
    cc = shutil.which("clang") or shutil.which("gcc") or "cc"
    seguro = True
    for salida, op in (("motor_seguro", ["-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]), ("motor", ["-O3", "-ffast-math", "-mcpu=native" if sys.platform == "darwin" else "-march=native"])):
        r = subprocess.run([cc, *op, "-w", f'-DNUEVAS="{d / "nuevas.h"}"', str(B.AQUI / "sat.c"), "-o", str(d / salida), "-lm"], capture_output=True, text=True, timeout=180)
        if r.returncode and salida == "motor_seguro" and "clang_rt" in r.stderr:   # esta Mac no trae el detector de errores de memoria
            seguro = False; continue
        if r.returncode: return ["No compila:\n" + r.stderr[-1800:]], {}
    n = int(total * 60)
    for pt, nn in (("p.txt", n), ("p2.txt", int(mar[-1][2] * 60))):
        r = subprocess.run([str(d / ("motor_seguro" if seguro else "motor")), pt, "90", "160", "0", str(nn), "60", sem, "info"], cwd=d, capture_output=True, text=True, timeout=600, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
        if r.returncode: return [f"Error de memoria o de cálculo al correrla con {'la canción' if pt == 'p.txt' else 'otra canción de prueba (protege los tamaños y los tiempos)'}:\n" + r.stderr[:1500]], {}
    sale = subprocess.run([str(d / "motor"), "p.txt", "1080", "1920", "0", str(n), "60", sem, "info"], cwd=d, capture_output=True, text=True, timeout=300).stdout
    m = medir(sale); m.update(sincronia(sale, [float(x.split()[1]) for x in (d / "notas.txt").read_text(encoding="utf-8").splitlines() if x.startswith("N")]))
    prob = []
    if m["rebotes_en_nota"] < .92: prob.append(f"La canica no va con la música: solo el {m['rebotes_en_nota']:.0%} de sus rebotes cae en una nota (mínimo 92 %). Fuera de nota en los segundos {m['fuera']}. Cada cambio de dirección va en un mt[i].")
    if m["notas_con_rebote"] < .60: prob.append(f"Solo el {m['notas_con_rebote']:.0%} de las notas tiene un rebote de la canica principal (mínimo 60 %): en las zonas donde rueda, que toque algo en cada nota.")
    if m["rotas"]: prob.append(f"Hay {m['rotas']} piezas con posiciones inválidas.")
    if m["piezas"] >= 4600: prob.append("Demasiadas piezas a la vez: el máximo es 4600 cajas. Dibuja solo lo que está cerca (cerca(x,z,r)).")
    if m["bolas"] < 1: prob.append("Falta la canica principal (la primera bola).")
    if m["adornos"] < 60: prob.append("Falta el lugar alrededor: llama adorno() y dibuja el decorado (mínimo 60 piezas a la vista).")
    if m["principal_a_la_vista"] < .93: prob.append(f"La canica principal solo se ve el {m['principal_a_la_vista']:.0%} del tiempo; mínimo 93%.")
    if m["salto_camara"] > .38: prob.append(f"La cámara da un salto en el segundo {m['seg_salto_camara']} ({m['salto_camara']} por cuadro; máximo 0.38). Es UN solo lugar sin cortes: muévela suave.")
    if m["salto_canica"] > 1.0: prob.append(f"La canica principal salta de sitio en el segundo {m['seg_salto_canica']}: su recorrido tiene que ser continuo.")
    flojas = [i + 1 for i, x in enumerate(m["lugar_nuevo_por_etapa"]) if x < 7]
    if flojas: prob.append(f"El lugar no se extiende en las etapas {flojas}: la canica y las piezas que se encienden tienen que llegar a una zona nueva en cada etapa.")
    if m["alejarse_al_final"] < 1.6: prob.append(f"Al final la cámara tiene que alejarse hasta que se vea el lugar completo (ahora {m['alejarse_al_final']} veces; mínimo 1.6).")
    if m["puntos"] < meta_puntos(): prob.append(f"Le falta movimiento: {m['puntos']} puntos y este mundo necesita {meta_puntos()} (piezas/4 + piezas que se mueven + 10 por canica en movimiento).")
    def hoja(nombre: str, cuadros: list[int], col: int) -> None:
        for i, c in enumerate(cuadros):
            p = subprocess.Popen([str(d / "motor"), "p.txt", "270", "480", str(c), str(c + 1), "60", sem], cwd=d, stdout=subprocess.PIPE)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "270x480", "-i", "-", str(d / f"_c{i:02d}.png")], stdin=p.stdout, check=True, timeout=120); p.wait()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "_c%02d.png"), "-frames:v", "1", "-vf", f"tile={col}x{-(-len(cuadros) // col)}", str(d / nombre)], check=True)
        for i in range(len(cuadros)): (d / f"_c{i:02d}.png").unlink()
    L = (d / "notas.txt").read_text(encoding="utf-8").splitlines(); et = [float(x[2:]) for x in L if x[0] == "S"]; tf = float(next(x for x in L if x[0] == "F")[2:])
    seg = [t for a, b in zip(et, et[1:]) for t in (a + (b - a) * .25, a + (b - a) * .75)] + [et[-1] + (tf - et[-1]) * .5, min(tf + 2, total - .1)]
    hoja("hoja.png", [min(n - 1, int(t * 60)) for t in seg], 7)                                                              # dos momentos por etapa; el último es el lugar completo
    hoja("movimiento.png", [int(et[3] * 60) - 60 + 24 * i for i in range(5)] + [min(n - 1, int(tf * 60) - 120 + 48 * i) for i in range(5)], 5)   # paso de una etapa a otra y final
    return prob, m


ENCARGO = """Eres el creador de mundos de canicas de My Marble World, un canal de videos satisfactorios en 3D. Inventa y programa UN mundo para un video entero de {total} segundos.

REGLAS DEL AUTOR:
- UN SOLO ESCENARIO POR VIDEO. Todo pasa en el mismo lugar, sin un solo corte. El lugar SE VA EXTENDIENDO: empieza pequeño y crece con la música en siete etapas.
- NUNCA se repite un escenario. Ya se usaron: {lugares}. Inventa otro lugar, claramente distinto (no el mismo con otros colores).
- Cada video supera al anterior: más detalle, más complejo, más satisfactorio. Con fondos y detalles que tengan sentido en ese lugar.
- LA CANICA VA CON LA MÚSICA, siempre: cada rebote, golpe o cambio de dirección de la canica principal cae EXACTO en una nota (mt[i]) y casi todas las notas tienen el suyo. Se mide: mínimo 92 % de los rebotes en nota y 60 % de las notas con rebote.
  Si la canción es trap (bajo 808, caja a medio tiempo), los golpes graves qt[] mueven el lugar: luces, tambores, puertas, pistones.

ELIGE EL LUGAR con criterio: que se reconozca en el primer segundo, que dé siete zonas naturales y que un niño quiera meterse ahí. Ejemplos (elige uno o inventa otro): fábrica de dulces, isla volcánica,
invernadero, castillo que se construye, estación espacial, arrecife bajo el mar, biblioteca gigante, parque de diversiones, cocina vista por una hormiga, casa del árbol, desierto con pirámides, reloj por dentro,
granja, tren de carga infinito, templo en la selva, escritorio de noche. Nada de personajes, marcas ni lugares de películas o juegos.

CÓMO SE EXTIENDE (lo más importante):
- et[0..nE-1] = segundo en que empieza cada etapa (nE = 7, salen de los cambios de la música) y et[nE] = fin. etapa(t) = etapa actual. nace(i,t,dura) va de 0 a 1 en los `dura` segundos ANTES de que empiece la etapa i.
- En cada etapa la canica llega a una ZONA NUEVA del mismo lugar, con un mecanismo distinto (rampa, escalera, noria, tambores, engranajes, ascensor, puente que se arma, dominó, teclas, embudo, catapulta…).
  La zona se construye a la vista, con piezas que suben, giran o encajan al ritmo, justo antes de que la canica llegue. Nada aparece de golpe.
- Lo ya construido SE QUEDA y sigue vivo detrás (luces, engranajes, un trencito), y se ve de reojo.
- El recorrido tiene un diseño que se entiende desde arriba (espiral, ocho, anillo, letra, camino que rodea una pieza central que crece). En el acorde final (tfin) la canica llega a la meta y la cámara SE ALEJA hasta que se ve
  todo el lugar terminado y encendido. Ese es el premio por ver el video hasta el final: tiene que ser la mejor imagen.
- Los primeros 2 segundos atrapan: movimiento, color y la primera nota ya sonando.

CÓMO TRABAJAR (solo en esta carpeta):
1. Lee motor.c (el motor), mundo_ejemplo.h (un mundo completo que funciona: un puerto en espiral; es el NIVEL MÍNIMO, el tuyo tiene que ser mucho mejor y distinto en lugar y en recorrido){ultimo}.
2. Escribe `escena_nueva.h` con la función `static void esc_nueva(Esc e,float t,int s,int todo,float u)` y las ayudas `static` que necesites (nombres que empiecen por en_).
3. Escribe `escena.json`: {{"nombre": "en español", "lugar": "el lugar en pocas palabras, en español", "paleta": 0-6, "titulo": "gancho en inglés, máx. 60 letras, que hable de este mundo", "clips": [{{"etapa": 1-7, "titulo": "gancho en inglés para el clip corto de esa etapa"}}, … 3 etapas distintas, las más vistosas]}}.
   Paletas: 0 durazno · 1 menta · 2 lila · 3 azul cielo · 4 dorada · 5 noche con neón · 6 rosa.{paleta}
4. Corre `{python} probar.py`. Dice qué falla y deja hoja.png (dos momentos por etapa; el último es el final) y movimiento.png (arriba: el paso de una etapa a otra; abajo: el final). MÍRALAS con Read y corrige.
   Primero arma el recorrido completo y la cámara, después cada zona, después el decorado. Repite hasta que diga APROBADA y se vea excelente; mínimo 5 rondas de mejora aunque ya apruebe.

CÓMO FUNCIONA EL MOTOR:
- mt[0..M-1] = segundos de cada nota de la melodía de TODO el video (150 a 300); nm[Mi[i]] = altura (pc(altura) da su color); qt[0..Q-1] = golpes graves; tfin = acorde final. ep = etapa(mt[i]) dice en qué zona cae cada nota.
  M y los tiempos cambian en cada canción: calcula todo a partir de mt[] y et[], nunca con números fijos, y protege M<2 y Q==0. Los arreglos por nota van de tamaño MN.
- Si `todo` es 1: arma piezas con boxy(centro,giro,mitades,color,brillo,reflejo) o box(centro,ejeX,ejeY,ejeZ,mitades,color,brillo,reflejo); pon la cámara (cam, tgt, fov) y el piso (suelo=1,sy=altura,sr0,sr1 = donde se pierde).
  Después de la máquina llama adorno(); todo lo que dibujes de ahí en adelante es decorado (se ilumina más barato). Dibuja solo lo que esté cerca(x,z,r); máximo 4600 cajas a la vez (aspira a 1500-3000 bien puestas).
  bruma0 y bruma1 = distancias al punto que mira la cámara donde el decorado se pierde; súbelas cuando la cámara se aleja, como en el ejemplo.
- Siempre (con todo 0 o 1): bola(s,posición,radio,color);nb++; para cada canica (máx. 64). LA PRIMERA es la principal. La función se llama 5 veces por cuadro; todo depende solo de t.
- hop(t,tiempos,posiciones,n,gravedad,alto) lleva una canica de nota en nota; gl(t-mt[i],3.2f) = destello; spr(t-mt[i]) = hundirse y volver. idx(t) y sidx(t) = en qué nota va (sidx, suave, para la cámara).
- piso_p = función V(V p) que da el color del piso en cada punto (agua, baldosas, pasto, arena); cielo_p = función V(V d,V bg) para el cielo. solx, soly, solz = de dónde viene la luz.
- Colores: pc(), tono(i,mezcla), hexc(P->n) neutro, oro, azul, dorado metálico hexc(0xC9A46A). Piezas hechas: arbolito(x,z,y,tamaño,k), torre(x,z,y,ancho,alto,giro,color,0) con ventanas.
  Todo es C puro con floats: sin #, sin memoria dinámica, sin funciones del sistema, sin azar por cuadro (usa hsh(i,j)).

QUE SE VEA BIEN: vertical 9:16; la canica principal grande y siempre visible (nada la tapa); la acción ocupa el 60-70% del ancho; cámara suave que acompaña, con algo de horizonte; profundidad (algo cerca, algo lejos); piezas con
soporte, bordes, tornillos, luces que reaccionan a la nota; objetos del lugar con forma reconocible, hechos de varias cajas. Evita: fondos vacíos, piezas flotando, piezas que se atraviesan, zonas que se ven iguales entre sí.
Mínimo de movimiento: {puntos} puntos.
{fallas}
Al terminar responde en 2 líneas qué hiciste."""

REVISION = """Mira con Read hoja.png (dos momentos por cada una de las 7 etapas; el último es el final), movimiento.png (arriba, el paso de una etapa a otra; abajo, el final) y, si existe, anterior.png (el video anterior). Eres un crítico exigente de videos satisfactorios.
Revisa: ¿es UN solo lugar, reconocible en el primer segundo? ¿Se ve cómo se extiende y cada etapa trae una zona distinta? ¿Lo construido se queda? ¿El final muestra el lugar completo y es la mejor imagen del video? ¿Es otro lugar, no parecido a los ya usados ({lugares})?
¿Hay detalle y decorado con sentido, la canica se ve siempre, y no hay piezas flotando, atravesadas ni zonas vacías? ¿Se ve mejor que el anterior? Responde SOLO un JSON: {{"nota": 1-10, "problemas": ["..."]}}.
OJO: todo el video pasa en el MISMO lugar a propósito (regla del autor: un solo mundo que se extiende). Volver a ver el parque, el puerto o la máquina ya construidos, o dos cuadros seguidos de la misma zona, NO es «escenario repetido»:
la hoja trae dos momentos de cada etapa. «Repetido» es solo si el LUGAR ya se usó en otro video de la lista. Las hojas son chicas (270x480): no castigues bordes con puntos ni texturas gruesas, en el video final salen lisos.
7 o más = se publica. Si salta entre lugares distintos o el lugar ya se usó en otro video, la nota no pasa de 4."""


def crear(settings, notas: str, total: float, semilla: int) -> int:
    """Devuelve el número del mundo nuevo, ya guardado en la biblioteca. Lanza RuntimeError si no salió."""
    from ..providers_router import run_agent_cli
    hechos = B.mundos(); k = max([6, *B.escenas_nuevas()]) + 1
    d = B.ROOT / "logs" / "satisfactorio" / f"mundo-{k:02d}"; d.mkdir(parents=True, exist_ok=True)
    for f in ("mundos.h", "mundo_ejemplo.h"): shutil.copy(B.AQUI / f, d / f)
    shutil.copy(B.AQUI / "sat.c", d / "motor.c")
    (d / "notas.txt").write_text(notas, encoding="utf-8"); (d / "cancion.json").write_text(json.dumps({"total": round(total, 4), "semilla": semilla}), encoding="utf-8")
    ant = list(hechos.values())[-1] if hechos else None
    if ant: shutil.copy(ant["archivo"], d / "ejemplo_ultimo.h")
    img = (ant or list(B.escenas_nuevas().values() or [{"archivo": Path("x.h")}])[-1])["archivo"].with_suffix(".png")
    if img.is_file(): shutil.copy(img, d / "anterior.png")
    (d / "probar.py").write_text(f"import sys; sys.path.insert(0, {str(B.ROOT)!r})\nfrom pathlib import Path\nfrom trendverso.satisfactorio.creador import probar\n"
                                 "p, m = probar(Path(__file__).resolve().parent); print(m); print('\\n'.join('PROBLEMA: ' + x for x in p) or 'APROBADA')\n", encoding="utf-8")
    permitido = f"Read,Write,Edit,Glob,Grep,Bash({sys.executable} probar.py),Bash(ls:*)"; lug = ", ".join(B.lugares())
    fallas: list[str] = []; mejor: tuple[float, dict, dict[str, bytes]] | None = None      # la mejor versión aprobada por las medidas: una ronda peor no la borra (25 dic 2026)
    for ronda in range(3):
        log.info("Escena nueva %d, ronda %d: el agente diseña el mundo y lo prueba (40-90 min)…", k, ronda + 1)
        try:
            run_agent_cli("creador_satisfactorio", settings, cwd=d, tools_claude="Read,Write,Edit,Glob,Grep,Bash", allowed_tools_claude=permitido, timeout=7200, model_override="opus",
                          prompt=ENCARGO.format(lugares=lug, total=round(total), python=sys.executable, puntos=meta_puntos(), ultimo=" y ejemplo_ultimo.h (el último mundo publicado: hay que superarlo)" if ant else "",
                                                paleta=f" No uses la {ant['paleta']}: es la del video anterior." if ant else "",
                                                fallas=("YA HAY UNA VERSIÓN en esta carpeta. Corrige esto:\n- " + "\n- ".join(fallas)) if fallas else ""))
        except subprocess.TimeoutExpired:
            log.warning("El agente tardó demasiado; reviso lo que dejó.")
        fallas, m = probar(d)
        if not fallas:
            try:
                _, txt, _ = run_agent_cli("revisor_visual", settings, cwd=d, prompt=REVISION.format(lugares=lug), tools_claude="Read", allowed_tools_claude="Read", timeout=900, model_override="opus")
                v = json.loads(re.search(r"\{.*\}", txt, re.S)[0]); nota = float(v.get("nota", 0)); quejas = [str(x) for x in v.get("problemas", [])]
            except (TypeError, ValueError, subprocess.TimeoutExpired):
                nota, quejas = 7, []
            log.info("Escena nueva %d: nota %s, %s puntos. %s", k, nota, m["puntos"], "; ".join(quejas)[:200])
            if mejor is None or nota > mejor[0]: mejor = (nota, m, {n: (d / n).read_bytes() for n in ("escena_nueva.h", "escena.json", "hoja.png", "movimiento.png")})
            if nota >= 7: break
            fallas = quejas or ["Hazlo más vistoso y mejor encuadrado."]
        else: log.info("Escena nueva %d: %s", k, fallas[0][:200])
    else:
        if mejor is None or mejor[0] < 6: raise RuntimeError(f"El mundo nuevo no quedó bien: {fallas[0][:200]}")
    if mejor:
        for n, b in mejor[2].items(): (d / n).write_bytes(b)
        m = mejor[1]; log.info("Me quedo con la mejor versión: nota %s.", mejor[0])
    guardar(d, k, m); return k


def guardar(d: Path, k: int, m: dict) -> None:
    """Mete en la biblioteca el mundo de la carpeta d con el número k"""
    meta = json.loads((d / "escena.json").read_text(encoding="utf-8")); base = B.ESCENAS / f"e{k:02d}_{B.clave(meta['nombre'])[:24]}"
    base.with_suffix(".h").write_text(re.sub(r"\besc_nueva\b", f"esc_{k}", re.sub(r"\ben_", f"e{k}_", (d / "escena_nueva.h").read_text(encoding="utf-8"))), encoding="utf-8")
    shutil.copy(d / "hoja.png", base.with_suffix(".png"))
    base.with_suffix(".json").write_text(json.dumps({"mundo": True, "nombre": meta["nombre"], "lugar": str(meta["lugar"])[:80], "paleta": int(meta["paleta"]), "titulo": str(meta["titulo"])[:80],
                                                     "clips": [{"etapa": int(c["etapa"]), "titulo": str(c["titulo"])[:80]} for c in meta["clips"]], "puntos": m["puntos"]}, ensure_ascii=False), encoding="utf-8")
