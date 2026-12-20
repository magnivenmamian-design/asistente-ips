"""Bot de Telegram de la IPS. Antes: python indexar.py. Luego: python bot_telegram.py"""
import asyncio
import logging
import os
from pathlib import Path
import re
import time
import unicodedata

from dotenv import load_dotenv
import psycopg2
from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.constants import ChatAction
from telegram.error import TimedOut
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

import solicitudes
from rag.responder import responder

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")

log = logging.getLogger(__name__)

BIENVENIDA = (
    "¡Hola! Soy el Asistente Virtual de la IPS MINGA 🏥\n\n"
    "Respondo únicamente con base en los documentos oficiales de la IPS "
    "(citas, sedes, horarios, especialidades y PQRS), y puedo recibir tu solicitud de cita.\n"
    "No atiendo preguntas de otros temas. Si es una urgencia, llame al 123."
)

URGENCIA = (
    "⚠️ Esto puede ser una urgencia. Llame al 123 o acuda de inmediato "
    "al servicio de urgencias más cercano. No espere respuesta por este chat."
)

# Frases sin tildes que activan el aviso de urgencia (amplíe la lista con la IPS)
ALARMAS = re.compile(
    r"dolor (de|en el) pecho|no puedo respirar|no respira|dificultad para respirar|"
    r"desmay|convulsi|inconsciente|sangrado|sangrando|suicid|quitarme la vida"
)

BTN_CITA = "📅 Solicitar una cita"
BOTONES = ReplyKeyboardMarkup(
    [
        [BTN_CITA],
        ["¿Cuál es el horario de atención?", "¿Dónde quedan las sedes?"],
        ["¿Qué especialidades tienen?", "¿Cómo pongo una queja?"],
    ],
    resize_keyboard=True,
)

CORTESIA = set(
    "hola holi hey saludos buenas buenos buen dia dias tarde tardes noche noches "
    "que tal como estas esta usted muy bien ok vale listo perfecto genial "
    "gracias muchas mil amable chao adios hasta luego pronto".split()
)


def get_db_connection():
    if not DATABASE_URL:
        raise ValueError("No se encontró DATABASE_URL en el archivo .env")
    return psycopg2.connect(DATABASE_URL)


def probar_conexion():
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM conversaciones;")
        total = cur.fetchone()[0]
        print(f"Conexión OK a asistente_ips. Filas en conversaciones: {total}")
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


def guardar_conversacion(
    persona,
    pregunta,
    respuesta,
    documento=None,
    distancia=None,
    respondida=True,
    segundos=0.0,
):
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO conversaciones (
                persona, pregunta, respuesta, documento, distancia, respondida, segundos
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """,
            (persona, pregunta, respuesta, documento, distancia, respondida, segundos),
        )
        conn.commit()
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


def normalizar(texto):
    """Pasa a minúsculas y quita las tildes."""
    texto = unicodedata.normalize("NFD", texto.lower())
    return texto.encode("ascii", "ignore").decode()


def respuesta_directa(texto):
    """Urgencias y saludos se contestan sin el modelo. Si es una pregunta, devuelve None."""
    limpio = normalizar(texto)
    if ALARMAS.search(limpio):
        return URGENCIA
    palabras = set(re.findall(r"[a-z]+", limpio))
    if palabras - CORTESIA:
        return None
    if "gracias" in palabras:
        return "¡Con gusto! Si tiene otra pregunta, aquí estoy."
    if palabras & {"chao", "adios", "luego"}:
        return "¡Hasta pronto!"
    return BIENVENIDA


async def inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(BIENVENIDA, reply_markup=BOTONES)


async def mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
    inicio_t = time.perf_counter()
    pregunta = update.message.text
    persona = update.effective_user.full_name if update.effective_user else str(update.effective_chat.id)

    directa = respuesta_directa(pregunta)
    if directa:
        segundos = round(time.perf_counter() - inicio_t, 2)
        try:
            guardar_conversacion(persona, pregunta, directa, respondida=True, segundos=segundos)
        except Exception:
            log.exception("No se pudo guardar la conversación directa")
        await update.message.reply_text(directa, reply_markup=BOTONES)
        return

    await update.message.chat.send_action(ChatAction.TYPING)
    respuesta, fuentes = await asyncio.to_thread(responder, pregunta)
    documento = fuentes[0].split(" (")[0] if fuentes else None
    if documento:
        respuesta += f"\n\n📄 Fuente: {documento}"

    segundos = round(time.perf_counter() - inicio_t, 2)
    try:
        guardar_conversacion(
            persona,
            pregunta,
            respuesta,
            documento=documento,
            respondida=True,
            segundos=segundos,
        )
    except Exception:
        log.exception("No se pudo guardar la conversación")

    try:
        await update.message.reply_text(respuesta, reply_markup=BOTONES)
    except TimedOut:
        log.warning("Timeout al enviar respuesta a Telegram; reintentando una vez...")
        await asyncio.sleep(1.5)
        try:
            await update.message.reply_text(respuesta, reply_markup=BOTONES)
        except TimedOut:
            log.exception("No se pudo entregar la respuesta tras el reintento por timeout")


# ---------------------------------------------------------------- solicitud de cita
CONSENTIMIENTO, NOMBRE, DOCUMENTO, ESPECIALIDAD, SEDE, PREFERENCIA, TELEFONO, CONFIRMAR = range(8)

SI, NO = "✅ Acepto", "❌ No acepto"
ENVIAR, REINICIAR = "✅ Enviar solicitud", "✏️ Empezar de nuevo"

AVISO = (
    "📅 Voy a registrar su solicitud de cita. Le pediré: nombre, documento, especialidad, sede, "
    "preferencia de horario y teléfono.\n\n"
    "La IPS usará estos datos solo para contactarlo y gestionar su cita, conforme a la Ley 1581 de 2012. "
    "No escriba síntomas ni información clínica.\n\n"
    "Esto es una solicitud: la cita queda confirmada cuando la IPS se comunique con usted.\n\n"
    "¿Autoriza el tratamiento de estos datos? Puede escribir /cancelar en cualquier momento."
)


def teclado(opciones, columnas=2):
    filas = [opciones[i:i + columnas] for i in range(0, len(opciones), columnas)]
    return ReplyKeyboardMarkup(filas, resize_keyboard=True, one_time_keyboard=True)


async def _urgencia(update, context):
    context.user_data.pop("cita", None)
    await update.message.reply_text(URGENCIA, reply_markup=BOTONES)
    return ConversationHandler.END


async def cita_inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["cita"] = {}
    await update.message.reply_text(AVISO, reply_markup=teclado([SI, NO]))
    return CONSENTIMIENTO


async def cita_consentimiento(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text != SI:
        return await cita_cancelar(update, context)
    await update.message.reply_text("Gracias. ¿Cuál es su nombre completo?", reply_markup=ReplyKeyboardRemove())
    return NOMBRE


async def cita_nombre(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    if ALARMAS.search(normalizar(texto)):
        return await _urgencia(update, context)
    nombre = solicitudes.nombre_valido(texto)
    if not nombre:
        await update.message.reply_text("Escriba su nombre y apellido, solo con letras. Por ejemplo: María Pérez.")
        return NOMBRE
    context.user_data["cita"]["nombre"] = nombre
    await update.message.reply_text("¿Cuál es su número de documento? (solo números)")
    return DOCUMENTO


async def cita_documento(update: Update, context: ContextTypes.DEFAULT_TYPE):
    documento = solicitudes.documento_valido(update.message.text)
    if not documento:
        await update.message.reply_text("Escriba solo los números del documento, sin letras. Por ejemplo: 1061234567.")
        return DOCUMENTO
    context.user_data["cita"]["documento"] = documento
    await update.message.reply_text(
        "¿Para qué especialidad necesita la cita?",
        reply_markup=teclado(solicitudes.ESPECIALIDADES + [solicitudes.OTRA]),
    )
    return ESPECIALIDAD


async def cita_especialidad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    if texto not in solicitudes.ESPECIALIDADES + [solicitudes.OTRA]:
        await update.message.reply_text(
            "Por favor elija una opción de los botones.",
            reply_markup=teclado(solicitudes.ESPECIALIDADES + [solicitudes.OTRA]),
        )
        return ESPECIALIDAD
    context.user_data["cita"]["especialidad"] = texto
    await update.message.reply_text(
        "¿En qué sede prefiere la atención?",
        reply_markup=teclado(solicitudes.SEDES + [solicitudes.CUALQUIERA], columnas=1),
    )
    return SEDE


async def cita_sede(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    if texto not in solicitudes.SEDES + [solicitudes.CUALQUIERA]:
        await update.message.reply_text(
            "Por favor elija una opción de los botones.",
            reply_markup=teclado(solicitudes.SEDES + [solicitudes.CUALQUIERA], columnas=1),
        )
        return SEDE
    context.user_data["cita"]["sede"] = texto
    await update.message.reply_text(
        "¿Qué día y jornada le quedan mejor? Por ejemplo: «lunes en la mañana».\n"
        "La IPS atiende de lunes a sábado de 7:00 a. m. a 6:00 p. m.",
        reply_markup=ReplyKeyboardRemove(),
    )
    return PREFERENCIA


async def cita_preferencia(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = " ".join(update.message.text.split())
    if ALARMAS.search(normalizar(texto)):
        return await _urgencia(update, context)
    if not 3 <= len(texto) <= 80:
        await update.message.reply_text("Escriba en pocas palabras el día y la jornada. Por ejemplo: «martes en la tarde».")
        return PREFERENCIA
    context.user_data["cita"]["preferencia"] = texto
    await update.message.reply_text("¿A qué número de teléfono pueden comunicarse con usted?")
    return TELEFONO


async def cita_telefono(update: Update, context: ContextTypes.DEFAULT_TYPE):
    telefono = solicitudes.telefono_valido(update.message.text)
    if not telefono:
        await update.message.reply_text(
            "Escriba un celular de 10 dígitos o un fijo con indicativo. Por ejemplo: 3101234567."
        )
        return TELEFONO
    c = context.user_data["cita"]
    c["telefono"] = telefono
    resumen = (
        f"Revise su solicitud:\n\n👤 {c['nombre']}\n🪪 Documento: {c['documento']}\n"
        f"🩺 {c['especialidad']}\n🏥 {c['sede']}\n🗓️ {c['preferencia']}\n📞 {c['telefono']}"
    )
    await update.message.reply_text(resumen, reply_markup=teclado([ENVIAR, REINICIAR], columnas=1))
    return CONFIRMAR


async def cita_confirmar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text
    if texto == REINICIAR:
        context.user_data["cita"] = {}
        await update.message.reply_text("De acuerdo. ¿Cuál es su nombre completo?", reply_markup=ReplyKeyboardRemove())
        return NOMBRE
    if texto != ENVIAR:
        await update.message.reply_text(
            "Por favor elija una opción de los botones.",
            reply_markup=teclado([ENVIAR, REINICIAR], columnas=1),
        )
        return CONFIRMAR
    try:
        numero = solicitudes.guardar(context.user_data["cita"], update.effective_chat.id)
    except Exception:
        log.exception("No se pudo guardar la solicitud")
        await update.message.reply_text(
            "Tuve un problema al registrar su solicitud. Intente de nuevo en unos minutos "
            "o comuníquese con la IPS.",
            reply_markup=BOTONES,
        )
        return ConversationHandler.END
    context.user_data.pop("cita", None)
    await update.message.reply_text(
        f"✅ Su solicitud quedó registrada con el número #{numero}.\n"
        "Un funcionario de la IPS se comunicará con usted para confirmar la fecha, la hora y la sede.\n"
        "Si es una urgencia, llame al 123.",
        reply_markup=BOTONES,
    )
    return ConversationHandler.END


async def cita_cancelar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("cita", None)
    await update.message.reply_text(
        "Listo, no registré ninguna solicitud. Cuando quiera, pulse «Solicitar una cita».",
        reply_markup=BOTONES,
    )
    return ConversationHandler.END


async def cita_reiniciar_inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("cita", None)
    await inicio(update, context)
    return ConversationHandler.END


def conversacion_cita():
    texto = filters.TEXT & ~filters.COMMAND & ~filters.Regex(f"^{re.escape(BTN_CITA)}$")
    paso = lambda f: [MessageHandler(texto, f)]
    return ConversationHandler(
        entry_points=[
            CommandHandler("cita", cita_inicio),
            MessageHandler(filters.Regex(f"^{re.escape(BTN_CITA)}$"), cita_inicio),
        ],
        states={
            CONSENTIMIENTO: paso(cita_consentimiento),
            NOMBRE: paso(cita_nombre),
            DOCUMENTO: paso(cita_documento),
            ESPECIALIDAD: paso(cita_especialidad),
            SEDE: paso(cita_sede),
            PREFERENCIA: paso(cita_preferencia),
            TELEFONO: paso(cita_telefono),
            CONFIRMAR: paso(cita_confirmar),
        },
        fallbacks=[
            CommandHandler("cancelar", cita_cancelar),
            CommandHandler("start", cita_reiniciar_inicio),
            CommandHandler("cita", cita_inicio),
            MessageHandler(filters.Regex(f"^{re.escape(BTN_CITA)}$"), cita_inicio),
        ],
    )


def construir_app(token):
    request = HTTPXRequest(
        connect_timeout=20.0,
        read_timeout=30.0,
        write_timeout=20.0,
        pool_timeout=20.0,
    )
    app = Application.builder().token(token).request(request).build()
    app.add_handler(conversacion_cita())  # antes del manejador general
    app.add_handler(CommandHandler("start", inicio))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensaje))
    return app


def main():
    if not TELEGRAM_TOKEN:
        raise SystemExit("Falta TELEGRAM_TOKEN en el archivo .env (ver README).")
    probar_conexion()
    print("El asistente de la IPS está en línea. Ctrl+C para detenerlo.")
    construir_app(TELEGRAM_TOKEN).run_polling()


if __name__ == "__main__":
    main()