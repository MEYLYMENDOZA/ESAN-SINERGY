import json
import os
import unicodedata
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types

from privacidad import anonimizar_texto

BASE_DIR = Path(__file__).resolve().parent
RUTAS_MAESTRIAS = [
    BASE_DIR / "portal-maestrias-esan" / "datos" / "maestrias.json",
    BASE_DIR / "maestrias.json",
]
RUTAS_ALUMNOS = [
    BASE_DIR / "portal-maestrias-esan" / "datos" / "alumnos_matriculados.json",
    BASE_DIR / "alumnos_matriculados.json",
]

MODELO = os.environ.get("GEMINI_MODELO", "gemini-2.5-flash")
MAX_LARGO_PREGUNTA = 500

CURSOS_SUPPLY_OBLIGATORIOS = [
    "SUPPLY CHAIN AND SUSTAINABILITY STRATEGY",
    "DATA ANALYTICS: METHODS & MODELS FOR SCM",
    "GESTIÓN DE LA DEMANDA Y SALES & OPERATION PLANNING",
    "GESTIÓN DE TRANSPORTE E INFRAESTRUCTURA LOGÍSTICA",
    "COSTOS Y PRESUPUESTOS",
    "VISITAS EMPRESARIALES I",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: GESTIÓN EFICAZ DEL TIEMPO Y LA FRUSTRACIÓN",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: AUTOCONOCIMIENTO E INTELIGENCIA EMOCIONAL",
    "GESTIÓN DE OPERACIONES Y CALIDAD",
    "GESTIÓN DE ALMACENES Y CENTROS DE DISTRIBUCIÓN",
    "GESTIÓN DE LA RELACIÓN CON LOS CLIENTES & USER EXPERIENCE IN SCM",
    "COMERCIO EXTERIOR Y DFI",
    "TECNOLOGÍA DE LA INFORMACIÓN EN SC",
    "COMPRAS Y APROVISIONAMIENTO",
    "E-COMMERCE DISTRIBUCIÓN COMERCIAL Y MULTICANAL",
    "GLOBAL SUPPLY CHAIN MANAGEMENT",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: COMUNICACIÓN EFECTIVA Y STORYTELLING",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: CREATIVIDAD Y PENSAMIENTO DISRUPTIVO",
    "EVALUACIÓN FINANCIERA DE PROYECTOS",
    "LEAN SIX SIGMA",
    "GESTIÓN DE INVENTARIOS",
    "SISTEMAS DE INFORMACIÓN GERENCIAL & ERP",
    "GERENCIA DE PROYECTOS Y PREPARACIÓN PARA PMP",
    "TRANSFORMACIÓN DIGITAL E INTELIGENCIA ARTIFICIAL",
    "SEMINARIO DE INVESTIGACIÓN I",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: NETWORKING Y DESARROLLO DE RELACIONES",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: GESTIÓN DE LA MARCA PERSONAL",
    "THE FRESH CONNECTION: SCM SIMULATION",
    "SUPPLY CHAIN INNOVATION",
    "SUPPLY CHAIN NETWORK DESIGN",
    "BUSINESS MANAGEMENT GAME",
    "GESTIÓN DEL RIESGO EN SUPPLY CHAIN",
    "BIG DATA & INTERNET OF THINGS (IOT) EN SUPPLY CHAIN",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: LIDERAZGO INSPIRADOR Y COACHING",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: DESARROLLO Y GESTIÓN DE EQUIPOS DE ALTO DESEMPEÑO",
    "TRANSFORMATIVE EXECUTIVE JOURNEY: NEGOCIACIÓN Y MANEJO DE CONFLICTOS",
    "SEMINARIO DE INVESTIGACIÓN II",
]

COORDINADOR_SUPPLY_POR_DEFECTO = {
    "nombre": "Milagros Cruz Huillcas",
    "cargo": "Coordinación Académica · Supply Management",
    "telefono": "975 436 749",
    "whatsapp": "51975436749",
    "correo": "mcruzh@esan.edu.pe",
    "fotoArchivo": "Milagros Cruz Huillcas.jpg",
}


def _normalizar(texto: str) -> str:
    s = (texto or "").strip().lower()
    s = "".join(
        c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn"
    )
    return " ".join(s.split())


def _resolver_ruta(candidatas: list[Path]) -> Optional[Path]:
    for ruta in candidatas:
        if ruta.exists():
            return ruta
    return None


def _cargar_json_opcional(candidatas: list[Path]):
    ruta = _resolver_ruta(candidatas)
    if not ruta:
        return None
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalizar_cursos(raw_cursos) -> list[dict]:
    if not isinstance(raw_cursos, list):
        return []
    resultado = []
    for item in raw_cursos:
        if isinstance(item, str) and item.strip():
            resultado.append({"nombre": item.strip(), "tipo": "Obligatorio"})
        elif isinstance(item, dict) and item.get("nombre"):
            resultado.append(
                {
                    "nombre": str(item["nombre"]).strip(),
                    "tipo": str(item.get("tipo") or "Obligatorio").strip(),
                }
            )
    return resultado


def _asegurar_programa_supply(programa: Optional[dict], nombre_solicitado: str = "") -> dict:
    prog = dict(programa) if isinstance(programa, dict) else {}
    nombre_final = (
        str(prog.get("nombre") or nombre_solicitado or "Maestría en Supply Management").strip()
    )
    cursos = _normalizar_cursos(prog.get("cursos"))
    if not cursos and "supply" in _normalizar(nombre_final):
        cursos = [{"nombre": c, "tipo": "Obligatorio"} for c in CURSOS_SUPPLY_OBLIGATORIOS]

    prog["id"] = prog.get("id") or "supply-management"
    prog["nombre"] = nombre_final
    prog["cursos"] = cursos
    prog["cantidad_cursos"] = prog.get("cantidad_cursos") or prog.get("totalCursos") or len(cursos)
    if not prog.get("coordinador") and not prog.get("coordinadora"):
        prog["coordinador"] = COORDINADOR_SUPPLY_POR_DEFECTO
    return prog


def _buscar_programa_en_datos(maestrias_data, nombre_o_id: str) -> Optional[dict]:
    if not maestrias_data:
        return None
    objetivo = _normalizar(nombre_o_id)

    if isinstance(maestrias_data, dict):
        for clave, valor in maestrias_data.items():
            if not isinstance(valor, dict):
                continue
            item = dict(valor)
            item.setdefault("nombre", clave)
            if (
                not objetivo
                or _normalizar(str(clave)) == objetivo
                or _normalizar(str(item.get("nombre", ""))) == objetivo
                or _normalizar(str(item.get("id", ""))) == objetivo
            ):
                return item
        primer_valor = next((v for v in maestrias_data.values() if isinstance(v, dict)), None)
        return primer_valor

    if isinstance(maestrias_data, list):
        for item in maestrias_data:
            if not isinstance(item, dict):
                continue
            if (
                objetivo
                and (
                    _normalizar(str(item.get("nombre", ""))) == objetivo
                    or _normalizar(str(item.get("id", ""))) == objetivo
                    or _normalizar(str(item.get("codigo_promo", ""))) == objetivo
                )
            ):
                return item
        return maestrias_data[0] if maestrias_data and isinstance(maestrias_data[0], dict) else None

    return None


def normalizar_programa(programa: str) -> str:
    p = (programa or "").strip()
    p_norm = _normalizar(p)
    if not p_norm or "supply" in p_norm:
        return "Maestría en Supply Management"
    if "tecnolog" in p_norm or "transformac" in p_norm:
        return "Maestría en Dirección de Tecnología y Transformación Empresarial"
    if "marketing" in p_norm:
        return "Maestría en Marketing"
    return p


def obtener_contexto_alumno(correo: str, codigo: str = "", programa_fallback: str = "") -> dict:
    alumnos_data = _cargar_json_opcional(RUTAS_ALUMNOS)
    maestrias_data = _cargar_json_opcional(RUTAS_MAESTRIAS)

    entrada = (correo or "").strip().lower()
    codigo_ingresado = (codigo or "").strip()
    codigo_desde_correo = entrada.split("@")[0].strip() if "@" in entrada else entrada

    alumno_encontrado = None
    if isinstance(alumnos_data, list) and entrada:
        alumno_encontrado = next(
            (
                a
                for a in alumnos_data
                if isinstance(a, dict)
                and (
                    str(a.get("correo", "")).strip().lower() == entrada
                    or (
                        codigo_desde_correo
                        and str(a.get("codigo", "")).strip().lower() == codigo_desde_correo
                    )
                )
            ),
            None,
        )

    if alumno_encontrado:
        codigo_real = str(alumno_encontrado.get("codigo", "")).strip()
        if codigo_ingresado and codigo_real and codigo_ingresado != codigo_real:
            return {
                "error": "La contraseña (código de alumno) no coincide.",
                "codigo_error": "clave_incorrecta",
            }

        maestria_raw = str(
            alumno_encontrado.get("maestria") or programa_fallback or "Maestría en Supply Management"
        ).strip()
        programa_raw = _buscar_programa_en_datos(maestrias_data, maestria_raw)
        programa_enriquecido = _asegurar_programa_supply(programa_raw, maestria_raw)

        return {
            "alumno": {
                "correo": alumno_encontrado.get("correo", ""),
                "codigo": codigo_real,
                "nombre": alumno_encontrado.get("nombre", ""),
                "promocion": alumno_encontrado.get("promocion", ""),
                "carrera_previa": alumno_encontrado.get(
                    "carrera_previa", alumno_encontrado.get("carrera", "")
                ),
                "maestria": programa_enriquecido.get("nombre") or maestria_raw,
            },
            "maestria": programa_enriquecido,
        }

    nombre_prog = normalizar_programa(programa_fallback)
    programa_raw = _buscar_programa_en_datos(maestrias_data, nombre_prog)
    programa_enriquecido = _asegurar_programa_supply(programa_raw, nombre_prog)

    return {
        "alumno": {
            "correo": "",
            "codigo": codigo_ingresado,
            "nombre": "",
            "promocion": "",
            "carrera_previa": "",
            "maestria": programa_enriquecido.get("nombre") or nombre_prog,
        },
        "maestria": programa_enriquecido,
    }


def responder_local_maestria(contexto: dict, pregunta: str) -> str:
    maestria = contexto.get("maestria") or {}
    nombre_prog = (
        maestria.get("nombre")
        or contexto.get("alumno", {}).get("maestria")
        or "Maestría en Supply Management"
    )
    p = _normalizar(pregunta or "")

    cursos = _normalizar_cursos(maestria.get("cursos"))
    if any(k in p for k in ("curso", "dictad", "malla", "asignatura", "plan")):
        if cursos:
            lineas = [f"• {c['nombre']} ({c['tipo']})" for c in cursos]
            return f"Cursos registrados para {nombre_prog} ({len(cursos)}):\n" + "\n".join(lineas)

    coord = (
        contexto.get("coordinador_portal")
        or maestria.get("coordinador")
        or maestria.get("coordinadora")
        or {}
    )
    if any(
        k in p
        for k in ("coordinador", "coordinacion", "contacto", "correo", "telefono", "whatsapp")
    ):
        if isinstance(coord, dict) and (coord.get("nombre") or coord.get("correo")):
            return (
                f"Coordinación de {nombre_prog}:\n"
                f"• Nombre: {coord.get('nombre', 'No registrado')}\n"
                f"• Cargo: {coord.get('cargo', 'Coordinación del programa')}\n"
                f"• Correo: {coord.get('correo', 'No registrado')}\n"
                f"• Teléfono: {coord.get('telefono', 'No registrado')}"
            )

    return (
        f"Puedo ayudarte con información registrada de {nombre_prog} "
        "(cursos, malla, viaje internacional, trámites y coordinación)."
    )


def responder_con_origen(
    correo: str,
    pregunta: str,
    codigo: str = "",
    coordinador: Optional[dict] = None,
    programa_fallback: str = "",
) -> tuple[str, str]:
    contexto = obtener_contexto_alumno(
        correo=correo,
        codigo=codigo,
        programa_fallback=programa_fallback,
    )
    if "error" in contexto:
        return contexto["error"], "error"

    if coordinador:
        contexto["coordinador_portal"] = coordinador

    pregunta_limpia = anonimizar_texto((pregunta or "")[: MAX_LARGO_PREGUNTA * 2])
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not api_key:
        return responder_local_maestria(contexto, pregunta_limpia or pregunta), "respaldo_local"

    instrucciones = f"""
Eres el Asistente ESAN del portal de Maestrías ESAN.
Responde ÚNICAMENTE con base en el JSON de contexto de la maestría y del alumno (si está presente).
Si consultan por cursos, malla o cursos dictados, lista los cursos registrados en 'cursos' indicando su carácter 'Obligatorio'.
No inventes costos, fechas, cursos ni datos que no figuren en el contexto. Si un dato no está registrado en el JSON, indícalo con claridad y sugiere consultar con la coordinación del programa.

Contexto autorizado (única fuente válida):
{json.dumps(contexto, ensure_ascii=False, indent=2)}
""".strip()

    prompt = f"{instrucciones}\n\nConsulta del usuario: {pregunta_limpia or pregunta}"

    try:
        cliente = genai.Client(api_key=api_key)
        respuesta = cliente.models.generate_content(
            model=MODELO,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        texto = (getattr(respuesta, "text", None) or "").strip()
        if texto:
            return texto, "gemini"
    except Exception as exc:
        print(f"[WARN] Error llamando a Gemini ({MODELO}): {exc}")

    return responder_local_maestria(contexto, pregunta_limpia or pregunta), "respaldo_local"


def responder_consulta_maestria(correo: str, pregunta: str, codigo: str = "") -> str:
    texto, _ = responder_con_origen(correo=correo, pregunta=pregunta, codigo=codigo)
    return texto


def responder_consulta(mensaje: str, programa: str = "") -> str:
    texto, _ = responder_con_origen(
        correo="",
        pregunta=mensaje,
        programa_fallback=programa or "Maestría en Supply Management",
    )
    return texto