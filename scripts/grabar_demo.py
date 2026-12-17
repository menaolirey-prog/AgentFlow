"""Graba los datos de la demo pública (frontend/src/demo/grabacion.json) desde la base con datos ficticios.

Nada de la demo se escribe a mano: cada respuesta sale de las herramientas reales (`RegistroHerramientas`) y de la
plantilla determinista (`plantilla_respaldo`), y cada reporte de `construir_reporte` / `escribir_csv`, ejecutados
contra PostgreSQL con las migraciones 000-006 (solo ventas `es_demo = true`). El modelo de lenguaje NO participa:
la demo muestra qué herramienta y periodo se eligieron para cada pregunta y la respuesta que arma el código.

Uso (rol de la aplicación por las variables DB_* habituales):
    python scripts/grabar_demo.py               # reescribe la grabación
    python scripts/grabar_demo.py --comprobar   # falla si la grabación no coincide con la base (lo usa la CI)
"""
import argparse
import io
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from agentflow.agent.render import plantilla_respaldo  # noqa: E402
from agentflow.db.repositories.ventas import RepositorioVentas  # noqa: E402
from agentflow.tools.periodos import PRESETS  # noqa: E402
from agentflow.tools.registry import RegistroHerramientas  # noqa: E402
from agentflow.tools.reportes import construir_reporte, escribir_csv  # noqa: E402

DESTINO = RAIZ / "frontend" / "src" / "demo" / "grabacion.json"
HOY = date(2026, 11, 10)  # fecha de referencia fija: la grabación no cambia con el día en que se ejecuta

# Pregunta -> herramienta y argumentos que el agente le pasaría. Son las sugerencias de la interfaz
# (frontend/src/data/referencia.ts) más dos preguntas que usan las herramientas restantes.
PREGUNTAS = [
    ("¿Cuánto vendimos este mes frente al mes pasado?",
     "comparar_periodos", {"periodo_actual": "este_mes", "periodo_anterior": "mes_anterior"}),
    ("¿Qué productos cayeron más en octubre?",
     "productos_en_caida", {"periodo_actual": "2026-10-01/2026-10-31", "periodo_anterior": "2026-09-01/2026-09-30"}),
    ("Compara las últimas 4 semanas por producto.",
     "ventas_por_producto", {"periodo": "2026-10-14/2026-11-10"}),
    ("¿Cuánto vendimos en lo que va del año?",
     "ventas_totales", {"periodo": "este_anio"}),
    ("Dame el reporte comercial de octubre.",
     "reporte_ventas", {"periodo": "2026-10-01/2026-10-31"}),
]


def grabar() -> dict:
    repo = RepositorioVentas()
    registro = RegistroHerramientas(repo)
    chat = []
    for pregunta, herramienta, argumentos in PREGUNTAS:
        r = registro.ejecutar(herramienta, json.dumps(argumentos), HOY)
        if not r.ok:
            raise SystemExit(f"La herramienta {herramienta} falló para {pregunta!r}: {r.datos}")
        chat.append({"pregunta": pregunta, "respuesta": plantilla_respaldo([r]),
                     "herramienta": {"nombre": r.nombre, "argumentos": r.argumentos, "duracion_ms": r.duracion_ms}})

    reportes = {}
    for periodo in PRESETS:
        for comparar in ("", *PRESETS):
            for origen in ("todos", "real", "demo"):
                datos = construir_reporte(repo, periodo, comparar or None, origen, HOY)
                csv = io.StringIO()
                escribir_csv(datos, csv)
                reportes[f"{periodo}|{comparar}|{origen}"] = {"json": datos, "csv": csv.getvalue()}
    return {"hoy": HOY.isoformat(), "chat": chat, "reportes": reportes}


def _sin_duraciones(g: dict) -> dict:
    copia = json.loads(json.dumps(g))
    for turno in copia["chat"]:
        turno["herramienta"].pop("duracion_ms", None)
    return copia


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--comprobar", action="store_true", help="compara con la grabación existente sin escribir")
    args = parser.parse_args()
    nueva = grabar()
    if args.comprobar:
        actual = json.loads(DESTINO.read_text(encoding="utf-8"))
        if _sin_duraciones(actual) != _sin_duraciones(nueva):
            print("La grabación de la demo no coincide con la base. Ejecuta: python scripts/grabar_demo.py")
            return 1
        print("Grabación de la demo al día.")
        return 0
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(nueva, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Escrito {DESTINO.relative_to(RAIZ)}: {len(nueva['chat'])} preguntas, {len(nueva['reportes'])} reportes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
