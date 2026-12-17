"""Evalúa contra el modelo real si el agente elige la herramienta y los argumentos correctos, y publica el resultado.

Corre los casos de tests/evals/casos_seleccion.py con `evaluar_seleccion` (agentflow/evals.py) contra Groq y escribe
docs/evaluacion.md. Solo mide la selección: las herramientas se ejecutan sobre un repositorio en memoria, sin base de
datos. **Consume cuota de Groq**: cada repetición hace una llamada por caso (14 casos).

Uso (GROQ_API_KEY en el entorno o en el .env):
    python scripts/evaluar_seleccion.py                 # 3 repeticiones, escribe docs/evaluacion.md
    python scripts/evaluar_seleccion.py --repeticiones 1 --sin-escribir
"""
import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from dotenv import load_dotenv  # noqa: E402

from agentflow.config import MODELO  # noqa: E402
from agentflow.evals import evaluar_seleccion  # noqa: E402
from agentflow.llm.base import ErrorLLM  # noqa: E402
from agentflow.tools.registry import RegistroHerramientas  # noqa: E402
from tests.evals.casos_seleccion import CASOS  # noqa: E402
from tests.fakes import HOY, RepoFalso  # noqa: E402

DESTINO = RAIZ / "docs" / "evaluacion.md"


class _Pausado:
    """Espacia las llamadas para no chocar con el límite por minuto de la capa gratuita."""

    def __init__(self, llm, pausa_s: float):
        self._llm, self._pausa, self.llamadas = llm, pausa_s, 0

    def chat(self, *args):
        if self.llamadas:
            time.sleep(self._pausa)
        self.llamadas += 1
        return self._llm.chat(*args)


def _pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f} %" if total else "-"


def informe_markdown(rondas, modelo: str, fecha: str) -> str:
    total = sum(r.total for r in rondas)
    herr = sum(r.herramienta_correcta for r in rondas)
    args = sum(r.argumentos_correctos for r in rondas)
    lineas = [
        "# Evaluación de selección de herramientas",
        "",
        f"Modelo `{modelo}` (Groq), {len(rondas)} {'repetición' if len(rondas) == 1 else 'repeticiones'} de {len(CASOS)} "
        f"preguntas, ejecutada el {fecha}. "
        f"Fecha de referencia de las preguntas: {HOY.isoformat()}.",
        "",
        "Mide si el modelo elige la herramienta esperada y si sus argumentos, ya validados por Pydantic, son exactamente "
        "los esperados (periodo, orden, límite). No mide la redacción de la respuesta: las cifras las calcula el código "
        "y las revisa el verificador. Casos: `tests/evals/casos_seleccion.py`; arnés: `agentflow/evals.py`; script: "
        "`scripts/evaluar_seleccion.py`.",
        "",
        "| Medida | Aciertos | Porcentaje |",
        "|---|---|---|",
        f"| Herramienta correcta | {herr} de {total} | {_pct(herr, total)} |",
        f"| Herramienta y argumentos correctos | {args} de {total} | {_pct(args, total)} |",
        "",
    ]
    fallos = [f for r in rondas for f in r.fallos]
    if fallos:
        lineas += ["## Fallos", ""] + [f"- {f}" for f in fallos] + [""]
    else:
        lineas += ["Sin fallos.", ""]
    return "\n".join(lineas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repeticiones", type=int, default=3)
    parser.add_argument("--pausa", type=float, default=2.5, help="segundos entre llamadas")
    parser.add_argument("--sin-escribir", action="store_true", help="solo muestra el informe")
    a = parser.parse_args()

    load_dotenv(RAIZ / ".env")
    clave = os.getenv("GROQ_API_KEY")
    if not clave:
        print("Falta GROQ_API_KEY.")
        return 2
    from agentflow.llm.groq_client import GroqLLM

    llm = _Pausado(GroqLLM(clave), a.pausa)
    registro = RegistroHerramientas(RepoFalso())
    rondas = []
    try:
        for i in range(a.repeticiones):
            rondas.append(evaluar_seleccion(llm, registro, CASOS, HOY))
            print(f"Repetición {i + 1}: {rondas[-1].argumentos_correctos}/{rondas[-1].total} completas")
    except ErrorLLM as error:
        print(f"El proveedor falló ({error.codigo}) tras {llm.llamadas} llamadas; no se escribe un informe parcial.")
        return 1

    texto = informe_markdown(rondas, MODELO, datetime.now(timezone.utc).date().isoformat())
    print(texto)
    if not a.sin_escribir:
        DESTINO.write_text(texto, encoding="utf-8")
        print(f"Escrito {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
