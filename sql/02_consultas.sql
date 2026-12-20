-- Verificación: ¿se cumple el mínimo de 30 preguntas de 5 personas?
SELECT COUNT(*) AS preguntas, COUNT(DISTINCT persona) AS personas FROM conversaciones;

-- 1. ¿Qué documentos se citan más?
SELECT documento, COUNT(*) AS veces_citado
FROM conversaciones
WHERE respondida
GROUP BY documento
ORDER BY veces_citado DESC;

-- 2. ¿Qué porcentaje de preguntas quedó sin respuesta cada día?
SELECT (fecha_hora AT TIME ZONE 'America/Bogota')::date AS dia,
       COUNT(*)                                           AS preguntas,
       COUNT(*) FILTER (WHERE NOT respondida)             AS sin_respuesta,
       ROUND(100.0 * COUNT(*) FILTER (WHERE NOT respondida) / COUNT(*), 1) AS porcentaje_sin_respuesta
FROM conversaciones
GROUP BY dia
ORDER BY dia;

-- 3. ¿Cuáles preguntas quedaron sin respuesta?
SELECT fecha_hora AT TIME ZONE 'America/Bogota' AS fecha_hora, pregunta, distancia
FROM conversaciones
WHERE NOT respondida
ORDER BY fecha_hora;
