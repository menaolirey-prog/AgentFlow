"""El informe de scripts/evaluar_seleccion.py se arma con un LLM simulado: ninguna llamada a Groq."""
import importlib.util
from pathlib import Path

from agentflow.evals import evaluar_seleccion
from agentflow.tools.registry import RegistroHerramientas
from tests.evals.casos_seleccion import CASOS
from tests.fakes import HOY, RepoFalso
from tests.unit.test_evaluacion_seleccion import LLMOraculo, LLMTorpe

_ruta = Path(__file__).resolve().parents[2] / "scripts" / "evaluar_seleccion.py"
_spec = importlib.util.spec_from_file_location("evaluar_seleccion", _ruta)
script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(script)


def _ronda(llm):
    return evaluar_seleccion(llm, RegistroHerramientas(RepoFalso()), CASOS, HOY)


def test_informe_sin_fallos():
    texto = script.informe_markdown([_ronda(LLMOraculo()), _ronda(LLMOraculo())], "modelo-x", "2026-12-17")
    n = 2 * len(CASOS)
    assert f"| Herramienta correcta | {n} de {n} | 100 % |" in texto
    assert f"| Herramienta y argumentos correctos | {n} de {n} | 100 % |" in texto
    assert "Sin fallos." in texto and "`modelo-x`" in texto


def test_informe_lista_los_fallos():
    texto = script.informe_markdown([_ronda(LLMTorpe())], "modelo-x", "2026-12-17")
    assert "## Fallos" in texto and "esperaba" in texto
