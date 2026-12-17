"""
servidos_maestrias.py — API + servidor web del Portal de Maestrías ESAN.

Arranque (desde la carpeta que contiene este archivo):
    python -m uvicorn servidos_maestrias:app --host 127.0.0.1 --port 8000

Luego abre:  http://127.0.0.1:8000/   (sirve el portal, las fuentes y las imágenes)

Endpoints:
    GET  /api/salud    -> estado del servidor y si hay GEMINI_API_KEY
    GET  /api/metricas -> métricas consolidadas desde eventos_portal.json
    POST /api/sesion   -> {correo, codigo}                       valida al alumno y devuelve SU maestría
    POST /api/evento   -> {correo, codigo, maestria, seccion}    registra vista/clic de sección real
    POST /api/chat     -> {correo, codigo, pregunta, coordinador?}  respuesta del Asistente ESAN
"""
import importlib
import json
import os
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agente_maestrias import (
    MAX_LARGO_PREGUNTA,
    MODELO,
    obtener_contexto_alumno,
    responder_con_origen,
)

BASE_DIR = Path(__file__).resolve().parent
CARPETA_PORTAL = BASE_DIR / "portal-maestrias-esan"
CARPETA_DATOS = CARPETA_PORTAL / "datos"
RUTA_LOG_EVENTOS = CARPETA_DATOS / "eventos_portal.json"
_LOCK_LOG = Lock()


class EventoSeccion(BaseModel):
    correo: str = Field("", max_length=120)
    codigo: str = Field("", max_length=20)
    maestria: str = Field("", max_length=200)
    seccion: str = Field(..., max_length=80)


def _clasificar_tema_fallback(pregunta: str) -> str:
    t = (pregunta or "").lower()
    if any(k in t for k in ("curso", "malla", "credito", "crédito", "silabo", "sílabo", "periodo")):
        return "Cursos y malla"
    if any(
        k in t
        for k in (
            "retiro",
            "tramite",
            "trámite",
            "constancia",
            "certificado",
            "matricula",
            "matrícula",
            "pago",
            "idioma",
            "reincorpor",
        )
    ):
        return "Trámites y pagos"
    if any(k in t for k in ("viaje", "madrid", "barcelona", "esic", "mayo 2027", "visa", "ministerio")):
        return "Viaje 2027"
    if any(k in t for k in ("tesis", "grado", "similitud", "originalidad", "asesor")):
        return "Grado y tesis"
    if any(
        k in t
        for k in ("coordinador", "coordinadora", "correo", "telefono", "teléfono", "contacto", "asesor")
    ):
        return "Contacto"
    return "Otros"


def _normalizar_seccion_metricas(sec: str) -> str:
    raw = str(sec or "").strip()
    mapa = {
        "academico": "1. Académico",
        "1. académico": "1. Académico",
        "1. academico": "1. Académico",
        "malla": "2. Cursos y malla",
        "2. cursos y malla": "2. Cursos y malla",
        "viaje": "3. Viaje 2027",
        "3. viaje 2027": "3. Viaje 2027",
        "tramites": "4. Trámites",
        "4. trámites": "4. Trámites",
        "4. tramites": "4. Trámites",
        "grado": "5. Grado y tesis",
        "5. grado y tesis": "5. Grado y tesis",
        "coordinacion": "6. Contacto",
        "contacto": "6. Contacto",
        "6. contacto": "6. Contacto",
    }
    return mapa.get(raw.lower(), raw)


def _registrar_evento_fallback(
    tipo: str,
    codigo: str = "",
    maestria: str = "",
    extra: Optional[dict] = None,
) -> None:
    ahora = datetime.now()
    registro = {
        "timestamp": ahora.isoformat(timespec="seconds"),
        "fecha": ahora.strftime("%Y-%m-%d"),
        "tipo": tipo,
        "codigo": str(codigo or "").strip(),
        "maestria": str(maestria or "").strip(),
    }
    if extra:
        registro.update(extra)

    with _LOCK_LOG:
        RUTA_LOG_EVENTOS.parent.mkdir(parents=True, exist_ok=True)
        datos = []
        if RUTA_LOG_EVENTOS.exists():
            try:
                raw = RUTA_LOG_EVENTOS.read_text(encoding="utf-8").strip()
                if raw:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        datos = parsed
            except Exception:
                datos = []
        datos.append(registro)
        RUTA_LOG_EVENTOS.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def _cargar_modulo_log():
    candidatos = [
        "resultados.maestrias_log",
        "resultados.maestrías_log",
        "maestrias_log",
        "maestrías_log",
    ]
    for mod_name in candidatos:
        try:
            return importlib.import_module(mod_name)
        except ModuleNotFoundError:
            continue
    return None


_mod_log = _cargar_modulo_log()
if _mod_log is not None:
    if hasattr(_mod_log, "EventoSeccion"):
        EventoSeccion = getattr(_mod_log, "EventoSeccion")
    _clasificar_tema = getattr(_mod_log, "_clasificar_tema", _clasificar_tema_fallback)
    registrar_evento = getattr(_mod_log, "registrar_evento", _registrar_evento_fallback)
else:
    _clasificar_tema = _clasificar_tema_fallback
    registrar_evento = _registrar_evento_fallback


def _leer_eventos_log() -> list[dict]:
    if not RUTA_LOG_EVENTOS.exists():
        return []
    try:
        raw = RUTA_LOG_EVENTOS.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _construir_metricas_desde_log(filtro_maestria: str = "") -> dict:
    eventos = _leer_eventos_log()
    filtro = (filtro_maestria or "").strip().lower()

    secciones_base = [
        "1. Académico",
        "2. Cursos y malla",
        "3. Viaje 2027",
        "4. Trámites",
        "5. Grado y tesis",
        "6. Contacto",
    ]
    vistas_por_seccion = {s: 0 for s in secciones_base}
    conteo_documentos: dict[str, int] = {}
    conteo_preguntas: dict[str, int] = {}
    conteo_temas: dict[str, int] = {}
    usuarios_unicos: set[str] = set()

    total_sesiones = 0
    total_consultas = 0
    total_aperturas_pdf = 0
    total_aperturas_docs = 0

    for ev in eventos:
        if not isinstance(ev, dict):
            continue
        maes_ev = str(ev.get("maestria", "")).strip().lower()
        if filtro and maes_ev and maes_ev != filtro:
            continue

        tipo = str(ev.get("tipo", "")).strip()
        codigo = str(ev.get("codigo", "")).strip()
        if codigo and codigo != "ADMIN-ESAN":
            usuarios_unicos.add(codigo)

        if tipo == "login":
            total_sesiones += 1
        elif tipo == "seccion":
            sec_norm = _normalizar_seccion_metricas(ev.get("seccion", ""))
            if sec_norm:
                vistas_por_seccion[sec_norm] = vistas_por_seccion.get(sec_norm, 0) + 1
        elif tipo == "documento":
            doc_nombre = str(ev.get("documento", "")).strip()
            if doc_nombre:
                total_aperturas_docs += 1
                es_pdf = bool(ev.get("esPdf")) or bool(ev.get("es_pdf")) or ".pdf" in doc_nombre.lower()
                if es_pdf:
                    total_aperturas_pdf += 1
                conteo_documentos[doc_nombre] = conteo_documentos.get(doc_nombre, 0) + 1
        elif tipo == "consulta_chat":
            total_consultas += 1
            pregunta = str(ev.get("pregunta") or ev.get("pregunta_resumen") or "").strip()
            if pregunta:
                conteo_preguntas[pregunta] = conteo_preguntas.get(pregunta, 0) + 1
            tema = str(ev.get("tema") or _clasificar_tema(pregunta)).strip()
            conteo_temas[tema] = conteo_temas.get(tema, 0) + 1

    top_documentos = [
        {"documento": doc, "vistas": cnt}
        for doc, cnt in sorted(conteo_documentos.items(), key=lambda x: x[1], reverse=True)
    ]
    top_preguntas = [
        {"pregunta": preg, "veces": cnt}
        for preg, cnt in sorted(conteo_preguntas.items(), key=lambda x: x[1], reverse=True)
    ]

    return {
        "ok": True,
        "fuente": "backend_local",
        "resumen": {
            "alumnosUnicos": len(usuarios_unicos),
            "totalSesiones": total_sesiones,
            "totalConsultas": total_consultas,
            "totalAperturasPdf": total_aperturas_pdf,
            "totalAperturasDocs": total_aperturas_docs,
            "documentoMasConsultado": top_documentos[0] if top_documentos else None,
            "preguntaMasFrecuente": top_preguntas[0] if top_preguntas else None,
        },
        "alumnosActivos": sorted(usuarios_unicos),
        "vistasPorSeccion": vistas_por_seccion,
        "topDocumentos": top_documentos[:10],
        "topPreguntas": top_preguntas[:10],
        "conteoTemas": conteo_temas,
    }


app = FastAPI(title="API Portal Maestrías ESAN")

if CARPETA_DATOS.is_dir():
    app.mount("/datos", StaticFiles(directory=str(CARPETA_DATOS)), name="datos_raiz")
    app.mount(
        "/portal-maestrias-esan/datos",
        StaticFiles(directory=str(CARPETA_DATOS)),
        name="datos_portal",
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["null"],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class Credenciales(BaseModel):
    correo: str = Field(..., max_length=120, description="Correo institucional o código de alumno")
    codigo: str = Field(..., max_length=20, description="Contraseña del portal = código de alumno")


class Coordinador(BaseModel):
    nombre: str = ""
    cargo: str = ""
    telefono: str = ""
    correo: str = ""


class ConsultaChat(Credenciales):
    pregunta: str = Field(..., max_length=MAX_LARGO_PREGUNTA * 2)
    coordinador: Optional[Coordinador] = None


_CODIGOS_HTTP = {
    "alumno_no_encontrado": 404,
    "clave_incorrecta": 401,
    "maestria_no_encontrada": 404,
    "datos_no_disponibles": 500,
}


def _error(contexto: dict) -> JSONResponse:
    return JSONResponse(
        status_code=_CODIGOS_HTTP.get(contexto.get("codigo_error"), 400),
        content={"error": contexto["error"], "codigo_error": contexto.get("codigo_error")},
    )


@app.get("/api/salud")
def salud():
    return {
        "ok": True,
        "gemini_configurado": bool(os.environ.get("GEMINI_API_KEY")),
        "modelo": MODELO,
    }


@app.get("/api/metricas")
def obtener_metricas(maestria: str = ""):
    return _construir_metricas_desde_log(maestria)


@app.post("/api/sesion")
def iniciar_sesion(datos: Credenciales):
    contexto = obtener_contexto_alumno(datos.correo, datos.codigo)
    if "error" in contexto:
        return _error(contexto)

    registrar_evento(
        "login",
        codigo=contexto["alumno"].get("codigo", datos.codigo),
        maestria=contexto["alumno"].get("maestria", ""),
        extra={"correo": contexto["alumno"].get("correo", datos.correo)},
    )
    return contexto


@app.post("/api/evento")
def registrar_evento_seccion(ev: EventoSeccion):
    registrar_evento(
        "seccion",
        codigo=ev.codigo,
        maestria=ev.maestria,
        extra={"seccion": ev.seccion.strip().lower()},
    )
    return {"ok": True}


@app.post("/api/chat")
def chat_maestria(req: ConsultaChat):
    contexto = obtener_contexto_alumno(req.correo, req.codigo)
    if "error" in contexto:
        return _error(contexto)

    texto, origen = responder_con_origen(
        req.correo,
        req.pregunta,
        req.codigo,
        req.coordinador.model_dump() if req.coordinador else None,
    )

    registrar_evento(
        "consulta_chat",
        codigo=contexto["alumno"].get("codigo", req.codigo),
        maestria=contexto["alumno"].get("maestria", ""),
        extra={
            "tema": _clasificar_tema(req.pregunta),
            "origen": origen,
            "pregunta_resumen": (req.pregunta or "").strip()[:120],
        },
    )
    return {"respuesta": texto, "origen": origen}


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/portal-maestrias-esan/")


for _ruta, _carpeta in (("/images", BASE_DIR / "images"), ("/assets", BASE_DIR / "assets")):
    if _carpeta.is_dir():
        app.mount(_ruta, StaticFiles(directory=_carpeta), name=_ruta.strip("/"))

if CARPETA_PORTAL.is_dir():
    app.mount("/portal-maestrias-esan", StaticFiles(directory=CARPETA_PORTAL, html=True), name="portal")