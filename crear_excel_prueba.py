"""
PASO 1: Crear un Excel de prueba con 121 respuestas INVENTADAS (mayo a octubre de 2026).

Estos datos son ficticios, solo para practicar. No son datos reales.
Ejecuta:  python crear_excel_prueba.py
Resultado: el archivo "datos/encuesta_prueba.xlsx" (la carpeta de donde lee el agente).
"""

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

# "semilla": hace que los datos inventados salgan iguales cada vez que lo ejecutas
random.seed(42)

MESES = [5, 6, 7, 8, 9, 10]   # mayo a octubre de 2026
RESPUESTAS_POR_MES = 20

# Espacios inventados, agrupados por tipo de espacio
ESPACIOS = {
    "Baño": ["Baño Pabellón A", "Baño Pabellón C"],
    "Biblioteca": ["Biblioteca Central", "Biblioteca de Posgrado"],
    "Comedor": ["Comedor Principal", "Cafetería Norte"],
    "Cubículo": ["Cubículos de Estudio 2do piso"],
    "Laboratorio": ["Laboratorio de Cómputo 1", "Laboratorio de Idiomas"],
}

# Comentarios inventados: unos buenos (nota alta) y otros malos (nota baja)
COMENTARIOS = {
    "Baño": {
        "bueno": ["Siempre está limpio y huele bien.",
                  "Hay papel y jabón todo el día, muy bien."],
        "malo": ["Faltaba papel higiénico en la tarde.",
                 "El secador de manos no funciona hace semanas.",
                 "Huele mal y el piso estaba mojado."],
    },
    "Biblioteca": {
        "bueno": ["Muy silenciosa, ideal para concentrarse.",
                  "El personal es amable y encuentra los libros rápido."],
        "malo": ["El wifi se cae a cada rato.",
                 "Faltan enchufes para cargar la laptop.",
                 "Hace mucho calor, el aire acondicionado no alcanza."],
    },
    "Comedor": {
        "bueno": ["La comida es rica y a buen precio.",
                  "Atienden rápido incluso a la hora punta."],
        "malo": ["La cola es muy larga al mediodía.",
                 "No hay suficientes mesas, hay que comer parado.",
                 "Los precios subieron mucho este ciclo."],
    },
    "Cubículo": {
        "bueno": ["Reservar por la app es fácil.",
                  "Cómodo para trabajos en grupo."],
        "malo": ["Nunca hay cubículos libres en semana de exámenes.",
                 "Faltan enchufes y la pizarra no tiene plumones.",
                 "Se escucha todo el ruido del pasillo."],
    },
    "Laboratorio": {
        "bueno": ["Las computadoras son rápidas y tienen el software del curso.",
                  "El técnico ayuda cuando algo falla."],
        "malo": ["Varias computadoras no prenden.",
                 "El wifi es lento para descargar programas.",
                 "Hace calor cuando el laboratorio está lleno."],
    },
}


def crear_respuesta(fecha_inicio):
    """Inventa UNA respuesta de encuesta."""
    tipo = random.choice(list(ESPACIOS))
    espacio = random.choice(ESPACIOS[tipo])
    calificacion = random.randint(1, 5)  # escala de 1 (muy malo) a 5 (excelente)
    grupo = "bueno" if calificacion >= 4 else "malo"
    comentario = random.choice(COMENTARIOS[tipo][grupo])
    fecha = fecha_inicio + timedelta(days=random.randint(0, 27))  # siempre dentro del mes
    return {
        "fecha": fecha,
        "espacio": espacio,
        "tipo de espacio": tipo,
        "calificación": calificacion,
        "comentario": comentario,
    }


# Personas INVENTADAS para probar la limpieza de datos personales
PERSONAS = [("Juan Pérez", "juan@mail.com"), ("María López", "maria.lopez@mail.com"),
            ("Carlos Quispe", "cquispe@mail.com"), ("Ana Torres", "ana.torres@mail.com"),
            ("Luis Ramírez", "lramirez@mail.com")]

# Comentario con datos personales (inventados) para comprobar que se limpian
COMENTARIO_CON_DATOS = ("Hola, soy Juan Pérez, mi correo es juan@mail.com, mi número es "
                        "987654321 y mi código es 20201234. El baño siempre está sucio.")


def main():
    # Respuestas repartidas en varios meses, para poder ver la evolución por mes
    filas = [crear_respuesta(date(2026, mes, 1))
             for mes in MESES for _ in range(RESPUESTAS_POR_MES)]
    filas.append({"fecha": date(2026, 10, 15), "espacio": "Baño Pabellón A",
                  "tipo de espacio": "Baño", "calificación": 1, "comentario": COMENTARIO_CON_DATOS})
    azar_personas = random.Random(7)  # aparte, para no cambiar las respuestas de arriba
    for fila in filas:
        nombre, correo = azar_personas.choice(PERSONAS)
        fila["Nombre"], fila["Correo electrónico"] = nombre, correo
    filas[-1]["Nombre"], filas[-1]["Correo electrónico"] = PERSONAS[0]
    tabla = pd.DataFrame(filas).sort_values("fecha")
    carpeta_datos = Path(__file__).resolve().parent / "datos"
    carpeta_datos.mkdir(exist_ok=True)
    tabla.to_excel(carpeta_datos / "encuesta_prueba.xlsx", index=False)
    print(f"Listo: se creó 'datos/encuesta_prueba.xlsx' con {len(tabla)} respuestas inventadas "
          "(con columnas Nombre y Correo electrónico de personas ficticias).")


if __name__ == "__main__":
    main()
