"""
servidos_maestrias.py — API + servidor web del Portal de Maestrías ESAN.

Arranque (desde la carpeta que contiene este archivo):
    python -m uvicorn servidos_maestrias:app --host 127.0.0.1 --port 8000

Luego abre:  http://127.0.0.1:8000/   (sirve el portal, las fuentes y las imágenes)

Endpoints:
    GET  /api/salud    -> estado del servidor y si hay GEMINI_API_KEY
    POST /api/sesion   -> {correo, codigo}                       valida al alumno y devuelve SU maestría
    POST /api/chat     -> {correo, codigo, pregunta, coordinador?}  respuesta del Asistente ESAN
"""
import os
from pathlib import Path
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

app = FastAPI(title="API Portal Maestrías ESAN")

if CARPETA_DATOS.exists():
    app.mount("/datos", StaticFiles(directory=str(CARPETA_DATOS)), name="datos_raiz")
    app.mount("/portal-maestrias-esan/datos", StaticFiles(directory=str(CARPETA_DATOS)), name="datos_portal")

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
    return contexto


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
    return {"respuesta": texto, "origen": origen}


@app.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/portal-maestrias-esan/")


for _ruta, _carpeta in (("/images", BASE_DIR / "images"), ("/assets", BASE_DIR / "assets")):
    if _carpeta.is_dir():
        app.mount(_ruta, StaticFiles(directory=_carpeta), name=_ruta.strip("/"))

app.mount("/portal-maestrias-esan", StaticFiles(directory=CARPETA_PORTAL, html=True), name="portal")