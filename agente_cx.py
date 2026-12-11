"""
AGENTE IA DE CX: chat con el agente y tarjetas de hallazgos.

Este archivo REUTILIZA tu agente_chat.py y tu agente_encuestas.py (no los cambia):
  - El chat usa las mismas herramientas, reglas de seguridad y control de cifras.
  - Los hallazgos usan el mismo análisis de comentarios (analizar_comentarios).

Seguridad:
  - La clave se lee SOLO de la variable de entorno GEMINI_API_KEY. Nunca se muestra.
  - Lo que TÚ escribes en el chat también pasa por privacidad.py antes de salir hacia
    la IA (por si escribes un correo, teléfono o código por error).
  - Todo se muestra con ui.label: el texto de la IA y de los comentarios se ve como
    TEXTO, nunca se ejecuta como código.
  - Los comentarios sospechosos (los que intentan darle órdenes a la IA) nunca se
    envían ni se muestran como ejemplo.
  - Todas las cifras de las tarjetas (conteos, porcentajes, impacto) las calcula Python.
"""

import os
import re

from nicegui import run, ui

import agente_chat as chat_base          # tu agente de chat (herramientas y reglas)
import agente_encuestas as motor
import tema as t
from privacidad import limpiar_datos_personales

MAX_LARGO_PREGUNTA = 500

# Herramientas que NO se usan en esta ventana: abren archivos en la computadora,
# y los gráficos ya están en la sección Panel CX.
HERRAMIENTAS_EXCLUIDAS = {"crear_grafico", "generar_informe_html"}
HERRAMIENTAS = [h for h in chat_base.HERRAMIENTAS if h.__name__ not in HERRAMIENTAS_EXCLUIDAS]

INSTRUCCIONES = chat_base.INSTRUCCIONES + """
Reglas de esta ventana:
- Aquí NO tienes las herramientas crear_grafico ni generar_informe_html. Si piden un gráfico
  o un informe, di que los gráficos están en la sección "Panel CX".
- Responde en texto simple, sin formato Markdown (sin asteriscos, sin tablas)."""

SUGERENCIAS = [
    "¿Qué tipo de espacio está peor calificado?",
    "¿De qué se quejan en la biblioteca?",
    "¿Qué porcentaje puso nota baja?",
]

# Impacto de un tema = qué parte de TODOS los comentarios son quejas sobre ese tema.
IMPACTO_ALTO = 0.15    # 15 % o más  -> Alto
IMPACTO_MEDIO = 0.08   # 8 % o más   -> Medio  (menos -> Bajo)

_MARCA_AVISO_CIFRAS = "\n   ⚠️ [Programa] "  # así empieza el aviso que agrega agente_chat


# ===========================================================================
# 1. DATOS Y CONEXIÓN CON LA IA
# ===========================================================================
def _asegurar_datos():
    """Lee la encuesta UNA vez (ya limpia de datos personales) para el chat y los hallazgos."""
    if chat_base.DATOS is None:
        chat_base.DATOS = motor.leer_encuesta(motor.ARCHIVO_EXCEL)
    return chat_base.DATOS


def _hay_clave():
    return bool(os.environ.get("GEMINI_API_KEY"))


def _crear_chat():
    """Crea la conversación con Gemini. La clave solo vive en memoria.
    Devuelve (cliente, chat): hay que guardar los DOS. Si el cliente se pierde,
    Python lo borra y la conexión con Gemini se cierra."""
    from google import genai
    from google.genai import types

    _asegurar_datos()
    cliente = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return cliente, cliente.chats.create(
        model=motor.MODELO,
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCCIONES,
            tools=HERRAMIENTAS,
            temperature=0.2,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=chat_base.MAX_HERRAMIENTAS_POR_PREGUNTA),
        ),
    )


def _texto_simple(texto):
    """Quita los símbolos de formato que a veces usa la IA (**negrita**, `código`, # títulos)."""
    texto = re.sub(r"\*\*|__|`", "", texto)
    texto = re.sub(r"^\s*#+\s*", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\s*[*-]\s+", "• ", texto, flags=re.MULTILINE)
    return texto.strip()


def _preguntar(chat, pregunta):
    """Envía la pregunta con las protecciones de agente_chat.preguntar
    (reintentos, ocultar claves y rutas, aviso de cifras no calculadas por Python).
    Devuelve (respuesta, aviso_de_cifras)."""
    respuesta = chat_base.preguntar(chat, pregunta)
    respuesta, _, aviso = respuesta.partition(_MARCA_AVISO_CIFRAS)
    return _texto_simple(respuesta), aviso.strip()


def _mensaje_de_error(error):
    """Convierte un error en un mensaje corto y claro para la pantalla.
    El detalle técnico completo queda en informes/errores.log."""
    codigo = getattr(error, "code", None)  # los errores de Gemini traen un código
    if codigo == 503:
        return ("Gemini está saturado en este momento (mucha demanda en sus servidores). "
                "No es un error de tu programa: intenta de nuevo en unos minutos.")
    if codigo == 429:
        return ("Se alcanzó el límite gratuito de solicitudes a Gemini. "
                "Espera un rato (o hasta mañana) y vuelve a intentarlo.")
    if codigo in (401, 403):
        return "Gemini no aceptó la clave. Revisa la variable de entorno GEMINI_API_KEY."
    return ("Algo falló: " + motor.ocultar_secretos(str(error))[:200]
            + f" (detalle en informes/{motor.ARCHIVO_ERRORES.name})")


def _calcular_hallazgos():
    """Analiza los comentarios con IA (usa la memoria de agente_chat para no repetirlo)
    y calcula en Python el impacto de cada tema."""
    _asegurar_datos()
    temas, resumen = chat_base._temas()
    total = sum(x["total"] for x in temas)
    hallazgos = []
    for tema in temas:
        parte = tema["negativos"] / total if total else 0
        nivel = 3 if parte >= IMPACTO_ALTO else 2 if parte >= IMPACTO_MEDIO else 1
        hallazgos.append({**tema, "porcentaje_quejas": round(100 * parte, 1),
                          "impacto": nivel, "total_comentarios": total})
    # Primero los temas con más quejas
    hallazgos.sort(key=lambda h: (h["negativos"], h["total"]), reverse=True)
    excluidos = int(chat_base.DATOS["sospechoso"].sum())
    return hallazgos, resumen, excluidos


# ===========================================================================
# 2. PIEZAS DE PANTALLA
# ===========================================================================
def _burbuja(autor, texto, aviso=""):
    """Un mensaje del chat. autor = 'yo' (derecha, violeta) o 'agente' (izquierda, panel)."""
    if autor == "yo":
        with ui.row().classes("w-full justify-end"):
            ui.label(texto).classes(
                f"max-w-[78%] px-4 py-3 rounded-2xl rounded-br-sm bg-[{t.PRINCIPAL_FUERTE}] "
                f"text-[{t.TINTA}] font-medium text-sm whitespace-pre-wrap")
    else:
        with ui.row().classes("w-full items-end gap-2.5 flex-nowrap"):
            with ui.element("div").classes(
                    f"w-[30px] h-[30px] min-w-[30px] rounded-full grid place-items-center "
                    f"bg-[{t.PRINCIPAL}]/15 border-[1.5px] border-[{t.PRINCIPAL}] text-[{t.PRINCIPAL_CLARO}]"):
                ui.icon("auto_awesome").classes("text-base")
            with ui.column().classes(
                    f"max-w-[78%] px-4 py-3 gap-2 rounded-2xl rounded-bl-sm "
                    f"bg-[{t.PANEL}] {t.BORDE}"):
                ui.label(texto).classes(f"text-sm text-[{t.TEXTO}] whitespace-pre-wrap")
                if aviso:
                    with ui.row().classes(f"{t.ETIQUETA_AVISO} rounded-lg flex-nowrap items-start"):
                        ui.icon("warning").classes("text-sm mt-0.5")
                        ui.label(aviso).classes("whitespace-normal")


def _etiqueta_tendencia(tendencia):
    """Positivo / Negativo / Mixto: siempre con ícono + texto, no solo color."""
    color, icono = {"Negativo": (t.AVISO_TEXTO, "trending_down"),
                    "Positivo": (t.PRINCIPAL_CLARO, "trending_up")}.get(tendencia, (t.APAGADO, "remove"))
    with ui.row().classes(f"inline-flex items-center gap-1 text-xs font-semibold rounded-full "
                          f"px-2.5 py-0.5 border border-[{color}] text-[{color}]"):
        ui.icon(icono).classes("text-sm")
        ui.label(tendencia)


def _medidor_impacto(nivel):
    """Tres rayitas: cuántas están encendidas = impacto (1 Bajo, 2 Medio, 3 Alto)."""
    nombre = {1: "Bajo", 2: "Medio", 3: "Alto"}[nivel]
    with ui.row().classes("items-center gap-2"):
        ui.label("Impacto").classes(t.INDICADOR_NOMBRE)
        with ui.row().classes("gap-[3px]"):
            for i in range(1, 4):
                encendida = f"bg-[{t.PRINCIPAL}]" if i <= nivel else f"bg-[{t.LINEA_APAGADA}]"
                ui.element("div").classes(f"w-3 h-1.5 rounded-sm {encendida}")
        ui.label(nombre).classes(f"text-xs font-semibold text-[{t.TEXTO}]")


def _tarjeta_hallazgo(h):
    with ui.column().classes(f"{t.TARJETA} gap-2.5 min-w-0"):
        with ui.row().classes("w-full justify-between items-start gap-3 flex-nowrap"):
            ui.label(h["tema"]).classes(f"{t.TITULO_TARJETA} text-[15px]")
            _etiqueta_tendencia(h["tendencia"])

        # Evidencia: números calculados por Python
        with ui.row().classes(f"gap-5 text-[12.5px] text-[{t.TEXTO_2}] items-baseline"):
            for numero, texto in ((h["total"], "comentarios"),
                                  (h["negativos"], "quejas"),
                                  (h["positivos"], "positivos")):
                with ui.row().classes("gap-1 items-baseline"):
                    ui.label(str(numero)).classes(f"{t.FUENTE_TITULOS} text-[{t.TEXTO}] text-base")
                    ui.label(texto)

        _medidor_impacto(h["impacto"])
        ui.label(f"{h['negativos']} de {h['total_comentarios']} comentarios son quejas "
                 f"sobre este tema ({h['porcentaje_quejas']:.1f} %).").classes(t.INDICADOR_NOTA)

        # Ejemplos reales, ya limpios de datos personales (sin repetir el mismo texto)
        vistos = set()
        for ejemplo, contexto in zip(h["ejemplos"], h.get("contexto_local", [])):
            if ejemplo in vistos:
                continue
            vistos.add(ejemplo)
            with ui.column().classes(f"gap-0 border-l-2 border-[{t.PRINCIPAL}]/60 pl-3"):
                ui.label(f"“{ejemplo}”").classes(f"text-[12.5px] italic text-[{t.TEXTO_2}]")
                ui.label(contexto).classes(f"text-[11px] text-[{t.APAGADO}]")


# ===========================================================================
# 3. TODA LA SECCIÓN
# ===========================================================================
def mostrar_agente(sesion):
    """sesion: diccionario de esta pestaña del navegador. Guarda la conversación
    para que no se pierda al cambiar de sección."""
    sesion.setdefault("mensajes", [])     # lista de (autor, texto, aviso)
    sesion.setdefault("chat", None)
    sesion.setdefault("hallazgos", None)
    hay_clave = _hay_clave()

    # ------------------------- CHAT + COLUMNA LATERAL -------------------------
    with ui.row().classes("w-full gap-5 flex-nowrap items-stretch"):

        # --- Chat ---
        # Igual que una tarjeta, pero sin margen interno (la cabecera y la caja de
        # escribir llegan hasta el borde, como en el prototipo)
        with ui.column().classes(f"bg-[{t.PANEL_2}] {t.BORDE} {t.SOMBRA} rounded-2xl overflow-hidden "
                                 f"flex-1 min-w-0 gap-0 h-[560px]"):
            with ui.row().classes(f"w-full items-center gap-3 px-5 py-3.5 "
                                  f"border-b border-[{t.LINEA_APAGADA}]/70"):
                ui.label("Agente de encuestas").classes(t.TITULO_TARJETA)
                ui.label(f"modelo {motor.MODELO}").classes(t.INDICADOR_NOTA)
                ui.space()
                # Estado de conexión: puntito + texto
                with ui.row().classes("items-center gap-1.5"):
                    ui.element("div").classes(
                        f"w-2 h-2 rounded-full bg-[{t.PRINCIPAL if hay_clave else t.AVISO}]")
                    ui.label("en línea" if hay_clave else "sin clave").classes(
                        f"text-xs font-medium text-[{t.TEXTO_2 if hay_clave else t.AVISO_TEXTO}]")

            mensajes = ui.scroll_area().classes("w-full flex-1 px-5")

            def dibujar_mensajes():
                mensajes.clear()
                with mensajes:
                    with ui.column().classes("w-full gap-3.5 py-5"):
                        _burbuja("agente", "Hola. Puedo responder preguntas sobre la encuesta de "
                                           "espacios (datos de prueba). Todas las cifras las calcula "
                                           "Python; yo solo las explico.")
                        for autor, texto, aviso in sesion["mensajes"]:
                            _burbuja(autor, texto, aviso)
                        if sesion.get("pensando"):
                            with ui.row().classes("items-center gap-2 pl-10"):
                                ui.spinner("dots", size="md", color="primary")
                                ui.label("pensando…").classes(t.INDICADOR_NOTA)
                mensajes.scroll_to(percent=1)

            async def enviar(texto=None):
                pregunta = (texto if texto is not None else caja.value or "").strip()
                if not pregunta or sesion.get("pensando"):
                    return
                # Limpieza con Python ANTES de enviar: largo máximo, caracteres invisibles
                # y datos personales (correos, teléfonos, códigos).
                pregunta = limpiar_datos_personales(
                    motor.limpiar_texto(pregunta, MAX_LARGO_PREGUNTA))
                caja.value = ""
                sesion["mensajes"].append(("yo", pregunta, ""))
                sesion["pensando"] = True
                boton.disable()
                dibujar_mensajes()
                try:
                    if sesion["chat"] is None:
                        sesion["cliente"], sesion["chat"] = await run.io_bound(_crear_chat)
                    # io_bound: la pregunta se procesa aparte, así la página no se congela
                    respuesta, aviso = await run.io_bound(_preguntar, sesion["chat"], pregunta)
                    sesion["mensajes"].append(("agente", respuesta or "(sin respuesta)", aviso))
                except Exception as error:
                    motor.log.error(f"Chat CX: falló una pregunta: {error!r}", exc_info=True)
                    sesion["mensajes"].append(("agente", "Lo siento, no pude responder.",
                                               _mensaje_de_error(error)))
                finally:
                    sesion["pensando"] = False
                    boton.enable()
                    dibujar_mensajes()

            # Caja para escribir + botón enviar
            with ui.row().classes(f"w-full gap-2.5 p-3.5 border-t border-[{t.LINEA_APAGADA}]/70 "
                                  f"bg-[{t.FONDO}]/40 flex-nowrap items-center"):
                caja = ui.input(placeholder="Escribe tu pregunta sobre la encuesta…").props(
                    f"rounded outlined dense dark color=primary maxlength={MAX_LARGO_PREGUNTA}"
                ).classes("flex-1")
                caja.on("keydown.enter", lambda: enviar())
                boton = ui.button(icon="send", on_click=lambda: enviar()).props(
                    "round unelevated color=primary text-color=tinta")
            if not hay_clave:
                caja.disable()
                boton.disable()

            dibujar_mensajes()

        # --- Columna lateral: sugerencias y reglas ---
        with ui.column().classes("w-[320px] min-w-[320px] gap-3.5"):
            with ui.column().classes(f"{t.TARJETA} gap-2"):
                ui.label("Prueba preguntar").classes(t.TITULO_TARJETA)
                # Lista de preguntas (texto alineado a la izquierda, como un menú)
                with ui.list().classes("w-full gap-1.5 flex flex-col"):
                    for sugerencia in SUGERENCIAS:
                        with ui.item(on_click=lambda s=sugerencia: enviar(s)).props("dense").classes(
                                f"rounded-xl bg-[{t.PANEL}] border border-[{t.LINEA_APAGADA}]/70 "
                                f"hover:border-[{t.PRINCIPAL}]/60 px-3 py-2"):
                            with ui.item_section().props("avatar").classes("min-w-0 pr-2.5"):
                                ui.icon("chat_bubble_outline").classes(
                                    f"text-base text-[{t.PRINCIPAL_CLARO}]")
                            with ui.item_section():
                                ui.label(sugerencia).classes(f"text-[13px] text-[{t.TEXTO}]")
            with ui.column().classes(f"{t.TARJETA} gap-1.5"):
                ui.label("Cómo cuida tus datos").classes(t.TITULO_TARJETA)
                for regla in ("Los comentarios llegan a la IA sin nombres, correos, teléfonos "
                              "ni códigos.",
                              "Tu pregunta también se limpia antes de enviarse.",
                              "Las cifras las calcula Python. Si la IA escribe otra, verás un aviso.",
                              "Los comentarios que intentan dar órdenes a la IA se dejan fuera."):
                    with ui.row().classes("gap-2 flex-nowrap items-start"):
                        ui.icon("check").classes(f"text-[{t.PRINCIPAL_CLARO}] text-base mt-0.5")
                        ui.label(regla).classes(f"text-[13px] text-[{t.TEXTO_2}]")
            if not hay_clave:
                with ui.row().classes(f"{t.ETIQUETA_AVISO} rounded-xl px-4 py-3 flex-nowrap"):
                    ui.icon("key_off")
                    ui.label("Falta la variable de entorno GEMINI_API_KEY. "
                             "El chat y los hallazgos necesitan la clave.").classes("whitespace-normal")

    # ------------------------------ HALLAZGOS ------------------------------
    with ui.row().classes("w-full items-end justify-between mt-4 gap-4"):
        with ui.column().classes("gap-1"):
            ui.label("Hallazgos").classes(t.TITULO_SECCION)
            ui.label("Temas que más se repiten en los comentarios, con ejemplos ya limpios "
                     "de datos personales.").classes(t.SUBTITULO)
            with ui.row().classes(f"items-center gap-1 text-xs text-[{t.APAGADO}]"):
                ui.icon("info").classes("text-sm")
                ui.label(f"Impacto: Alto si ≥ {IMPACTO_ALTO:.0%} de todos los comentarios son "
                         f"quejas del tema · Medio si ≥ {IMPACTO_MEDIO:.0%} · Bajo si es menos.")
        boton_analizar = ui.button("Analizar comentarios con IA", icon="auto_awesome").props(
            "rounded unelevated no-caps color=primary text-color=tinta")

    zona_hallazgos = ui.column().classes("w-full gap-4")

    def dibujar_hallazgos():
        zona_hallazgos.clear()
        with zona_hallazgos:
            datos = sesion["hallazgos"]
            if sesion.get("analizando"):
                with ui.row().classes(f"{t.TARJETA} w-full items-center gap-3"):
                    ui.spinner("dots", size="lg", color="primary")
                    ui.label("Analizando los comentarios con IA… puede tardar un minuto "
                             "(se envían en grupos para cuidar tu cuota).").classes(t.INDICADOR_NOTA)
                return
            if datos is None:
                with ui.column().classes(f"{t.TARJETA} w-full items-center py-10 gap-1"):
                    ui.icon("insights").classes(f"text-4xl text-[{t.PRINCIPAL_CLARO}]")
                    ui.label("Aún no hay hallazgos.").classes(f"text-[{t.TEXTO_2}]")
                    ui.label("Aprieta «Analizar comentarios con IA». Se hace una sola vez "
                             "y queda guardado mientras la página esté abierta.").classes(t.SUBTITULO)
                return
            if "error" in datos:
                with ui.row().classes(f"{t.ETIQUETA_AVISO} rounded-xl px-4 py-3 flex-nowrap"):
                    ui.icon("warning")
                    ui.label(datos["error"]).classes("whitespace-normal")
                return

            hallazgos, resumen, excluidos = datos["hallazgos"], datos["resumen"], datos["excluidos"]
            # Resumen general de la IA (las frases con cifras no verificadas ya se quitaron)
            with ui.column().classes(f"{t.TARJETA} w-full gap-2"):
                ui.label("Resumen del agente").classes(t.TITULO_TARJETA)
                ui.label(resumen.get("resumen", "")).classes(f"text-sm text-[{t.TEXTO_2}]")
                for recomendacion in resumen.get("recomendaciones", []):
                    with ui.row().classes("gap-2 flex-nowrap items-start"):
                        ui.icon("arrow_forward").classes(f"text-[{t.PRINCIPAL_CLARO}] text-base mt-0.5")
                        ui.label(recomendacion).classes(f"text-[13px] text-[{t.TEXTO}]")
                if excluidos:
                    ui.label(f"{excluidos} comentario(s) sospechoso(s) quedaron fuera del análisis.").classes(
                        f"text-xs text-[{t.AVISO_TEXTO}]")
            with ui.grid(columns=2).classes("w-full gap-4"):
                for h in hallazgos:
                    _tarjeta_hallazgo(h)

    async def analizar():
        if sesion.get("analizando"):
            return
        sesion["analizando"] = True
        boton_analizar.disable()
        dibujar_hallazgos()
        try:
            hallazgos, resumen, excluidos = await run.io_bound(_calcular_hallazgos)
            sesion["hallazgos"] = {"hallazgos": hallazgos, "resumen": resumen,
                                   "excluidos": excluidos}
        except Exception as error:
            motor.log.error(f"Hallazgos CX: falló el análisis: {error!r}", exc_info=True)
            sesion["hallazgos"] = {"error": "No se pudo analizar. " + _mensaje_de_error(error)}
        finally:
            sesion["analizando"] = False
            boton_analizar.enable()
            dibujar_hallazgos()

    boton_analizar.on_click(analizar)
    if not hay_clave:
        boton_analizar.disable()
    dibujar_hallazgos()
