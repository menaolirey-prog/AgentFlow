# Guía de desarrollo

Notas para trabajar en el código de AgentFlow: comandos, estructura, decisiones que no deben romperse y convenciones.
La descripción del producto está en el [README](../README.es.md); el diseño de la API y del frontend, en
[api-design.md](api-design.md) y [frontend-design.md](frontend-design.md).

El código, los nombres y la conversación del proyecto están en español; la documentación de producto, en inglés y español.

## Comandos (desde la raíz)

Los ejemplos usan Windows (`.venv\Scripts\python.exe`); en Linux o macOS es `.venv/bin/python`.

| Tarea | Comando |
|---|---|
| Instalar en modo desarrollo | `python -m pip install -e ".[dev]"` |
| Pruebas unitarias (sin red ni base) | `python -m pytest` |
| Pruebas de integración (PostgreSQL local) | `python -m pytest -m integration` |
| Verificar migraciones desde cero (base temporal) | `python scripts/verificar_migraciones.py` (administrador por variables `PG*`) |
| Regrabar la demo pública | `python scripts/grabar_demo.py` (`--comprobar` solo compara) |
| Evaluar la selección de herramientas con Groq (consume cuota) | `python scripts/evaluar_seleccion.py` → `docs/evaluacion.md` |
| Agente en la terminal (consume cuota de Groq) | `python -m agentflow [--reanudar ID]` |
| API | `python -m uvicorn agentflow.api.app:crear_app_desde_entorno --factory --host 127.0.0.1` |
| Frontend | `cd frontend; npm install; npm run dev` → http://127.0.0.1:5173 |
| Frontend: tipos, pruebas, build | `npm run typecheck`, `npm test`, `npm run build` |
| Build de la demo pública | `npm run build:demo` (sale en `frontend/dist-demo/`) |

La CI (`.github/workflows/ci.yml`) corre todo lo anterior salvo el agente y la API en cada push y pull request.
`.github/workflows/demo.yml` publica la demo en GitHub Pages al actualizar `main`.

## Base de datos

- Esquema desde cero: `sql/setup/crear_rol_app.sql` (crea el rol `agentflow_app`; la contraseña se pasa como variable de
  psql y nunca se guarda) y después las migraciones `sql/migrations/000`–`006`. `000_esquema_base.sql` crea `productos` y
  `ventas` con 3 productos ficticios; `002` carga las ventas de demostración.
- Migraciones: `sql/migrations/NNN_*.sql`, idempotentes, con su reversión en `sql/migrations/down/`. **Las aplica una
  persona administradora con psql**; la aplicación usa `agentflow_app` (permisos mínimos) y nunca ejecuta DDL.
- Migración 006: marca como demo las ventas 1-3 del prototipo; tras aplicarla no hay ventas reales y la sección real de los
  reportes sale en cero.

## Estructura

- `agentflow/agent/`: orquestador, conversación, verificador, plantilla determinista (`render.py`) y prompts.
- `agentflow/tools/`: periodos, esquemas Pydantic de argumentos, herramientas de ventas, reportes y registro.
- `agentflow/db/`: conexiones con el rol de la aplicación y repositorios (`ventas`, `historial`, `ejecuciones`).
- `agentflow/llm/`: interfaz del cliente de lenguaje e implementación con Groq.
- `agentflow/api/`: fábrica `crear_app(ajustes, servicios)`, configuración por entorno, autenticación Bearer, formato
  único de errores, middleware, contenedor de dependencias, límites de tasa, esquemas y rutas.
- `agentflow/observability/`, `agentflow/evals.py`, `agentflow/cli.py`.
- `tests/`: `unit/`, `integration/` y `evals/`; `tests/fakes.py` tiene los dobles.
- `frontend/`: Vite + React + TypeScript con CSS propio (tokens en `src/styles/tokens.css`); `src/api/cliente.ts` es el único
  punto de acceso HTTP y `src/api/demo.ts` lo sustituye en el build de demo.
- `prototipo/`: la primera versión de un solo archivo, conservada como referencia; sus pruebas siguen activas.
  `scripts/apply_migration.py` usa su `database.py`.

## Decisiones que no deben romperse

- El modelo nunca escribe SQL ni calcula fechas: elige una herramienta y un periodo nominal; Pydantic valida y el código
  calcula.
- Todo el SQL es parametrizado; los fragmentos variables salen solo de mapas cerrados. Ingresos =
  `cantidad * ventas.precio_unitario`.
- Los límites de `config.Limites` (iteraciones, herramientas, tiempo y tokens) los hace cumplir el orquestador.
- Toda cifra de una respuesta debe existir en los resultados de las herramientas (`verifier.py`); si no, se responde con la
  plantilla determinista.
- Datos de prueba: `ventas.es_demo = true` (ficticios). Los reportes muestran `real` y `demo` siempre por separado, con un
  total combinado explícito, y las herramientas devuelven `origen_datos` (`demo`, `real`, `mixto`, `sin_ventas`): nunca se
  llaman reales a datos demo.
- Logs en JSON-lines sin claves ni texto de preguntas. Los errores internos nunca llegan a la persona ni al modelo.
- Historial (`conversaciones`, `mensajes`) y ejecuciones (`ejecuciones`, `ejecucion_herramientas`): la aplicación solo tiene
  SELECT e INSERT. Las ejecuciones guardan IDs, estado, tokens, duración y códigos de error, nunca texto. Un fallo al guardar
  no pierde la respuesta. Una ejecución `en_curso` antigua tiene desenlace desconocido; `cerrar_interrumpidas` la marca como
  interrumpida al iniciar la CLI.

## API

- Variables: `AGENTFLOW_API_KEY` (al menos 32 caracteres), `AGENTFLOW_CORS_ORIGINS` (nunca `*`; en local
  `http://localhost:5173`) y `AGENTFLOW_ENV` (`dev` habilita `/docs`).
- Límites (429): chat 10/min y 2 simultáneos, lecturas 120/min, 10 fallos de autenticación por minuto. En memoria, un proceso.
- Routers finos que reutilizan `Agente` y los repositorios, protegidos con `requerir_api_key`; errores solo vía `ErrorAPI`.
- **Clave compartida, un solo usuario**: no hay propietario de conversaciones; quien tiene la clave ve todo. La propiedad
  por usuario queda para una fase posterior.

## Frontend

- `AGENTFLOW_API_KEY` nunca llega al bundle (sin prefijo `VITE_`). En desarrollo, el proxy de Vite (`vite.config.ts`, solo
  Node) la lee del `.env` de la raíz e inyecta `Authorization: Bearer` en `/api/*`. Una prueba revisa que `src/` no la
  mencione.
- Demo pública: `vite build --mode demo` responde desde la grabación de `scripts/grabar_demo.py`, sin red ni modelo. Una
  demo en vivo del agente completo necesitaría un backend-for-frontend con login propio (no implementado).

## Convenciones

- Ninguna prueba llama a Groq, Gemini ni otros servicios externos: se usan dobles y mocks. Las llamadas reales solo se hacen
  a propósito y con cuota disponible.
- El `.env` nunca se versiona ni se comparte; `.env.example` lista las variables.
- Una funcionalidad por commit o pull request, con pruebas.
