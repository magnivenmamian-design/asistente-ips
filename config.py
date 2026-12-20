"""Configuración del asistente de la IPS. El token se lee del archivo .env."""
import os
import sys

from dotenv import load_dotenv

# Corrige las tildes en la ventana de Git Bash
for flujo in (sys.stdin, sys.stdout, sys.stderr):
    if flujo is not None and not flujo.isatty():
        flujo.reconfigure(encoding="utf-8", line_buffering=True)

load_dotenv()

CARPETA_DOCUMENTOS = "documentos"
CARPETA_DRIVE = os.getenv("CARPETA_DRIVE", "https://drive.google.com/drive/folders/12l_t1XAOz8U8knibKN6Bj1zHXowIz9re?usp=drive_link")
PIE_DE_PAGINA = "Documento público para usuarios"
CARPETA_BASE = os.getenv("CARPETA_BASE", "base_vectorial")
COLECCION = "ips"

MODELO_EMBEDDINGS = os.getenv("MODELO_EMBEDDINGS", "embeddinggemma")
MODELO_LLM = os.getenv("MODELO_LLM", "gemma3:4b")   # con 8 GB de RAM o menos: llama3.2:3b

TAMANO_FRAGMENTO = 600
FRAGMENTOS_A_RECUPERAR = 4
DISTANCIA_MAXIMA = 0.70

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
