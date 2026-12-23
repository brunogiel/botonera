#!/usr/bin/env python3
"""Pruebas del campo `critica` de armar.py (card crítica). Sin red ni Supabase: arma en una carpeta temporal.

  python3 -B tests/prueba_critica.py
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skill"
ITEM = {"n": 1, "titulo": "Subir el presupuesto de la campaña", "contexto": "El actual se agota a media tarde.", "reco": "va",
        "reco_motivo": "Las consultas de la tarde se pierden.", "accion_va": "Subirlo", "accion_no_va": "Dejarlo igual",
        "antecedentes": ["Se agotó tres días seguidos."], "si_no_decidis": "Sigue como está.",
        "impacto": {"positivo": "Más horas al aire.", "negativo": "Sale más plata."}, "aplicar": {"va": "Subir.", "no_va": "Nada."}}
TEXTOS = {"plata": "mueve plata", "rumbo": "cambia el rumbo", "compromete": "compromete hacia afuera",
          "sinvuelta": "sin vuelta atrás", "base": "cambia la lógica de la base", "clientes": "cambia a quién se atiende"}


def armar(modo="--inline", **campos):
    it = copy.deepcopy(ITEM)
    it.update(campos)
    d = {"titulo": "Prueba", "fecha": "2026-12-23", "clave": "prueba-critica", "contexto": "Prueba del campo.",
         "origen": {"sesion_titulo": "Prueba", "skill": "botonera", "categoria": "trabajo"}, "items": [it]}
    with tempfile.TemporaryDirectory() as t:
        j, h = Path(t) / "d.json", Path(t) / "salida"
        j.write_text(json.dumps(d, ensure_ascii=False), encoding="utf8")
        r = subprocess.run([sys.executable, "-B", str(SKILL / "armar.py"), modo, str(j), str(h)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr, h.read_text(encoding="utf8") if h.exists() else ""


class Critica(unittest.TestCase):
    def test_sin_el_campo_sale_igual_que_antes(self):
        for accent, rotulo in ((None, ""), ("danger", " · ojo"), ("warning", " · sensible")):
            cod, sal, html = armar(**({"accent": accent} if accent else {}))
            self.assertEqual(cod, 0, sal)
            self.assertNotIn("crítica", html)
            self.assertIn(rotulo, html)

    def test_uno_y_dos_motivos(self):
        for c in (["plata"], ["rumbo", "compromete"], ["base", "clientes"], ["sinvuelta"]):
            cod, sal, html = armar(critica=c, accent="danger")
            self.assertEqual(cod, 0, sal)
            self.assertIn(" · crítica: " + " y ".join(TEXTOS[x] for x in c), html)
            self.assertNotIn(" · ojo", html)

    def test_lo_que_no_vale(self):
        for c in ([], "plata", ["inventado"], ["plata", "plata"], ["plata", "rumbo", "base"], [1], True):
            cod, sal, _ = armar(critica=c)
            self.assertEqual(cod, 1, f"{c!r} tenía que fallar")
            self.assertIn("'critica'", sal)

    def test_no_va_en_una_revision(self):
        it = {"tipo": "revision", "hice": "Algo.", "verifique": "Algo.", "mirar": "Algo.", "link": "https://ejemplo.com", "critica": ["plata"]}
        it.update({k: None for k in ("reco", "reco_motivo", "accion_va", "accion_no_va", "antecedentes", "si_no_decidis", "impacto", "aplicar")})
        cod, sal, _ = armar(**it)
        self.assertEqual(cod, 1, sal)
        self.assertIn("'critica'", sal)

    def test_llega_a_la_version_facil(self):
        cod, sal, doc = armar("--artifact", critica=["base"])
        self.assertEqual(cod, 0, sal)
        self.assertEqual(json.loads(doc)["items"][0]["critica"], ["base"])

    def test_los_motivos_son_los_mismos_en_todos_lados(self):
        sys.path.insert(0, str(SKILL))
        sys.dont_write_bytecode = True
        import armar as m
        self.assertEqual(m.CRITICA, TEXTOS)
        for ruta, marca in ((SKILL / "plantilla.html", "const CRITICA = "), (REPO / "web/index.html", "var CRIT_MOTIVOS = "),
                            (SKILL / "facil/pagina.html", "var CRIT_MOTIVOS = ")):
            linea = next((l for l in ruta.read_text(encoding="utf8").splitlines() if l.startswith(marca)), "")
            self.assertEqual(dict(re.findall(r"(\w+): '([^']+)'", linea)), m.CRITICA, ruta.name)
        doc = (SKILL / "SKILL.md").read_text(encoding="utf8").split("### Card crítica", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(re.findall(r"^- \*\*`(\w+)`\*\*", doc, re.M), list(m.CRITICA))


if __name__ == "__main__":
    unittest.main()
