/** API de la demo pública (build `--mode demo`): reproduce en el navegador la grabación de
 * scripts/grabar_demo.py, sin backend, sin clave y sin modelo de lenguaje. Las conversaciones viven solo en memoria.
 *
 * Nada de aquí inventa cifras: cada respuesta del chat y cada reporte es exactamente lo que devolvieron las
 * herramientas y los reportes reales sobre la base con datos ficticios. Una pregunta que no está grabada recibe un
 * aviso que lo dice, nunca una respuesta improvisada. */
import { ErrorAPI } from "./cliente";
import type {
  ConversacionResumen, EjecucionDetalle, EjecucionResumen, MensajeApi, ParametrosReporte, ReporteVentas,
  RespuestaChat,
} from "./tipos";

export type TurnoGrabado = {
  pregunta: string;
  respuesta: string;
  herramienta: { nombre: string; argumentos: Record<string, unknown>; duracion_ms: number };
};
export type Grabacion = {
  hoy: string;
  chat: TurnoGrabado[];
  reportes: Record<string, { json: ReporteVentas; csv: string }>;
};

/** Minúsculas, sin tildes, sin signos y con espacios simples: «¿Qué…?» y «que…» son la misma pregunta. */
export const normalizar = (t: string) =>
  t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9ñ ]+/g, " ").replace(/\s+/g, " ").trim();

export function crearApiDemo(g: Grabacion, ahora: () => Date = () => new Date()) {
  const porPregunta = new Map(g.chat.map((t) => [normalizar(t.pregunta), t]));
  const conversaciones = new Map<string, { creada_en: string; mensajes: MensajeApi[]; ejecuciones: EjecucionDetalle[] }>();
  let contador = 0;
  const nuevoId = () => {
    contador += 1;
    return `00000000-0000-4000-8000-${String(contador).padStart(12, "0")}`;
  };
  const conversacion = (id: string) => {
    const c = conversaciones.get(id);
    if (!c) throw new ErrorAPI(404, "no_encontrado", "Conversación no encontrada.");
    return c;
  };
  const resumenEjecucion = (e: EjecucionDetalle): EjecucionResumen => ({
    id: e.id, estado: e.estado, motivo: e.motivo, origen: e.origen, tokens: e.tokens_entrada + e.tokens_salida,
    duracion_ms: e.duracion_ms, iniciada_en: e.iniciada_en, herramientas: e.herramientas.length,
  });
  const reporte = (p: ParametrosReporte) => {
    const r = g.reportes[`${p.periodo}|${p.comparar_con ?? ""}|${p.origen}`];
    if (!r) {
      throw new ErrorAPI(422, "periodo_no_grabado",
        "La demo solo incluye los periodos predefinidos. Las fechas personalizadas necesitan el backend.");
    }
    return r;
  };

  return {
    async crearConversacion() {
      const id = nuevoId();
      conversaciones.set(id, { creada_en: ahora().toISOString(), mensajes: [], ejecuciones: [] });
      return { id };
    },

    async listarConversaciones(limite = 20): Promise<ConversacionResumen[]> {
      return [...conversaciones.entries()].reverse().slice(0, limite).map(([id, c]) => ({
        id, creada_en: c.creada_en, mensajes: c.mensajes.length,
        inicio: c.mensajes.find((m) => m.rol === "user")?.contenido ?? null,
      }));
    },

    async obtenerMensajes(id: string, limite = 50) {
      return conversacion(id).mensajes.slice(-limite);
    },

    async listarEjecucionesDeConversacion(id: string, limite = 20) {
      return conversacion(id).ejecuciones.slice(-limite).reverse().map(resumenEjecucion);
    },

    async detalleEjecucion(ejecucionId: string) {
      for (const c of conversaciones.values()) {
        const e = c.ejecuciones.find((x) => x.id === ejecucionId);
        if (e) return e;
      }
      throw new ErrorAPI(404, "no_encontrado", "Ejecución no encontrada.");
    },

    async enviarMensaje(id: string, contenido: string): Promise<RespuestaChat> {
      const c = conversacion(id);
      const grabado = porPregunta.get(normalizar(contenido));
      if (!grabado) {
        // Sin ejecución: no hubo herramientas ni modelo. Tampoco entra al historial, como un error de la API real.
        return {
          respuesta: "Esta demo no tiene modelo de lenguaje: solo responde las preguntas grabadas. Prueba con una de estas:\n\n"
            + g.chat.map((t) => `- ${t.pregunta}`).join("\n"),
          estado: "degradado", motivo: "pregunta_no_grabada", origen: "mensaje_error", herramientas: [],
          tokens_entrada: 0, tokens_salida: 0, duracion_ms: 0, ejecucion_id: null, historial_guardado: false,
        };
      }
      const momento = ahora().toISOString();
      const h = grabado.herramienta;
      const ejecucion: EjecucionDetalle = {
        id: nuevoId(), conversacion_id: id, estado: "ok", motivo: null, origen: "plantilla",
        pregunta_chars: contenido.length, tokens_entrada: 0, tokens_salida: 0, llamadas_llm: 0,
        duracion_ms: h.duracion_ms, iniciada_en: momento, finalizada_en: momento,
        herramientas: [{ orden: 1, herramienta: h.nombre, argumentos: h.argumentos, ok: true, codigo_error: null, duracion_ms: h.duracion_ms }],
      };
      c.ejecuciones.push(ejecucion);
      c.mensajes.push({ rol: "user", contenido }, { rol: "assistant", contenido: grabado.respuesta });
      return {
        respuesta: grabado.respuesta, estado: "ok", motivo: null, origen: "plantilla",
        herramientas: [{ nombre: h.nombre, ok: true, codigo_error: null, duracion_ms: h.duracion_ms }],
        tokens_entrada: 0, tokens_salida: 0, duracion_ms: h.duracion_ms, ejecucion_id: ejecucion.id,
        historial_guardado: true,
      };
    },

    async reporteVentas(p: ParametrosReporte) {
      return reporte(p).json;
    },

    async reporteCsv(p: ParametrosReporte) {
      return new Blob(["\ufeff", reporte(p).csv], { type: "text/csv;charset=utf-8" });
    },
  };
}

export type ApiDemo = ReturnType<typeof crearApiDemo>;

let instancia: ApiDemo | null = null;

/** La grabación (unos 190 KB) solo se descarga en el build de demo, en su propio fragmento. */
export async function apiDemo(): Promise<ApiDemo> {
  if (!instancia) {
    const g = (await import("../demo/grabacion.json")).default as unknown as Grabacion;
    instancia = crearApiDemo(g);
  }
  return instancia;
}
