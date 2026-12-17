import json
import os
import unicodedata
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types

try:
    from privacidad import limpiar_datos_personales, nombres_del_excel
except Exception:
    def limpiar_datos_personales(texto: str, lista_nombres=None) -> str:
        return texto or ""

    def nombres_del_excel(nombres=None, correos=None):
        return []


BASE_DIR = Path(__file__).resolve().parent
RUTA_MAESTRIAS = BASE_DIR / "portal-maestrias-esan" / "datos" / "maestrias.json"
RUTA_ALUMNOS = BASE_DIR / "portal-maestrias-esan" / "datos" / "alumnos_matriculados.json"
MODELO = os.environ.get("GEMINI_MODELO", "gemini-2.5-flash")
MAX_LARGO_PREGUNTA = 500

CURSOS_MADITTE_OBLIGATORIOS = [
    {"nombre": "Sistemas empresariales", "tipo": "Obligatorio"},
    {"nombre": "Estrategia y gestión empresarial", "tipo": "Obligatorio"},
    {"nombre": "Ingeniería de Software", "tipo": "Obligatorio"},
    {"nombre": "Economía de la información y transformación digital", "tipo": "Obligatorio"},
    {"nombre": "Gerencia de proyectos de tecnologías de información", "tipo": "Obligatorio"},
    {"nombre": "Gestión de innovación y el cambio en la empresa", "tipo": "Obligatorio"},
    {"nombre": "Transformative Executive Journey: Gestión eficaz del tiempo y la frustración", "tipo": "Obligatorio"},
    {"nombre": "Transformative Executive Journey: Autoconocimiento e inteligencia emocional", "tipo": "Obligatorio"},
    {"nombre": "E-Commerce y supply chain management", "tipo": "Obligatorio"},
    {"nombre": "Gestión ágil de proyectos", "tipo": "Obligatorio"},
    {"nombre": "Tecnologías para la industria 4.0", "tipo": "Obligatorio"},
    {"nombre": "Business process management", "tipo": "Obligatorio"},
    {"nombre": "Digital business models", "tipo": "Obligatorio"},
    {"nombre": "Gestión financiera", "tipo": "Obligatorio"},
    {"nombre": "Business analytics", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Creatividad y pensamiento disruptivo", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Comunicación efectiva y storytelling", "tipo": "Obligatorio"},
    {"nombre": "Gestión de talento humano", "tipo": "Obligatorio"},
    {"nombre": "Arquitectura empresarial", "tipo": "Obligatorio"},
    {"nombre": "Seguridad informática y ciberseguridad", "tipo": "Obligatorio"},
    {"nombre": "Inteligencia artificial aplicada a los negocios", "tipo": "Obligatorio"},
    {"nombre": "Gerencia de redes y telecomunicaciones", "tipo": "Obligatorio"},
    {"nombre": "Seminario de investigación I", "tipo": "Obligatorio"},
    {"nombre": "Gestión de servicios de TIC", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Networking y desarrollo de relaciones", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Gestión de la marca personal", "tipo": "Obligatorio"},
    {"nombre": "Seminario internacional", "tipo": "Obligatorio"},
    {"nombre": "Aspectos legales éticos y de sostenibilidad en entornos digitales", "tipo": "Obligatorio"},
    {"nombre": "Marketing digital", "tipo": "Obligatorio"},
    {"nombre": "Tecnologías emergentes", "tipo": "Obligatorio"},
    {"nombre": "Dirección de tecnologías de información", "tipo": "Obligatorio"},
    {"nombre": "Planeamiento estratégico de tecnologías de información", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Liderazgo inspirador y coaching", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Desarrollo y gestión de equipos de alto desempeño", "tipo": "Obligatorio"},
    {"nombre": "Transformative executive journey: Negociación y manejo de conflictos", "tipo": "Obligatorio"},
    {"nombre": "Seminario de Investigación II", "tipo": "Obligatorio"},
]


def _normalizar(texto: str) -> str:
    s = (texto or "").strip().lower()
    s = "".join(
        c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn"
    )
    s = s.replace("tecnologias", "tecnologia").replace("empresariales", "empresarial")
    return " ".join(s.split())


def _cargar_json(ruta: Path):
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo {ruta.name}")
    with open(ruta, "r", encoding="utf-8") as f:
        return json.load(f)


def _asegurar_cursos_programa(programa: dict) -> dict:
    prog = dict(programa)
    prog_id = str(prog.get("id", "")).strip().lower()
    nombre_norm = _normalizar(str(prog.get("nombre", "")))
    es_maditte = (
        prog_id == "direccion-tecnologias-transformacion-empresarial"
        or "direccion de tecnologia" in nombre_norm
        or "transformacion empresarial" in nombre_norm
    )
    if es_maditte and not prog.get("cursos"):
        prog["cursos"] = CURSOS_MADITTE_OBLIGATORIOS
        prog["cantidad_cursos"] = len(CURSOS_MADITTE_OBLIGATORIOS)
    return prog


def obtener_contexto_alumno(correo: str, codigo: str = "") -> dict:
    try:
        alumnos = _cargar_json(RUTA_ALUMNOS)
        maestrias = _cargar_json(RUTA_MAESTRIAS)
    except Exception as exc:
        return {
            "error": f"No se pudieron cargar los datos del portal: {exc}",
            "codigo_error": "datos_no_disponibles",
        }

    entrada = (correo or "").strip().lower()
    codigo_ingresado = (codigo or "").strip()
    codigo_desde_correo = entrada.split("@")[0].strip() if "@" in entrada else entrada

    alumno = next(
        (
            a
            for a in alumnos
            if str(a.get("correo", "")).strip().lower() == entrada
            or (codigo_desde_correo and str(a.get("codigo", "")).strip().lower() == codigo_desde_correo)
        ),
        None,
    )
    if not alumno:
        return {
            "error": "No se encontró el correo o código en alumnos_matriculados.json.",
            "codigo_error": "alumno_no_encontrado",
        }

    codigo_real = str(alumno.get("codigo", "")).strip()
    if codigo_ingresado and codigo_real and codigo_ingresado != codigo_real:
        return {
            "error": "La contraseña (código de alumno) no coincide.",
            "codigo_error": "clave_incorrecta",
        }

    maestria_raw = str(alumno.get("maestria", "")).strip()
    maestria_norm = _normalizar(maestria_raw)
    promo_alumno = str(alumno.get("promocion", "")).strip().lower()

    programa = next(
        (
            m
            for m in maestrias
            if _normalizar(str(m.get("nombre", ""))) == maestria_norm
            or _normalizar(str(m.get("id", ""))) == maestria_norm
            or (promo_alumno and str(m.get("codigo_promo", "")).strip().lower() == promo_alumno)
        ),
        None,
    )
    if not programa:
        return {
            "error": f"No se encontró la maestría '{maestria_raw}' en maestrias.json.",
            "codigo_error": "maestria_no_encontrada",
        }

    programa_enriquecido = _asegurar_cursos_programa(programa)

    return {
        "alumno": {
            "correo": alumno.get("correo", ""),
            "codigo": codigo_real,
            "nombre": alumno.get("nombre", ""),
            "promocion": alumno.get("promocion", ""),
            "carrera_previa": alumno.get("carrera_previa", alumno.get("carrera", "")),
            "maestria": programa_enriquecido.get("nombre") or maestria_raw,
        },
        "maestria": programa_enriquecido,
    }


def responder_local_maestria(contexto: dict, pregunta: str) -> str:
    programa = contexto.get("maestria", {})
    nombre_prog = programa.get("nombre", "tu maestría")
    cursos = programa.get("cursos") or []
    t = _normalizar(pregunta)

    if any(k in t for k in ("curso", "malla", "silabo", "obligatorio")):
        if cursos:
            lineas = [f"Cursos registrados para {nombre_prog}:"]
            for idx, c in enumerate(cursos, start=1):
                if isinstance(c, dict):
                    lineas.append(f"{idx}. {c.get('nombre', '')} ({c.get('tipo', 'Obligatorio')})")
                else:
                    lineas.append(f"{idx}. {c}")
            return "\n".join(lineas)

    return (
        f"Información disponible para {nombre_prog}. "
        "Si necesitas un dato específico que no aparezca en el portal, consulta con la coordinación del programa."
    )


def responder_con_origen(
    correo: str,
    pregunta: str,
    codigo: str = "",
    coordinador: Optional[dict] = None,
) -> tuple[str, str]:
    contexto = obtener_contexto_alumno(correo, codigo)
    if "error" in contexto:
        return contexto["error"], "error"

    if coordinador:
        contexto["coordinador_portal"] = coordinador

    pregunta_recortada = (pregunta or "")[: MAX_LARGO_PREGUNTA * 2]
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return responder_local_maestria(contexto, pregunta_recortada), "respaldo_local"

    nombre_alumno = contexto["alumno"].get("nombre", "")
    correo_alumno = contexto["alumno"].get("correo", "")
    lista_nombres = nombres_del_excel(
        [nombre_alumno] if nombre_alumno else [],
        [correo_alumno] if correo_alumno else [],
    )
    pregunta_limpia = limpiar_datos_personales(pregunta_recortada, lista_nombres=lista_nombres)

    instrucciones = f"""
Eres el Asistente ESAN del portal de Maestrías ESAN.
Responde ÚNICAMENTE con base en el JSON de contexto del alumno y de su maestría asignada.
Si el alumno pregunta por cursos, malla o cursos dictados, lista los cursos registrados en 'cursos' indicando su carácter 'Obligatorio'.
No inventes costos, fechas, cursos ni datos que no figuren en el contexto. Si un dato no está registrado en el JSON, indícalo con claridad y sugiere consultar con la coordinación del programa.
Si el alumno pregunta por orientación o afinidad según su carrera previa, revisa 'carrera_previa' del alumno y 'carreras_afines' / 'enfoque' de la maestría.

Contexto autorizado (única fuente válida):
{json.dumps(contexto, ensure_ascii=False, indent=2)}
""".strip()

    try:
        cliente = genai.Client(api_key=api_key)
        respuesta = cliente.models.generate_content(
            model=MODELO,
            contents=pregunta_limpia,
            config=types.GenerateContentConfig(
                system_instruction=instrucciones,
                temperature=0.2,
            ),
        )
        texto = (getattr(respuesta, "text", None) or "").strip()
        if texto:
            return texto, "gemini"
    except Exception as exc:
        print(f"[WARN] Error llamando a Gemini ({MODELO}): {exc}")

    return responder_local_maestria(contexto, pregunta_limpia), "respaldo_local"


def responder_consulta_maestria(correo: str, pregunta: str, codigo: str = "") -> str:
    texto, _ = responder_con_origen(correo, pregunta, codigo=codigo)
    return texto