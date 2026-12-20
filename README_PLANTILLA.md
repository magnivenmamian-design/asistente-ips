# Asistente de consulta de la IPS (Telegram + RAG local)

> **Plantilla.** Reemplace todo lo marcado con ⚠️ y borre esta línea. Renombre el archivo a `README.md`.

Asistente de Telegram que responde preguntas de usuarios **solo con lo que dicen los documentos** de la IPS, cita el documento de donde sale la respuesta y rechaza las preguntas de otros temas. Trabajo final de Bases de Datos Estructuradas y No Estructuradas, Maestría en Ciencia de Datos y Gobernanza (Unicomfacauca).

Integrantes: ⚠️ nombre 1, nombre 2, nombre 3.

## Tema y documentos

⚠️ Una fila por documento (mínimo cinco, veinte páginas o más, al menos un Word y un PDF con texto seleccionable, sin datos personales).

| Documento | Formato | Páginas | Fuente (enlace o autorización) |
|---|---|---|---|
| ⚠️ | | | |

Carpeta de Google Drive con los documentos: ⚠️ enlace.

## Cómo funciona

```mermaid
flowchart LR
    D[Carpeta de Drive<br>Word y PDF] --> E[Extraer texto]
    E --> F[Fragmentar]
    F --> V[Vectorizar<br>embeddinggemma]
    V --> C[(ChromaDB)]
    U[Persona en Telegram] --> B[Bot]
    B --> Q[Vectorizar la pregunta]
    Q --> C
    C -->|fragmentos y distancia| L{¿Distancia menor<br>al máximo?}
    L -->|No| N[Respuesta: no encuentro<br>esa información]
    L -->|Sí| G[gemma3:4b redacta<br>solo con los fragmentos]
    G --> R[Respuesta y fuente]
    N --> P[(PostgreSQL<br>conversaciones)]
    R --> P
    N --> U
    R --> U
```

## Instalación y ejecución

Requisitos: Python 3.12 o superior, [Ollama](https://ollama.com), PostgreSQL y Git Bash. En Git Bash, dentro de la carpeta del proyecto:

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env          # complete el token del bot (@BotFather) y los datos de PostgreSQL
ollama pull embeddinggemma
ollama pull gemma3:4b
```

1. En PostgreSQL: `CREATE DATABASE asistente_ips;` y ejecute `sql/01_tabla_conversaciones.sql`.
2. Pegue el enlace de la carpeta de Drive en `CARPETA_DRIVE`, en `config.py`.
3. `python indexar.py` descarga los documentos de Drive y llena la base vectorial. Repítalo cuando cambien los documentos.
4. `python preguntar.py` para probar en consola, y `python bot_telegram.py` para encender el bot.

El token del bot y la clave de PostgreSQL van solo en `.env`, que está en `.gitignore`.

## Distancia máxima elegida

`DISTANCIA_MAXIMA = ⚠️`. Es la distancia (coseno) del fragmento más parecido a la pregunta por encima de la cual el asistente responde que no encuentra la información, sin consultar al modelo. ⚠️ Explique cómo la eligieron: qué distancias tuvieron las preguntas de los documentos y cuáles las de otros temas (se ven con `python -m rag.base_vectorial "pregunta"`).

## Evaluación de las respuestas

⚠️ Pegue aquí la tabla de `evaluacion/resultados.md` y la conclusión. Las preguntas están en `evaluacion/preguntas_prueba.csv`; el procedimiento, en `evaluacion/evaluar.py`.

## Conversaciones en PostgreSQL

La tabla `conversaciones` (`sql/01_tabla_conversaciones.sql`) guarda fecha y hora, un código anónimo de la persona (hash del id de Telegram con una frase secreta), la pregunta, la respuesta, el documento citado, la distancia, si quedó respondida y los segundos que tardó. No se guardan nombres ni usuarios de Telegram. El bot avisa en su saludo que las preguntas quedan registradas.

⚠️ Pegue aquí el resultado de cada consulta de `sql/02_consultas.sql`, con una frase que lo explique:

1. ¿Qué documentos se citan más? ⚠️
2. ¿Qué porcentaje de preguntas quedó sin respuesta cada día? ⚠️
3. ¿Cuáles preguntas quedaron sin respuesta? ⚠️

## Lo que todavía no hace bien

- Cada pregunta se responde sola: no recuerda lo que se dijo antes en la conversación.
- Responde con un modelo local pequeño en el computador: puede tardar de decenas de segundos a más de un minuto, y a veces redacta de forma imprecisa.
- No lee PDF escaneados (solo con texto seleccionable).
- La distancia máxima es un compromiso: más alta, responde más preguntas pero deja pasar más temas ajenos; más baja, rechaza preguntas válidas.
- ⚠️ Agreguen lo que encuentren en la evaluación.

## Enlaces

- Carpeta de documentos: ⚠️
- Video: ⚠️
