-- Una fila por cada pregunta que llega al bot. No se guardan nombres ni usuarios de Telegram.
-- Cree antes la base:  CREATE DATABASE asistente_ips;   y ejecute este archivo dentro de ella.

CREATE TABLE IF NOT EXISTS conversaciones (
    id          BIGSERIAL     PRIMARY KEY,
    fecha_hora  TIMESTAMPTZ   NOT NULL DEFAULT now(),
    persona     CHAR(12)      NOT NULL,          -- código anónimo (hash), no el id de Telegram
    pregunta    TEXT          NOT NULL,
    respuesta   TEXT          NOT NULL,
    documento   TEXT,                            -- documento citado; NULL si no hubo respuesta
    distancia   NUMERIC(5,3),                    -- distancia del fragmento más cercano
    respondida  BOOLEAN       NOT NULL,          -- FALSE si el asistente dijo que no encontró la información
    segundos    NUMERIC(6,2)  NOT NULL           -- lo que tardó en responder
);

CREATE INDEX IF NOT EXISTS idx_conversaciones_fecha ON conversaciones (fecha_hora);
