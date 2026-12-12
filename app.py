"""Piscis - nodo de la Fase 0 con interfaz gráfica.

Uso:
    python app.py                                  # nodo con interfaz, puerto 7447
    python app.py --puerto 7448 --conectar 127.0.0.1:7447
    python app.py --sin-interfaz                   # solo consola

Para simular varios nodos en una sola PC, abre varias instancias con puertos
distintos y, si quieres, --ram-limite para que cada una "tenga" menos RAM.
"""

import argparse
import os
import socket
import time
import uuid

from calculo import MODELOS_REFERENCIA, plan_modelo, resumen_red
from capacidad import medir_capacidad
from red import Nodo

PUERTO_POR_DEFECTO = 7447


def id_persistente(puerto):
    """El nodo conserva su identidad entre reinicios (un archivo por puerto)."""
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), f".piscis_id_{puerto}")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return f.read().strip()
    nuevo = uuid.uuid4().hex[:12]
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(nuevo)
    return nuevo


def modo_consola(nodo, ram_limite):
    nodo.actualizar_capacidad(medir_capacidad(ram_limite))
    visto = 0
    while True:
        time.sleep(5)
        for e in nodo.eventos[visto:]:
            print(e)
        visto = len(nodo.eventos)
        filas = nodo.estado()
        r = resumen_red(filas)
        print(f"[{nodo.nombre}] {r['nodos_activos']} nodos activos · {r['memoria_total_gb']} GB · "
              f"hasta ~{r['parametros_max_b']}B parámetros · latencia media {r['latencia_media_ms']} ms")
        for nombre, params in MODELOS_REFERENCIA:
            p = plan_modelo(params, filas)
            if p["cabe"]:
                print(f"    {nombre} ~{params}B: {p['tokens_s']} tok/s  reparto {p['nodos']}")


def main():
    parser = argparse.ArgumentParser(description="Nodo de Piscis (Fase 0)")
    parser.add_argument("--nombre", default=socket.gethostname())
    parser.add_argument("--puerto", type=int, default=PUERTO_POR_DEFECTO)
    parser.add_argument("--conectar", action="append", default=[],
                        help="IP:puerto de un nodo conocido (se puede repetir)")
    parser.add_argument("--ram-limite", type=float, default=None,
                        help="simula una PC con esta RAM libre en GB")
    parser.add_argument("--sin-interfaz", action="store_true")
    args = parser.parse_args()

    nodo = Nodo(args.nombre, args.puerto, id_nodo=id_persistente(args.puerto))
    nodo.iniciar_en_hilo()
    for direccion in args.conectar:
        host, puerto = direccion.rsplit(":", 1)
        nodo.conectar(host, int(puerto))

    if args.sin_interfaz:
        modo_consola(nodo, args.ram_limite)
    else:
        try:
            import tkinter as tk
            from interfaz import App
        except ImportError:
            raise SystemExit("Falta Tkinter. En Linux: sudo apt install python3-tk. "
                             "O usa --sin-interfaz.")
        raiz = tk.Tk()
        App(raiz, nodo, args.ram_limite)
        raiz.mainloop()


if __name__ == "__main__":
    main()
