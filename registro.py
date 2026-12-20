"""Guarda cada pregunta del bot en PostgreSQL, sin nombres ni usuarios de Telegram.

La persona se identifica con un código anónimo: un hash del id de Telegram mezclado con una
frase secreta (SAL_ANONIMA, en .env). Sin esa frase no se puede volver al id original.
Si PostgreSQL falla, el bot sigue respondiendo: el registro nunca debe tumbar la atención.
"""
import hashlib
import logging

from config import REGISTRAR_CONVERSACIONES, SAL_ANONIMA

log = logging.getLogger(__name__)


def codigo_anonimo(chat_id):
    """12 caracteres que identifican a la persona sin revelar quién es."""
    return hashlib.sha256(f"{SAL_ANONIMA}:{chat_id}".encode()).hexdigest()[:12]


def guardar(persona, pregunta, respuesta, documento, distancia, respondida, segundos):
    if not REGISTRAR_CONVERSACIONES:
        return
    try:
        import psycopg                                    # se importa aquí: sin PostgreSQL no estorba
        with psycopg.connect(connect_timeout=5) as conexion:   # datos de conexión: variables PG* del .env
            conexion.execute(
                "INSERT INTO conversaciones (persona, pregunta, respuesta, documento, distancia, respondida, segundos)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (persona, pregunta, respuesta, documento, distancia, respondida, round(segundos, 2)))
    except Exception:
        log.exception("No se pudo guardar la conversación en PostgreSQL")
