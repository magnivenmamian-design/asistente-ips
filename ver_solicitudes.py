"""Para el personal de la IPS.
  python ver_solicitudes.py              muestra las solicitudes pendientes
  python ver_solicitudes.py --csv        las exporta a solicitudes.csv (se abre en Excel)
  python ver_solicitudes.py --atender 5  marca la solicitud número 5 como atendida
"""
import argparse
import csv
import sqlite3
import sys
from contextlib import closing

import solicitudes

for flujo in (sys.stdout, sys.stderr):
    flujo.reconfigure(encoding="utf-8")

parser = argparse.ArgumentParser()
parser.add_argument("--csv", action="store_true", help="exportar todas a solicitudes.csv")
parser.add_argument("--atender", type=int, metavar="N", help="marcar la solicitud N como atendida")
args = parser.parse_args()

with closing(solicitudes._conectar()) as con, con:
    con.row_factory = sqlite3.Row
    if args.atender:
        cambiadas = con.execute("UPDATE solicitudes SET estado='atendida' WHERE id=?", (args.atender,)).rowcount
        print(f"Solicitud #{args.atender} marcada como atendida." if cambiadas else "No existe esa solicitud.")
    elif args.csv:
        filas = con.execute("SELECT * FROM solicitudes ORDER BY id").fetchall()
        with open("solicitudes.csv", "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.writer(f, delimiter=";")
            escritor.writerow(filas[0].keys() if filas else ["sin solicitudes"])
            escritor.writerows(tuple(fila) for fila in filas)
        print(f"{len(filas)} solicitudes exportadas a solicitudes.csv")
    else:
        filas = con.execute("SELECT * FROM solicitudes WHERE estado='pendiente' ORDER BY id").fetchall()
        print(f"{len(filas)} solicitudes pendientes\n")
        for f in filas:
            print(f"#{f['id']}  {f['fecha']}  {f['nombre']}  CC {f['documento']}  Tel {f['telefono']}")
            print(f"     {f['especialidad']} | {f['sede']} | Prefiere: {f['preferencia']}\n")
