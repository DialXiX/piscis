"""Interfaz gráfica del nodo de Piscis (Tkinter)."""

import threading
import tkinter as tk
from tkinter import ttk

from calculo import MODELOS_REFERENCIA, plan_modelo, resumen_red
from capacidad import medir_capacidad


def texto_gpu(cap):
    return ", ".join(g["nombre"] for g in cap["gpus"]) if cap["gpus"] else "ninguna"


class App:
    def __init__(self, raiz, nodo, ram_limite):
        self.raiz = raiz
        self.nodo = nodo
        self.ram_limite = ram_limite
        raiz.title(f"Piscis · {nodo.nombre}")
        raiz.geometry("860x700")
        raiz.minsize(760, 600)

        estilo = ttk.Style()
        estilo.configure("Titulo.TLabel", font=("TkDefaultFont", 15, "bold"))
        estilo.configure("Dato.TLabel", font=("TkDefaultFont", 11))
        estilo.configure("Grande.TLabel", font=("TkDefaultFont", 13, "bold"))

        marco = ttk.Frame(raiz, padding=12)
        marco.pack(fill="both", expand=True)

        cabecera = ttk.Frame(marco)
        cabecera.pack(fill="x")
        ttk.Label(cabecera, text="Piscis", style="Titulo.TLabel").pack(side="left")
        self.lbl_nodo = ttk.Label(cabecera, text=f"   nodo {nodo.nombre} · id {nodo.id} · "
                                                f"puerto {nodo.puerto}", foreground="#666")
        self.lbl_nodo.pack(side="left")

        # --- Esta PC ---
        pc = ttk.LabelFrame(marco, text="Esta PC", padding=10)
        pc.pack(fill="x", pady=(10, 6))
        self.lbl_pc = ttk.Label(pc, text="Midiendo la capacidad de esta PC...", style="Dato.TLabel",
                                justify="left")
        self.lbl_pc.pack(side="left", fill="x", expand=True)
        self.btn_medir = ttk.Button(pc, text="Medir de nuevo", command=self.medir)
        self.btn_medir.pack(side="right")

        # --- Conectar ---
        con = ttk.LabelFrame(marco, text="Conectar a la red", padding=10)
        con.pack(fill="x", pady=6)
        ttk.Label(con, text="Dirección de otro nodo (IP:puerto):").pack(side="left")
        self.ent_dir = ttk.Entry(con, width=28)
        self.ent_dir.pack(side="left", padx=8)
        self.ent_dir.insert(0, "100.64.0.2:7447")
        self.ent_dir.bind("<Return>", lambda e: self.conectar())
        ttk.Button(con, text="Conectar", command=self.conectar).pack(side="left")
        self.lbl_con = ttk.Label(con, text="", foreground="#666")
        self.lbl_con.pack(side="left", padx=8)

        # --- Red ---
        red = ttk.LabelFrame(marco, text="Nodos en la red", padding=10)
        red.pack(fill="both", expand=True, pady=6)
        cols = ("nombre", "estado", "ram", "modelo", "banda", "latencia", "direccion")
        self.tabla_red = ttk.Treeview(red, columns=cols, show="headings", height=5)
        for col, titulo, ancho in [
            ("nombre", "Nodo", 140), ("estado", "Estado", 80), ("ram", "RAM (GB)", 80),
            ("modelo", "Aporta (GB)", 90), ("banda", "Memoria GB/s", 100),
            ("latencia", "Latencia ms", 90), ("direccion", "Dirección", 160),
        ]:
            self.tabla_red.heading(col, text=titulo)
            self.tabla_red.column(col, width=ancho, anchor="w" if col in ("nombre", "direccion") else "center")
        self.tabla_red.pack(fill="both", expand=True)

        # --- Capacidad conjunta ---
        conj = ttk.LabelFrame(marco, text="Capacidad conjunta de la red", padding=10)
        conj.pack(fill="both", expand=True, pady=6)
        self.lbl_conj = ttk.Label(conj, text="", style="Grande.TLabel")
        self.lbl_conj.pack(anchor="w", pady=(0, 6))
        cols = ("modelo", "tam", "cabe", "reparto", "tokens")
        self.tabla_mod = ttk.Treeview(conj, columns=cols, show="headings", height=6)
        for col, titulo, ancho in [
            ("modelo", "Modelo (4 bits)", 150), ("tam", "Tamaño (GB)", 90), ("cabe", "¿Cabe?", 70),
            ("reparto", "Reparto entre nodos", 290), ("tokens", "Tokens/s (est.)", 110),
        ]:
            self.tabla_mod.heading(col, text=titulo)
            self.tabla_mod.column(col, width=ancho, anchor="w" if col in ("modelo", "reparto") else "center")
        self.tabla_mod.tag_configure("no", foreground="#999")
        self.tabla_mod.pack(fill="both", expand=True)

        # --- Registro ---
        self.lbl_evento = ttk.Label(marco, text="", foreground="#666")
        self.lbl_evento.pack(anchor="w", pady=(4, 0))

        self.medir()
        self.refrescar()

    def medir(self):
        self.btn_medir.state(["disabled"])
        self.lbl_pc.config(text="Midiendo la capacidad de esta PC...")

        def tarea():
            cap = medir_capacidad(self.ram_limite)
            self.nodo.actualizar_capacidad(cap)
            self.raiz.after(0, lambda: self.mostrar_pc(cap))

        threading.Thread(target=tarea, daemon=True).start()

    def mostrar_pc(self, cap):
        self.lbl_pc.config(text=(
            f"CPU: {cap['cpu']} ({cap['hilos']} hilos)\n"
            f"RAM: {cap['ram_total_gb']} GB total, {cap['ram_libre_gb']} GB libre  ·  "
            f"GPU: {texto_gpu(cap)}\n"
            f"Memoria: {cap['ancho_banda_gbs']} GB/s  ·  CPU: {cap['gflops']} GFLOPS\n"
            f"Puede aportar {cap['memoria_modelo_gb']} GB para modelos "
            f"(~{cap['parametros_max_b']}B parámetros en 4 bits)"))
        self.btn_medir.state(["!disabled"])

    def conectar(self):
        texto = self.ent_dir.get().strip()
        try:
            host, puerto = texto.rsplit(":", 1)
            self.nodo.conectar(host, int(puerto))
            self.lbl_con.config(text=f"Conectando a {texto}...", foreground="#666")
        except ValueError:
            self.lbl_con.config(text="Escribe la dirección como IP:puerto", foreground="#b00020")

    def refrescar(self):
        filas = self.nodo.estado()

        self.tabla_red.delete(*self.tabla_red.get_children())
        for f in filas:
            cap = f["capacidad"]
            nombre = f["nombre"] + (" (esta PC)" if f["local"] else "")
            estado = "activo" if f["activo"] else "caído"
            self.tabla_red.insert("", "end", values=(
                nombre, estado,
                cap["ram_total_gb"] if cap else "…",
                cap["memoria_modelo_gb"] if cap else "…",
                cap["ancho_banda_gbs"] if cap else "…",
                "—" if f["local"] else (f["rtt_ms"] if f["rtt_ms"] is not None else "…"),
                f["direccion"],
            ))

        r = resumen_red(filas)
        lat = f" · latencia media {r['latencia_media_ms']} ms" if r["latencia_media_ms"] else ""
        self.lbl_conj.config(text=(
            f"{r['nodos_activos']} nodos activos · {r['memoria_total_gb']} GB para modelos · "
            f"hasta ~{r['parametros_max_b']}B parámetros{lat}"))

        self.tabla_mod.delete(*self.tabla_mod.get_children())
        for nombre, params in MODELOS_REFERENCIA:
            p = plan_modelo(params, filas)
            reparto = ", ".join(f"{n} {pct}%" for n, pct in p["nodos"]) if p["cabe"] else "—"
            self.tabla_mod.insert("", "end", tags=() if p["cabe"] else ("no",), values=(
                f"{nombre} (~{params}B)", p["tam_gb"], "sí" if p["cabe"] else "no",
                reparto, p["tokens_s"] if p["tokens_s"] else "—",
            ))

        if self.nodo.eventos:
            self.lbl_evento.config(text="Último evento: " + self.nodo.eventos[-1])
            if "Nuevo nodo" in self.nodo.eventos[-1] or "volvió" in self.nodo.eventos[-1]:
                self.lbl_con.config(text="")
        self.raiz.after(1000, self.refrescar)
