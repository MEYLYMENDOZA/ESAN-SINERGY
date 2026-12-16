"""
servidos_maestrias.py — API + servidor web del Portal de Maestrías ESAN.

Arranque (desde la carpeta que contiene este archivo):
    python -m uvicorn servidos_maestrias:app --host 127.0.0.1 --port 8000

Luego abre:  http://127.0.0.1:8000/   (sirve el portal, las fuentes y las imágenes)

Endpoints:
    GET  /api/salud    -> estado del servidor y si hay GEMINI_API_KEY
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
_LOCK_LOG = Lock()


class EventoSeccion(BaseModel):
    correo: str = Field("", max_length=120)
    codigo: str = Field("", max_length=20)
    maestria: str = Field("", max_length=200)
    seccion: str = Field(..., max_length=80)


def _clasificar_tema_fallback(pregunta: str) -> str:
    t = (pregunta or "").lower()
    if any(k in t for k in ("curso", "malla", "credito", "crédito", "silabo", "sílabo", "periodo")):
        return "cursos_creditos"
    if any(
        k in t
        for k in ("retiro", "tramite", "trámite", "constancia", "certificado", "matricula", "matrícula", "pago")
    ):
        return "tramites_retiro"
    if any(k in t for k in ("viaje", "madrid", "barcelona", "esic", "mayo 2027", "visa", "ministerio")):
        return "viaje_internacional"
    if any(
        k in t
        for k in ("coordinador", "coordinadora", "correo", "telefono", "teléfono", "contacto", "asesor")
    ):
        return "coordinacion"
    return "otros"


def _registrar_evento_fallback(
    tipo: str,
    codigo: str = "",
    maestria: str = "",
    extra: Optional[dict] = None,
) -> None:
    ruta_log = CARPETA_DATOS / "eventos_portal.json"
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
        ruta_log.parent.mkdir(parents=True, exist_ok=True)
        datos = []
        if ruta_log.exists():
            try:
                raw = ruta_log.read_text(encoding="utf-8").strip()
                if raw:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        datos = parsed
            except Exception:
                datos = []
        datos.append(registro)
        ruta_log.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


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


@app.post("/api/sesion")
def iniciar_sesion(datos: Credenciales):
    contexto = obtener_contexto_alumno(datos.correo, datos.codigo)
    if "error" in contexto:
        return _error(contexto)

    registrar_evento(
        "login",
        codigo=contexto["alumno"].get("codigo", datos.codigo),
        maestria=contexto["alumno"].get("maestria", ""),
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