"""Medición de la capacidad de esta PC: hardware y rendimiento real."""

import platform
import shutil
import socket
import subprocess
import time

import numpy as np
import psutil

GB = 1024 ** 3
GB_POR_MIL_MILLONES_4BIT = 0.6  # ocupación aproximada de 1B parámetros en 4 bits
FRACCION_RAM_PARA_MODELO = 0.7  # el resto queda para el sistema y la caché KV


def nombre_cpu():
    sistema = platform.system()
    try:
        if sistema == "Linux":
            with open("/proc/cpuinfo", encoding="utf-8") as f:
                for linea in f:
                    if linea.startswith("model name"):
                        return linea.split(":", 1)[1].strip()
        elif sistema == "Darwin":
            return subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=5
            ).strip()
        elif sistema == "Windows":
            return subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                text=True, timeout=10,
            ).strip()
    except Exception:
        pass
    return platform.processor() or "desconocido"


def detectar_gpus():
    gpus = []
    if shutil.which("nvidia-smi"):
        try:
            salida = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.free",
                 "--format=csv,noheader,nounits"], text=True, timeout=10,
            )
            for linea in salida.strip().splitlines():
                nombre, total, libre = [x.strip() for x in linea.split(",")]
                gpus.append({"nombre": nombre, "vram_total_gb": round(int(total) / 1024, 1),
                             "vram_libre_gb": round(int(libre) / 1024, 1), "tipo": "nvidia"})
        except Exception:
            pass
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        gpus.append({"nombre": "Apple Silicon (memoria unificada)", "vram_total_gb": None,
                     "vram_libre_gb": None, "tipo": "apple"})
    return gpus


def medir_ancho_banda_memoria(tam_mb=256, repeticiones=5):
    """GB/s al copiar un arreglo grande. En CPU limita la velocidad de inferencia."""
    a = np.ones(tam_mb * 1024 * 1024 // 8, dtype=np.float64)
    b = np.empty_like(a)
    np.copyto(b, a)
    mejor = float("inf")
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        np.copyto(b, a)
        mejor = min(mejor, time.perf_counter() - t0)
    return round(2 * a.nbytes / mejor / GB, 1)


def medir_gflops(n=768, repeticiones=5):
    a = np.random.rand(n, n).astype(np.float32)
    b = np.random.rand(n, n).astype(np.float32)
    a @ b
    mejor = float("inf")
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        a @ b
        mejor = min(mejor, time.perf_counter() - t0)
    return round(2 * n ** 3 / mejor / 1e9, 1)


def medir_capacidad(ram_limite_gb=None):
    """Devuelve un diccionario con el hardware, el rendimiento y lo que puede aportar.

    ram_limite_gb permite simular una PC con menos RAM (útil al probar varios nodos en una máquina).
    """
    mem = psutil.virtual_memory()
    ram_libre = mem.available / GB
    if ram_limite_gb is not None:
        ram_libre = min(ram_libre, ram_limite_gb)
    gpus = detectar_gpus()
    ancho_banda = medir_ancho_banda_memoria()
    gflops = medir_gflops()

    vram = sum(g["vram_libre_gb"] or 0 for g in gpus if g["tipo"] == "nvidia")
    memoria_modelo = max(ram_libre * FRACCION_RAM_PARA_MODELO, vram * 0.9)

    return {
        "equipo": socket.gethostname(),
        "sistema": f"{platform.system()} {platform.release()}",
        "cpu": nombre_cpu(),
        "hilos": psutil.cpu_count(logical=True),
        "ram_total_gb": round(mem.total / GB, 1),
        "ram_libre_gb": round(ram_libre, 1),
        "gpus": gpus,
        "ancho_banda_gbs": ancho_banda,
        "gflops": gflops,
        "memoria_modelo_gb": round(memoria_modelo, 1),
        "parametros_max_b": round(memoria_modelo / GB_POR_MIL_MILLONES_4BIT, 1),
    }
