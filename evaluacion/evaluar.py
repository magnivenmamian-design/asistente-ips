"""Evalúa el asistente con las preguntas de evaluacion/preguntas_prueba.csv.

Paso 1. Medir (una vez por configuración; cambie UN solo ajuste entre una y otra):
    python evaluacion/evaluar.py correr base
    python evaluacion/evaluar.py correr distancia_060 --distancia 0.60
  Otros ajustes: --fragmentos 6   --modelo llama3.2:3b
  Tamaño del fragmento: primero  TAMANO_FRAGMENTO=400 python indexar.py  y luego
    python evaluacion/evaluar.py correr fragmento_400 --tamano 400
Paso 2. Abra evaluacion/detalle_<nombre>.csv y llene la columna «valoracion» con
        correcta, parcial o incorrecta (solo en las preguntas de los documentos).
Paso 3. Arme la tabla:
    python evaluacion/evaluar.py resumir base distancia_060
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = RAIZ / "evaluacion"
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)                                   # la base vectorial y documentos/ se buscan desde la raíz

SIN_TEMA = {"", "NINGUNO", "OTRO TEMA"}
CAMPOS = ["pregunta", "tipo", "documento_esperado", "documento_encontrado", "documento_correcto",
          "respondida", "distancia", "segundos", "respuesta_esperada", "respuesta", "valoracion"]


def leer_preguntas():
    texto = (CARPETA / "preguntas_prueba.csv").read_text(encoding="utf-8-sig")
    delimitador = ";" if texto.splitlines()[0].count(";") > texto.splitlines()[0].count(",") else ","
    filas = list(csv.DictReader(texto.splitlines(), delimiter=delimitador))
    for fila in filas:
        if "(escriba" in fila["pregunta"].lower():
            raise SystemExit("Aún hay filas de ejemplo en preguntas_prueba.csv: reemplácelas por sus preguntas.")
    if len(filas) != 15:
        print(f"Aviso: el trabajo pide 15 preguntas y el archivo tiene {len(filas)}.")
    return filas


def nombre(documento):
    return Path(documento).stem.lower().strip()


def correr(args):
    preguntas = leer_preguntas()                 # primero se validan las preguntas
    for variable, valor in (("DISTANCIA_MAXIMA", args.distancia), ("FRAGMENTOS_A_RECUPERAR", args.fragmentos),
                            ("MODELO_LLM", args.modelo), ("TAMANO_FRAGMENTO", args.tamano)):
        if valor is not None:
            os.environ[variable] = str(valor)    # antes de importar config
    import config
    from rag.responder import responder_detallado
    ajustes = {"tamano": config.TAMANO_FRAGMENTO, "fragmentos": config.FRAGMENTOS_A_RECUPERAR,
               "distancia": config.DISTANCIA_MAXIMA, "modelo": config.MODELO_LLM}
    print(f"Configuración «{args.nombre}»: {ajustes}")
    filas = []
    for i, p in enumerate(preguntas, start=1):
        esperado = p["documento_esperado"].strip()
        en_tema = esperado.upper() not in SIN_TEMA
        t0 = time.perf_counter()
        r = responder_detallado(p["pregunta"])
        segundos = time.perf_counter() - t0
        citados = {nombre(f.split(" (")[0]) for f in r["fuentes"]}
        filas.append({"pregunta": p["pregunta"], "tipo": "documentos" if en_tema else "otro tema",
                      "documento_esperado": esperado, "documento_encontrado": r["documento"] or "",
                      "documento_correcto": ("si" if nombre(esperado) in citados else "no") if en_tema else "",
                      "respondida": "si" if r["respondida"] else "no",
                      "distancia": "" if r["distancia"] is None else f"{r['distancia']:.3f}",
                      "segundos": f"{segundos:.1f}", "respuesta_esperada": p["respuesta_esperada"],
                      "respuesta": r["respuesta"].replace("\n", " "), "valoracion": ""})
        print(f"  {i:>2}. {segundos:5.1f} s · {'respondió' if r['respondida'] else 'rechazó '} · {p['pregunta'][:60]}")
    with open(CARPETA / f"detalle_{args.nombre}.csv", "w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS, delimiter=";")
        escritor.writeheader()
        escritor.writerows(filas)
    (CARPETA / f"ajustes_{args.nombre}.json").write_text(json.dumps(ajustes), encoding="utf-8")
    print(f"\nListo. Ahora llene la columna «valoracion» en evaluacion/detalle_{args.nombre}.csv")


def porcentaje(parte, total):
    return f"{parte} de {total} ({100 * parte / total:.0f} %)" if total else "sin datos"


def resumir(args):
    columnas, tabla = [], {}
    for etiqueta in args.nombres:
        with open(CARPETA / f"detalle_{etiqueta}.csv", encoding="utf-8-sig") as f:
            filas = list(csv.DictReader(f, delimiter=";"))
        ajustes = json.loads((CARPETA / f"ajustes_{etiqueta}.json").read_text(encoding="utf-8"))
        tema = [x for x in filas if x["tipo"] == "documentos"]
        otro = [x for x in filas if x["tipo"] == "otro tema"]
        sin_valorar = [x for x in tema if x["valoracion"].strip().lower() not in ("correcta", "parcial", "incorrecta")]
        if sin_valorar:
            raise SystemExit(f"«{etiqueta}»: faltan {len(sin_valorar)} valoraciones (correcta, parcial o incorrecta).")
        cuenta = lambda v: sum(x["valoracion"].strip().lower() == v for x in tema)
        columnas.append(etiqueta)
        tabla[etiqueta] = [
            f"fragmento {ajustes['tamano']} · {ajustes['fragmentos']} fragmentos · distancia {ajustes['distancia']} · {ajustes['modelo']}",
            porcentaje(sum(x["documento_correcto"] == "si" for x in tema), len(tema)),
            porcentaje(cuenta("correcta"), len(tema)), porcentaje(cuenta("parcial"), len(tema)),
            porcentaje(cuenta("incorrecta"), len(tema)),
            porcentaje(sum(x["respondida"] == "no" for x in otro), len(otro)),
            f"{sum(float(x['segundos']) for x in filas) / len(filas):.1f} s"]
    medidas = ["Configuración", "Documento correcto encontrado", "Respuestas correctas", "Respuestas parciales",
               "Respuestas incorrectas", "Preguntas de otros temas rechazadas", "Tiempo promedio por pregunta"]
    lineas = ["# Resultados de la evaluación", "",
              "El documento correcto cuenta como encontrado si está entre las fuentes citadas. "
              "Correcta, parcial o incorrecta es la valoración manual de las preguntas de los documentos.", "",
              "| Medida | " + " | ".join(columnas) + " |", "|---|" + "---|" * len(columnas)]
    for i, medida in enumerate(medidas):
        lineas.append(f"| {medida} | " + " | ".join(tabla[c][i] for c in columnas) + " |")
    destino = CARPETA / "resultados.md"
    conclusion = "## Conclusión\n\n(Escriba aquí con cuál configuración se quedan y por qué, apoyándose en la tabla.)\n"
    if destino.exists() and "## Conclusión" in destino.read_text(encoding="utf-8"):
        conclusion = "## Conclusión" + destino.read_text(encoding="utf-8").split("## Conclusión", 1)[1]
    destino.write_text("\n".join(lineas) + "\n\n" + conclusion, encoding="utf-8")
    print("\n".join(lineas))
    print("\nGuardado en evaluacion/resultados.md. Escriba la conclusión al final del archivo.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("correr")
    c.add_argument("nombre")
    c.add_argument("--distancia", type=float)
    c.add_argument("--fragmentos", type=int)
    c.add_argument("--modelo")
    c.add_argument("--tamano", type=int)
    r = sub.add_parser("resumir")
    r.add_argument("nombres", nargs="+")
    argumentos = parser.parse_args()
    correr(argumentos) if argumentos.orden == "correr" else resumir(argumentos)
