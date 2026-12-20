"""Paso 5. Responder: buscar los fragmentos y pedirle al modelo que redacte.

Esto es el RAG (Retrieval-Augmented Generation, generación aumentada por
recuperación): el modelo no responde "de memoria", responde leyendo los
fragmentos que encontró la búsqueda.

Este archivo no sabe nada de Telegram ni de WhatsApp: recibe una pregunta y
devuelve una respuesta. Por eso el mismo núcleo sirve para cualquier canal.

Prueba:  python -m rag.responder "¿Cómo pido una cita?"
"""
import sys

import ollama

from config import DISTANCIA_MAXIMA, MODELO_LLM
from rag.base_vectorial import buscar

INSTRUCCIONES = INSTRUCCIONES = """Eres el Asistente Virtual de la IPS Minga.
Responde ÚNICAMENTE con la información que aparece en el CONTEXTO entregado.
Reglas obligatorias:
1. Si la respuesta no está en el contexto, responde exactamente:
   "No encuentro esa información en los documentos de la IPS Minga. Por favor comuníquese con la oficina de atención al usuario."
2. Si la pregunta es de un tema ajeno a la IPS (chistes, recetas, política, tareas, etc.), recházala con ese mismo mensaje.
3. No inventes horarios, teléfonos, direcciones ni des diagnósticos médicos.
4. Al final de tu respuesta, indica siempre de qué documento salió la información."""

SIN_INFORMACION = (
    "No encuentro esa información en los documentos de la IPS Minga. "
    "Por favor comuníquese con la oficina de atención al usuario."
)


def armar_contexto(fragmentos):
    """Une los fragmentos encontrados en un solo texto para el modelo."""
    return "\n\n".join(f["texto"] for f in fragmentos)


def responder(pregunta, modelo=MODELO_LLM):
    """Devuelve (respuesta, fuentes) para una pregunta del usuario."""
    fragmentos = buscar(pregunta)                                  # R: recuperar
    if not fragmentos or fragmentos[0]["distancia"] > DISTANCIA_MAXIMA:  # nada se parece a la pregunta:
        return SIN_INFORMACION, []                                 # no se le pregunta al modelo
    mensajes = [
        {"role": "system", "content": INSTRUCCIONES},
        {"role": "user", "content": f"CONTEXTO:\n{armar_contexto(fragmentos)}\n\n"
                                    f"PREGUNTA DEL USUARIO: {pregunta}"},   # A: aumentar
    ]
    salida = ollama.chat(model=modelo, messages=mensajes,
                         options={"temperature": 0.2}, think=False)  # G: generar
    fuentes = []
    for f in fragmentos:                                           # documentos usados, sin repetir
        fuente = f"{f['documento']} ({f['ubicacion']})"
        if fuente not in fuentes:
            fuentes.append(fuente)
    return salida.message.content.strip(), fuentes


if __name__ == "__main__":
    pregunta = sys.argv[1] if len(sys.argv) > 1 else "¿Cómo pido una cita?"
    respuesta, fuentes = responder(pregunta)
    print(f"\nUsuario: {pregunta}\n\nAsistente: {respuesta}\n")
    print("Fuentes consultadas:")
    for fuente in fuentes or ["ninguna: la pregunta no se parece a ningún documento"]:
        print(f"  - {fuente}")

def responder_detallado(pregunta):
    respuesta, fuentes = responder(pregunta)
    respondida = bool(fuentes) and "no encuentro esa información" not in respuesta.lower()
    return {
        "respuesta": respuesta,
        "fuentes": fuentes,
        "documento": fuentes[0].split(" (")[0] if fuentes else "",
        "respondida": respondida,
        "distancia": None,
    }
