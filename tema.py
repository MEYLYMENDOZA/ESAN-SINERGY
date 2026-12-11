"""
TEMA VISUAL DE LA INTERFAZ (colores y estilos, todo en Python)

Aquí NO hay CSS escrito a mano. Cada estilo es una "etiqueta" de Tailwind
(una librería que ya viene dentro de NiceGUI). Por ejemplo:
    "bg-[#1F2937]"           -> fondo de ese color
    "rounded-2xl"            -> esquinas redondeadas
    "border-[#8B5CF6]/25"    -> borde violeta con 25 % de opacidad (translúcido)

Si quieres cambiar un color, cámbialo aquí y se actualiza en toda la página.
"""

# ---------------------------------------------------------------------------
# COLORES — Paleta "Dark Technology"
# ---------------------------------------------------------------------------
# Los 5 colores de la paleta:
#   Azul negro #111827 · Gris oscuro #1F2937 · Violeta #8B5CF6
#   Rojo ESAN #E3173E  · Blanco humo #F9FAFB
# Los demás son tonos de esos mismos colores (más claros u oscuros), usados
# solo donde el color base no se leía bien.
#
# Reparto de papeles (como lo haría un diseñador):
#   - Azul negro y gris oscuro = el "escenario": fondo y tarjetas.
#   - Violeta = el color de la marca digital: menú activo, botones, gráficos.
#   - Rojo ESAN = SOLO alertas (espacios con nota baja) y un detalle de marca
#     junto al logo. Si el rojo se usara en todo, las alertas dejarían de llamar
#     la atención.
#   - Blanco humo = texto.
FONDO = "#111827"        # azul negro: fondo de toda la página
LATERAL = "#0B1120"      # azul negro más profundo: menú lateral
PANEL = "#111827"        # cosas DENTRO de las tarjetas (burbujas, cajas)
PANEL_2 = "#1F2937"      # gris oscuro: tarjetas
PRINCIPAL = "#8B5CF6"    # violeta: gráficos, bordes, íconos y títulos grandes
PRINCIPAL_FUERTE = "#7C3AED"  # violeta más oscuro: fondos de botones (así el texto blanco se lee mejor)
PRINCIPAL_CLARO = "#A78BFA"   # violeta más claro: texto pequeño en violeta
TINTA = "#F9FAFB"        # texto encima del violeta (blanco humo)
TEXTO = "#F9FAFB"        # blanco humo: texto principal
TEXTO_2 = "#D1D5DB"      # texto secundario (gris claro)
APAGADO = "#9CA3AF"      # texto apagado (etiquetas, notas)
LINEA_APAGADA = "#374151"  # barras apagadas del medidor de impacto

# ---------------------------------------------------------------------------
# FUENTES
# ---------------------------------------------------------------------------
# Títulos en Dela Gothic One y texto en Poppins. Si una fuente no carga, el
# navegador usa la siguiente de la lista (Arial Black / Segoe UI).
FUENTE_TITULOS = "font-['Dela_Gothic_One','Arial_Black',sans-serif] font-normal uppercase"
FUENTE_TEXTO = "font-['Poppins','Segoe_UI',Arial,sans-serif]"

# ---------------------------------------------------------------------------
# ÚNICO CSS ESCRITO A MANO (opción A, aprobada)
# ---------------------------------------------------------------------------
# Cada línea solo le dice al navegador: "la letra X está en este archivo".
#   - Los archivos están en assets/fonts, dentro de tu proyecto: la página NO se
#     conecta a internet para cargarlas.
#   - Estas líneas son fijas. Nunca llevan texto de la encuesta ni del usuario.
#   - font-weight = grosor de la letra (400 normal, 500 medio, 600 seminegrita, 700 negrita).
#   - font-display:swap = mientras la letra carga, se muestra texto con la de respaldo.
CSS_FUENTES = """
@font-face{font-family:"Dela Gothic One";src:url(/assets/fonts/DelaGothicOne.woff2) format("woff2");font-display:swap}
@font-face{font-family:Poppins;src:url(/assets/fonts/Poppins-Regular.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:Poppins;src:url(/assets/fonts/Poppins-Italic.woff2) format("woff2");font-weight:400;font-style:italic;font-display:swap}
@font-face{font-family:Poppins;src:url(/assets/fonts/Poppins-Medium.woff2) format("woff2");font-weight:500;font-display:swap}
@font-face{font-family:Poppins;src:url(/assets/fonts/Poppins-SemiBold.woff2) format("woff2");font-weight:600;font-display:swap}
@font-face{font-family:Poppins;src:url(/assets/fonts/Poppins-Bold.woff2) format("woff2");font-weight:700;font-display:swap}
"""

# ---------------------------------------------------------------------------
# ESTILOS REUTILIZABLES (grupos de etiquetas)
# ---------------------------------------------------------------------------
# Borde neutro y muy suave: en un diseño profesional el violeta se guarda para lo
# que importa (lo activo, lo destacado). Si todo tiene borde de color, nada resalta.
BORDE = f"border border-[{LINEA_APAGADA}]/70"
SOMBRA = "shadow-lg shadow-black/20"                     # leve profundidad
TARJETA = f"bg-[{PANEL_2}] {BORDE} {SOMBRA} rounded-2xl p-5"   # tarjeta redondeada

TITULO_PAGINA = f"{FUENTE_TITULOS} text-[{TEXTO}] text-xl leading-tight"
TITULO_SECCION = f"{FUENTE_TITULOS} text-[{TEXTO}] text-lg leading-none"
SUBTITULO = f"text-[{APAGADO}] text-sm"
ETIQUETA_MENU = f"text-[10.5px] tracking-[.16em] uppercase text-[{APAGADO}] font-semibold"

# Tarjetas de indicadores (número grande con su explicación)
INDICADOR = f"bg-[{PANEL_2}] {BORDE} {SOMBRA} rounded-2xl px-5 py-[18px] gap-0"
# La tarjeta principal va resaltada: borde violeta y un brillo violeta de fondo
INDICADOR_DESTACADO = (f"border border-[{PRINCIPAL}]/60 {SOMBRA} rounded-2xl px-5 py-[18px] gap-0 "
                       f"bg-gradient-to-br from-[{PRINCIPAL}]/20 to-[{PANEL_2}]")
# Cuadradito con ícono en la esquina de cada indicador
ICONO_INDICADOR = (f"w-9 h-9 min-w-[36px] rounded-xl grid place-items-center "
                   f"bg-[{PRINCIPAL}]/15 text-[{PRINCIPAL_CLARO}] text-xl")
INDICADOR_NOMBRE = f"text-[11px] tracking-[.12em] uppercase text-[{APAGADO}] font-semibold"
INDICADOR_NUMERO = f"{FUENTE_TITULOS} text-[32px] leading-tight mt-1.5"
INDICADOR_NOTA = f"text-xs text-[{TEXTO_2}]"

# Color de alerta: Rojo ESAN. Siempre va con un ícono y texto, nunca solo el
# color, para que se entienda aunque no se distingan colores.
AVISO = "#E3173E"         # rojo ESAN: líneas, bordes e íconos de alerta
AVISO_TEXTO = "#FF5C7A"   # rojo ESAN más claro: TEXTO de alerta (el rojo puro
                          # se lee mal en letra pequeña sobre fondo oscuro)
ETIQUETA_AVISO = (f"inline-flex items-center gap-1 text-xs font-semibold rounded-full "
                  f"px-2.5 py-0.5 border border-[{AVISO}] bg-[{AVISO}]/10 text-[{AVISO_TEXTO}]")

# Títulos pequeños de cada tarjeta (por ejemplo, "Ranking de espacios")
# En Poppins seminegrita (no en Dela Gothic): la letra gruesa se reserva para
# títulos grandes y números; en títulos pequeños se ve pesada y poco seria.
TITULO_TARJETA = f"text-[{TEXTO}] text-[15px] font-semibold leading-tight"

# ---------------------------------------------------------------------------
# GRÁFICOS (ECharts, una librería de gráficos que ya viene dentro de NiceGUI)
# Se configuran con diccionarios de Python, sin CSS.
# ---------------------------------------------------------------------------
REJILLA = "rgba(249,250,251,.08)"   # líneas de fondo, muy suaves para no distraer
PRINCIPAL_RESALTE = "#C4B5FD"       # violeta muy claro: barra bajo el mouse

GRAFICO_BASE = {
    "backgroundColor": "transparent",
    "textStyle": {"fontFamily": "Poppins, 'Segoe UI', Arial, sans-serif", "color": TEXTO_2},
    "tooltip": {
        # renderMode "richText": el recuadro que aparece al pasar el mouse se DIBUJA
        # como imagen, no como HTML. Así un nombre de espacio nunca se interpreta
        # como código, aunque alguien lo escriba con mala intención.
        "renderMode": "richText",
        "backgroundColor": FONDO,
        "borderColor": "rgba(139,92,246,.6)",
        "textStyle": {"color": TEXTO, "fontSize": 12},
    },
    "animationDuration": 400,
}

# Botón del menú lateral: normal y activo (fondo violeta)
MENU_NORMAL = (f"w-full rounded-xl text-[{TEXTO_2}] font-medium "
               f"hover:bg-[{PRINCIPAL}]/10 hover:text-[{TEXTO}]")
MENU_ACTIVO = f"w-full rounded-xl font-semibold"
