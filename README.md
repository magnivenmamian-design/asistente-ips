# Asistente Virtual IPS MINGA (Telegram + RAG + PostgreSQL)

## 1. Tema y documentos fuentes
Asistente virtual en Telegram para la **IPS MINGA** que responde consultas sobre citas médicas, sedes, horarios, especialidades y PQRS a partir de documentos oficiales, registra solicitudes de cita, emite alertas ante urgencias (línea 123) y guarda el historial en PostgreSQL (`asistente_ips`).

| Documento | Tema / Alcance | Fuente / Origen |
| :--- | :--- | :--- |
| `Citas_Medicas.docx` | Solicitud, programación y autorización de citas médicas | [Completar fuente] |
| `Autorizaciones_y_PQRS.docx` | Autorizaciones y radicación de quejas, reclamos o sugerencias | [Completar fuente] |

## 2. Instalación y ejecución
1. Clonar el repositorio e ingresar a la carpeta:
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd asistente-ips


