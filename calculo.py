"""Capacidad conjunta de la red y qué modelos puede servir.

Supuestos (aproximados, para la Fase 0):
- Un modelo en 4 bits ocupa ~0.6 GB por cada mil millones de parámetros.
- En CPU, cada token exige leer una vez todos los pesos que aloja un nodo:
  tiempo del nodo = GB que aloja / ancho de banda de memoria (GB/s).
- Repartido en pipeline, el tiempo por token es la suma de los tiempos de cada
  nodo más la latencia de red entre ellos.
"""

from capacidad import GB_POR_MIL_MILLONES_4BIT

MODELOS_REFERENCIA = [
    ("Diminuto", 0.8),
    ("Pequeño", 2),
    ("Ligero", 4),
    ("Mediano", 8),
    ("Grande", 14),
    ("Muy grande", 31),
]


def nodos_utiles(filas):
    """Nodos activos que ya informaron su capacidad."""
    return [f for f in filas if f["activo"] and f["capacidad"]]


def resumen_red(filas):
    nodos = nodos_utiles(filas)
    memoria = sum(n["capacidad"]["memoria_modelo_gb"] for n in nodos)
    latencias = [n["rtt_ms"] for n in nodos if not n["local"] and n["rtt_ms"] is not None]
    return {
        "nodos_activos": len(nodos),
        "memoria_total_gb": round(memoria, 1),
        "ram_total_gb": round(sum(n["capacidad"]["ram_total_gb"] for n in nodos), 1),
        "parametros_max_b": round(memoria / GB_POR_MIL_MILLONES_4BIT, 1),
        "latencia_media_ms": round(sum(latencias) / len(latencias), 1) if latencias else None,
    }


def plan_modelo(parametros_b, filas):
    """Decide qué nodos alojarían el modelo y estima tokens por segundo.

    Usa la menor cantidad de nodos posible (los de más memoria primero),
    porque cada salto de red añade latencia a cada token.
    """
    tam_gb = parametros_b * GB_POR_MIL_MILLONES_4BIT
    nodos = sorted(nodos_utiles(filas), key=lambda n: n["capacidad"]["memoria_modelo_gb"],
                   reverse=True)
    usados, acumulado = [], 0.0
    for n in nodos:
        usados.append(n)
        acumulado += n["capacidad"]["memoria_modelo_gb"]
        if acumulado >= tam_gb:
            break
    if acumulado < tam_gb:
        return {"tam_gb": round(tam_gb, 1), "cabe": False, "nodos": [], "tokens_s": None}

    resto, tiempo = tam_gb, 0.0
    reparto = []
    for n in usados:
        porcion = min(n["capacidad"]["memoria_modelo_gb"], resto)
        tiempo += porcion / max(n["capacidad"]["ancho_banda_gbs"], 0.1)
        reparto.append((n["nombre"], round(porcion / tam_gb * 100)))
        resto -= porcion
        if not n["local"]:
            tiempo += (n["rtt_ms"] or 50) / 1000  # sin medición aún, se asumen 50 ms
    return {
        "tam_gb": round(tam_gb, 1),
        "cabe": True,
        "nodos": reparto,
        "tokens_s": round(1 / tiempo, 2) if tiempo > 0 else None,
    }
