from datetime import datetime, timedelta
from studio import progreso_canicas as P


def _ev(*filas):
    t0 = datetime(2026, 12, 23, 23, 3)
    return [{"t": t0 + timedelta(minutes=m), "who": "trendverso.satisfactorio", "msg": x} for m, x in filas], t0


def test_en_imagen_sin_aviso_del_investigador():
    ev, t0 = _ev((0, "Música: Canon in D · 74.0 s · escenas [0]"), (0, "Música lista."), (6, "Imagen: 5 de 37 partes"))
    r = P.ajustar({"alive": True, "recs": [{"lvl": "alta", "txt": "⚠️ Investigador lleva 17m"}]}, ev, t0, t0 + timedelta(minutes=8))
    assert P.es_canicas(ev) and r["current"] == "imagen" and r["overdue_step"] is None
    assert not any("lleva" in x["txt"] for x in r["recs"]) and "Canon in D" in r["info"]["title"]
    assert [s["state"] for s in r["steps"]][:3] == ["listo", "omitido", "en_curso"]


def test_escena_nueva_y_final():
    ev, t0 = _ev((0, "Escena nueva 8, ronda 1: el agente la diseña y la prueba (20-50 min)…"))
    assert P.ajustar({"alive": True}, ev, t0, t0 + timedelta(minutes=20))["current"] == "escena"
    ev, t0 = _ev((0, "Música: X · 70 s · e"), (0, "Música lista."), (9, "Imagen: 37 de 37 partes"), (12, "Video listo: 74.0 s"), (13, "Resultado en: x"))
    r = P.ajustar({"finished": True, "info": {}}, ev, t0, t0 + timedelta(minutes=14)); assert r["progress_pct"] == 100 and r["current"] is None
