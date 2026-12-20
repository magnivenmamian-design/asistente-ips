"""Guarda en un archivo SQLite (solicitudes.db) las solicitudes de cita que llegan por el bot."""
import sqlite3
from contextlib import closing
from datetime import datetime

ARCHIVO = "solicitudes.db"

ESPECIALIDADES = [
    "Medicina General", "Pediatría", "Ginecología y Obstetricia", "Cardiología",
    "Dermatología", "Fisiatría", "Homeopatía", "Inmunología", "Nefrología",
    "Neurocirugía", "Neurología", "Oftalmología", "Ortopedia y Traumatología",
    "Otorrinolaringología", "Radiología", "Urología",
]
OTRA = "Otra / No sé"

SEDES = [
    "IPS MINGA - SANTA CLARA",
    "IPS MINGA - CIRUGÍAS",
    "IPSI MINGA - SEDE CENTRO",
]
CUALQUIERA = "Cualquiera"


def _conectar():
    con = sqlite3.connect(ARCHIVO)
    con.execute("""CREATE TABLE IF NOT EXISTS solicitudes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha TEXT NOT NULL,
        chat_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        documento TEXT NOT NULL,
        especialidad TEXT NOT NULL,
        sede TEXT NOT NULL,
        preferencia TEXT NOT NULL,
        telefono TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'pendiente')""")
    return con


def guardar(datos, chat_id):
    """Guarda una solicitud y devuelve su número (radicado)."""
    with closing(_conectar()) as con, con:
        cursor = con.execute(
            "INSERT INTO solicitudes (fecha, chat_id, nombre, documento, especialidad, sede, preferencia, telefono)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (datetime.now().strftime("%Y-%m-%d %H:%M"), chat_id, datos["nombre"], datos["documento"],
             datos["especialidad"], datos["sede"], datos["preferencia"], datos["telefono"]))
        return cursor.lastrowid


def nombre_valido(texto):
    """Mínimo dos palabras con letras. Devuelve el nombre limpio o None."""
    palabras = texto.split()
    if len(palabras) < 2 or len(texto) > 60:
        return None
    if not all(p.replace("-", "").replace(".", "").isalpha() for p in palabras):
        return None
    return " ".join(palabras).title()


def documento_valido(texto):
    """Solo números, de 5 a 12 dígitos (se aceptan puntos y espacios). Devuelve los dígitos o None."""
    digitos = texto.replace(".", "").replace(" ", "")
    return digitos if digitos.isdigit() and 5 <= len(digitos) <= 12 else None


def telefono_valido(texto):
    """Celular o fijo con indicativo (10 dígitos) o fijo local (7 dígitos). Devuelve los dígitos o None."""
    digitos = "".join(c for c in texto if c.isdigit())
    if len(digitos) == 12 and digitos.startswith("57"):
        digitos = digitos[2:]
    return digitos if len(digitos) in (7, 10) else None
