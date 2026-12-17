/** Pruebas de la API de demo: reproduce la grabación tal cual y nunca improvisa respuestas. */
import { describe, expect, it } from "vitest";
import grabacionJson from "../demo/grabacion.json";
import { PREGUNTAS_DEMO, PRESETS_PERIODO } from "../data/referencia";
import { emparejarHistorial } from "../utils/historial";
import { crearApiDemo, normalizar, type Grabacion } from "./demo";

const grabacion = grabacionJson as unknown as Grabacion;
let reloj = Date.parse("2026-11-10T15:00:00Z");
const api = () => crearApiDemo(grabacion, () => new Date((reloj += 1000)));

describe("grabación de la demo", () => {
  it("las sugerencias de la demo son exactamente las preguntas grabadas", () => {
    expect(grabacion.chat.map((t) => t.pregunta)).toEqual(PREGUNTAS_DEMO);
  });

  it("todas las respuestas grabadas rotulan los datos como ficticios", () => {
    for (const t of grabacion.chat) expect(t.respuesta, t.pregunta).toMatch(/DEMO|ficticios/);
  });

  it("hay un reporte para cada combinación de periodo, comparación y origen que ofrece la interfaz", () => {
    for (const periodo of PRESETS_PERIODO)
      for (const comparar of ["", ...PRESETS_PERIODO])
        for (const origen of ["todos", "real", "demo"])
          expect(grabacion.reportes[`${periodo}|${comparar}|${origen}`], `${periodo}|${comparar}|${origen}`).toBeDefined();
  });
});

describe("chat de la demo", () => {
  it("responde una pregunta grabada aunque cambien tildes, mayúsculas y signos", async () => {
    const d = api();
    const { id } = await d.crearConversacion();
    const r = await d.enviarMensaje(id, "  que PRODUCTOS cayeron mas en octubre ");

    const turno = grabacion.chat[1];
    expect(normalizar(turno.pregunta)).toBe("que productos cayeron mas en octubre");
    expect(r).toMatchObject({ respuesta: turno.respuesta, estado: "ok", origen: "plantilla", tokens_entrada: 0, tokens_salida: 0 });
    expect(r.herramientas.map((h) => h.nombre)).toEqual(["productos_en_caida"]);

    const detalle = await d.detalleEjecucion(r.ejecucion_id!);
    expect(detalle.llamadas_llm).toBe(0);
    expect(detalle.herramientas[0].argumentos).toEqual(turno.herramienta.argumentos);
  });

  it("una pregunta no grabada recibe un aviso, sin cifras ni ejecución, y no entra al historial", async () => {
    const d = api();
    const { id } = await d.crearConversacion();
    const r = await d.enviarMensaje(id, "¿Cuánto vendimos el martes?");

    expect(r).toMatchObject({ estado: "degradado", motivo: "pregunta_no_grabada", ejecucion_id: null, herramientas: [] });
    expect(r.respuesta).not.toMatch(/S\/|\d+\.\d{2}/);
    expect(await d.obtenerMensajes(id)).toEqual([]);
  });

  it("el historial y las ejecuciones se emparejan igual que con la API real", async () => {
    const d = api();
    const { id } = await d.crearConversacion();
    for (const p of PREGUNTAS_DEMO.slice(0, 3)) await d.enviarMensaje(id, p);

    const turnos = emparejarHistorial(await d.obtenerMensajes(id), await d.listarEjecucionesDeConversacion(id));
    expect(turnos.map((t) => t.pregunta)).toEqual(PREGUNTAS_DEMO.slice(0, 3));
    expect(turnos.every((t) => t.resumen?.herramientasCount === 1)).toBe(true);
    expect((await d.listarConversaciones())[0]).toMatchObject({ id, mensajes: 6, inicio: PREGUNTAS_DEMO[0] });
  });

  it("una conversación inexistente da 404 como la API", async () => {
    await expect(api().obtenerMensajes("no-existe")).rejects.toMatchObject({ status: 404, codigo: "no_encontrado" });
  });
});

describe("reportes de la demo", () => {
  it("devuelve el reporte grabado y su CSV", async () => {
    const d = api();
    const p = { periodo: "mes_anterior", comparar_con: "este_anio", origen: "demo" as const };
    expect(await d.reporteVentas(p)).toEqual(grabacion.reportes["mes_anterior|este_anio|demo"].json);
    const csv = await (await d.reporteCsv(p)).text();
    expect(csv).toContain(grabacion.reportes["mes_anterior|este_anio|demo"].csv.split("\n")[0]);
  });

  it("un rango personalizado explica que necesita el backend", async () => {
    await expect(api().reporteVentas({ periodo: "2026-10-01/2026-10-31", origen: "todos" }))
      .rejects.toMatchObject({ status: 422, codigo: "periodo_no_grabado" });
  });
});
