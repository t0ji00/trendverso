import json
from datetime import datetime, timedelta
from studio import progreso_3d as P


def _res(estado, segs):
    return {"alive": True, "recs": [{"lvl": "alta", "txt": "⚠️ Editor lleva 113m 00s (esperado ~70m)."}], "current": "editor",
            "steps": [{"key": "guionista", "label": "Guionista", "avg": 130, "state": "listo", "resumed": True},
                      {"key": "editor", "label": "Editor", "avg": 4200, "state": estado, "secs": segs, "overdue": True},
                      {"key": "miniatura", "label": "Miniatura", "avg": 430, "state": "pendiente"}, {"key": "publish", "label": "P", "avg": 5, "state": "manual"}]}


def _ev(t0, *filas):
    return [{"t": t0 + timedelta(minutes=m), "who": "trendverso.video3d", "msg": x} for m, x in filas]


def test_dibujo_usa_los_cuadros(tmp_path):
    import os
    t0 = datetime(2026, 12, 24, 15, 33); ahora = t0 + timedelta(minutes=113)
    ev = _ev(t0, (0, "Editor → VoiceGenerator"), (18, "Video 3D completo: 100.6 s. El agente…"), (73, "Video 3D: dibujando 2 tomas (2-3 h)…"))
    c = tmp_path / "video3d" / "cuadros"; c.mkdir(parents=True)
    (tmp_path / "video3d" / "tomas.json").write_text(json.dumps({"T01": [0, 50], "T02": [50, 100]}))
    for i in range(750):
        p = c / f"f{i:05d}.jpg"; p.write_bytes(b""); os.utime(p, ((ahora - timedelta(minutes=1)).timestamp(),) * 2)
    r = P.ajustar(_res("en_curso", 113 * 60), ev, t0, ahora, tmp_path)
    assert P.es_3d(ev) and r["current"] == "dibujo3d" and [s["state"] for s in r["steps"]][1:5] == ["listo", "listo", "en_curso", "pendiente"]
    assert 120 * 60 < r["remaining"] < 160 * 60 and 35 < r["progress_pct"] < 60      # 25 % en 40 min → faltan unas 2 h más el montaje
    assert not any("Editor lleva" in x["txt"] for x in r["recs"])


def test_antes_del_editor_cuenta_las_cuatro_partes():
    t0 = datetime(2026, 12, 24, 15, 33); r = P.ajustar(_res("pendiente", None), [], t0, t0)
    assert r["remaining"] > 3.5 * 3600 and len(r["steps"]) == 7


def test_terminado():
    t0 = datetime(2026, 12, 24, 15, 33); x = _res("listo", 14000); x["finished"] = True; x["progress_pct"] = 100; x["eta"] = None
    r = P.ajustar(x, [], t0, t0)
    assert r["progress_pct"] == 100 and r["eta"] is None and all(s["state"] == "listo" for s in r["steps"][1:5])
