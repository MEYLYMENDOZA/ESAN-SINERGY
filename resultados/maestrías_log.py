from datetime import datetime
import json
from pathlib import Path
from threading import Lock
from typing import Optional
from pydantic import BaseModel, Field

# Como este archivo está en AGENTE QR_CX ESAN/resultados/, subimos dos niveles a la raíz del proyecto
RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_LOG_EVENTOS = RAIZ_PROYECTO / "portal-maestrias-esan" / "datos" / "eventos_portal.json"
_LOCK_LOG = Lock()


class EventoSeccion(BaseModel):
    correo: str = Field("", max_length=120)
    codigo: str = Field("", max_length=20)
    maestria: str = Field("", max_length=200)
    seccion: str = Field(..., max_length=80)


def _clasificar_tema(pregunta: str) -> str:
    t = (pregunta or "").lower()
    if any(k in t for k in ("curso", "malla", "credito", "crédito", "silabo", "sílabo", "periodo")):
        return "cursos_creditos"
    if any(k in t for k in ("retiro", "tramite", "trámite", "constancia", "certificado", "matricula", "matrícula", "pago")):
        return "tramites_retiro"
    if any(k in t for k in ("viaje", "madrid", "barcelona", "esic", "mayo 2027", "visa", "ministerio")):
        return "viaje_internacional"
    if any(k in t for k in ("coordinador", "coordinadora", "correo", "telefono", "teléfono", "contacto", "asesor")):
        return "coordinacion"
    return "otros"


def registrar_evento(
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
                contenido = RUTA_LOG_EVENTOS.read_text(encoding="utf-8").strip()
                if contenido:
                    datos = json.loads(contenido)
                if not isinstance(datos, list):
                    datos = []
            except Exception:
                datos = []
        datos.append(registro)
        RUTA_LOG_EVENTOS.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )