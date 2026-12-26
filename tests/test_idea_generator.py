"""Generador de ideas: variedad por combinación, filtro de repetidas y ciclo nueva → usada/descartada."""
import json
from unittest.mock import patch

from studio import idea_generator as ig


def test_parecidos():
    assert ig.parecidos("Gastos hormiga: $5 al día son $1,825 al año", "Tus gastos hormiga de $5 al día suman $1,825 al año")
    assert not ig.parecidos("Gastos hormiga: $5 al día son $1,825 al año", "Tu fondo de emergencia puede quedar atrapado 45 días")


def test_combinaciones_variadas(tmp_path):
    for red in ig.REDES:
        c = ig.combinaciones(tmp_path, red, 8)
        assert len(c) == 8 and len({x["formato"] for x in c}) == 8 and len({x["subtema"] for x in c}) == 8
    assert {x["style"] for x in ig.combinaciones(tmp_path, "facebook", 4)} == {"cifra", "riesgo"}
    est = [x["style"] for x in ig.combinaciones(tmp_path, "instagram", 8)]      # Comics: siempre hay anime, y manda el cómic
    assert 2 <= est.count("anime") <= 3 and est.count("marvel") >= 5


def _generar(root, red, ideas):
    with patch("trendverso.llm.ask_json", return_value={"ideas": ideas}) as m:
        return ig.generar_ideas(root, red, 8), m


def _i(t, **k):
    return {"combo": 1, "title": t, "prompt": "p", "cierre": "c", "por_que": "q", **k}


def test_filtra_guarda_y_marca(tmp_path):
    run = tmp_path / "output" / "20261222-x"
    run.mkdir(parents=True)
    (run / "story.json").write_text(json.dumps({"title": "Gastos hormiga: $5 al día son $1,825 al año"}))
    res, m = _generar(tmp_path, "facebook", [
        _i("Tus gastos hormiga de $5 al día suman $1,825 al año"), _i("El garante que pagó una moto que nunca manejó"), _i("El cajero que cobra más que el banco")])
    assert len(res["ideas"]) == 2 and res["repetidas"] == 1
    assert "Gastos hormiga" in m.call_args.kwargs["prompt"]
    a, b = res["ideas"]
    ig.marcar_usada(tmp_path, "facebook", a["title"])
    assert ig.tema_random(tmp_path, "facebook")["title"] == b["title"]
    assert ig.cambiar_estado(tmp_path, "facebook", b["id"], "descartada")
    assert ig.tema_random(tmp_path, "facebook") is None
    # lo usado y lo descartado no se vuelve a proponer
    res2, _ = _generar(tmp_path, "facebook", [_i(a["title"]), _i(b["title"])])
    assert res2["ideas"] == []


def test_youtube_exige_obra_y_no_repite(tmp_path):
    res, _ = _generar(tmp_path, "youtube", [
        _i("Resumen de serie: Silo, nadie sale", obra="Silo"), _i("Una gran serie para hoy"), _i("Resumen de serie: Silo y su secreto", obra="Silo")])
    assert [i["obra"] for i in res["ideas"]] == ["Silo"]
