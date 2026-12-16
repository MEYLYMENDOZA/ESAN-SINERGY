"""
privacidad.py — Limpieza de datos personales ANTES de enviar texto a la IA.

Funciones públicas (las usan agente_cx.py y agente_maestrias.py):

  limpiar_datos_personales(texto, lista_nombres=None) -> str
      Quita caracteres invisibles y reemplaza por marcas:
        correos            -> [correo]
        teléfonos / DNI    -> [teléfono] / [documento]
        códigos de alumno  -> [código]
        nombres propios que se le pasen en `lista_nombres` -> [nombre]

  nombres_del_excel(nombres, correos=None) -> list[str]
      Convierte nombres completos (y correos) en la lista de términos que
      `limpiar_datos_personales` debe tapar (nombre completo + cada palabra
      de 4+ letras). El nombre se conserva por compatibilidad con el agente CX.
"""
import re
import unicodedata

# Caracteres invisibles que se usan para esconder instrucciones o romper filtros.
_INVISIBLES = re.compile(r"[​-‏‪-‮⁠-⁤﻿­]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_CORREO = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Teléfonos: +51 941 364 394, 941364394, (01) 317-7200, etc. (9+ dígitos con separadores)
_TELEFONO = re.compile(r"(?<![\w])(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{1,3}\)?[\s.\-]?)?\d{3}[\s.\-]?\d{3}[\s.\-]?\d{3,4}(?![\w])")
# Códigos de alumno ESAN (7 u 8 dígitos) y DNI (8 dígitos) sueltos.
_CODIGO = re.compile(r"(?<!\d)\d{7,8}(?!\d)")

_PALABRAS_NO_NOMBRE = {
    "de", "del", "la", "las", "los", "el", "y", "e", "san", "santa", "van", "von",
}


def _sin_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def nombres_del_excel(nombres, correos=None) -> list:
    """Devuelve los términos a tapar: nombre completo, cada palabra (4+ letras) y correos."""
    terminos = set()
    for nombre in nombres or []:
        nombre = " ".join(str(nombre or "").split())
        if not nombre:
            continue
        terminos.add(nombre)
        for palabra in nombre.split():
            if len(palabra) >= 4 and _sin_acentos(palabra).lower() not in _PALABRAS_NO_NOMBRE:
                terminos.add(palabra)
    for correo in correos or []:
        correo = str(correo or "").strip()
        if correo:
            terminos.add(correo)
    # Primero lo más largo, para que "Harold Eduardo" se tape antes que "Harold".
    return sorted(terminos, key=len, reverse=True)


def limpiar_datos_personales(texto, lista_nombres=None) -> str:
    """Quita datos personales del texto que se enviará a la IA."""
    texto = "" if texto is None else str(texto)
    texto = unicodedata.normalize("NFC", texto)
    texto = _INVISIBLES.sub("", texto)
    texto = _CONTROL.sub(" ", texto)

    texto = _CORREO.sub("[correo]", texto)

    for nombre in lista_nombres or []:
        nombre = str(nombre or "").strip()
        if len(nombre) < 3:
            continue
        # Sin distinguir mayúsculas ni tildes: "perez" también tapa "Pérez".
        patron = "".join(
            re.escape(c) if c.lower() not in "aeiouáéíóúüñ" else _clase_vocal(c)
            for c in nombre
        )
        texto = re.sub(rf"(?<!\w){patron}(?!\w)", "[nombre]", texto, flags=re.IGNORECASE)

    texto = _TELEFONO.sub(_marca_numero, texto)
    texto = _CODIGO.sub("[código]", texto)
    return re.sub(r"[ \t]{2,}", " ", texto).strip()


def _clase_vocal(c: str) -> str:
    base = _sin_acentos(c).lower()
    grupos = {
        "a": "aáàäâ", "e": "eéèëê", "i": "iíìïî", "o": "oóòöô", "u": "uúùüû", "ñ": "ñn",
    }
    return "[" + grupos.get(base, base) + "]" if base in grupos else re.escape(c)


def _marca_numero(m: re.Match) -> str:
    solo_digitos = re.sub(r"\D", "", m.group(0))
    if len(solo_digitos) >= 9:
        return "[teléfono]"
    # 7–8 dígitos sin prefijo: lo resuelve la regla de códigos de alumno.
    return m.group(0)

def anonimizar_texto(texto: str) -> str:
    if not texto:
        return ""
    limpio = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[CORREO_OCULTO]", texto)
    limpio = re.sub(r"\b\d{6,8}\b", "[CODIGO_OCULTO]", limpio)
    limpio = re.sub(r"\+?\d[\d\s-]{7,14}\d", "[TELEFONO_OCULTO]", limpio)
    return limpio