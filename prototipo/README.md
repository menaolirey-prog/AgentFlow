# Prototipo original

Primera versión de AgentFlow, de un solo archivo, antes del paquete `agentflow/`. Se conserva como referencia de cómo empezó el proyecto.

- `agente.py`: bucle del agente con Groq y una sola herramienta.
- `herramientas.py`: `consultar_ventas()`, la primera herramienta sobre PostgreSQL.
- `database.py`: conexión con las variables `DB_*` del `.env` (la usa también `scripts/apply_migration.py`).
- `probar_conexion.py`: comprobación manual de la conexión (`python prototipo/probar_conexion.py`).
- `test_herramientas.py`: pruebas con mocks; corren con `pytest` junto al resto.

La aplicación actual está en `agentflow/`.
