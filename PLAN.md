# Plan del siguiente prototipo: inferencia repartida con pipeline propio

Estado: **aprobado, sin implementar** (diciembre de 2026).

Objetivo: ejecutar un modelo de lenguaje pequeño repartido entre los nodos de Piscis, en CPU, con un motor propio que envía activaciones entre tramos de capas. Es la puerta de la Fase 0: **una sesión sobrevive a la caída de un nodo**.

## Por qué un pipeline propio

Se evaluó el backend RPC de llama.cpp. Es la vía más rápida para una demo, pero su README lo describe como *proof of concept, fragile and insecure*, no tolera la caída de un worker, centraliza todo en un anfitrión y oculta los tramos (la Fase 1 necesita recomputar tramos para verificarlos). Preferimos una arquitectura propia, controlada de punta a punta, antes de depender de terceros. llama.cpp se usa solo como referencia en las pruebas.

## Modelo de desarrollo

**Qwen3-0.6B**, GGUF oficial de Qwen en **Q8_0** (639 MB, Apache 2.0).

- Transformer denso clásico: 28 capas, atención con 16 cabezas de consulta y 8 de clave/valor (GQA). El motor lee la configuración de los metadatos del GGUF.
- Q8_0 se descuantiza trivialmente (entero de 8 bits × escala por bloque). Q4_K y Q6_K vendrán después.
- Se descartó Qwen3.5-0.8B para empezar: es híbrido (capas Gated DeltaNet de atención lineal más atención completa) y es mucho más difícil de reimplementar.
- Para la demo (Gemma 4 E2B/E4B) habrá que implementar su arquitectura en un paso posterior.

## Dependencias

- `numpy` (ya está).
- `tokenizers` (nueva, solo la necesita el coordinador). Se añade a `requirements.txt` con el primer hito.
- Lector GGUF y descuantización **propios**. El paquete `gguf` y llama.cpp solo se usan en pruebas, para comparar.

## Arquitectura

```
coordinador: tokens → embedding ─▶ tramo A (capas 0-11) ─▶ tramo B (12-21) ─▶ tramo C (22-27) ─▶ coordinador: norma final + cabeza → siguiente token
```

- **Coordinador:** el nodo donde se escribe el prompt. Tiene el tokenizador, los embeddings, la cabeza y la lista de tokens de la sesión.
- **Tramos:** solo sus capas y su caché KV. Reciben una activación, la procesan y la reenvían al siguiente: el recorrido es un anillo, un salto de red por tramo.
- Cada nodo guarda el GGUF completo en `modelos/`, verificado por SHA-256, para poder cargar cualquier rango de capas si se le reasigna trabajo.
- **Canal de datos binario**, separado del canal de control JSON: cabecera JSON + bytes de la activación (~4 KB por token al decodificar).

### Mensajes nuevos en `red.py`

| Mensaje | Contenido |
| --- | --- |
| `asignar_tramo` | sesión, hash del modelo, capas `[i, j)`, dirección del siguiente nodo |
| `tramo_listo` | sesión, capas cargadas |
| `activacion` | sesión, posición, forma, tipo + bytes; la respuesta incluye el hash de la salida |
| `cerrar_sesion` | sesión |

El hash de la salida de cada tramo prepara la verificación por recómputo de la Fase 1.

### Tolerancia a caídas

1. Si una activación no vuelve en un plazo (~3 veces el tiempo normal), el coordinador da el tramo por perdido sin esperar los 12 s del ping.
2. Recalcula el reparto con los nodos vivos, reasigna capas y vuelve a pasar todos los tokens de la sesión (prefill) por el nuevo pipeline.
3. La conversación continúa. Con decodificación voraz (greedy), el texto final debe ser **idéntico** al que habría salido sin la caída.

### Cambios en `calculo.py`

- Reparto por **capas enteras** y **determinista** (memoria y luego id), igual en todos los nodos. Hoy cada nodo se pone primero a sí mismo cuando hay empate.
- Contar la memoria con el tamaño real en el motor: pesos descuantizados en fp32, ~4 GB por mil millones de parámetros (no 0.6 GB).

### Seguridad

- Nueva opción `--escuchar IP` para atar la red a la IP de Tailscale en lugar de `0.0.0.0`.
- Sigue sin haber autenticación: solo dentro de Tailscale.

## Hitos

| # | Hito | Prueba de aceptación |
| --- | --- | --- |
| 1 | Modelo entero en un proceso (`motor/gguf.py`, `motor/qwen.py`) | Logits dentro de una tolerancia frente a llama.cpp; mismos 50 tokens en greedy |
| 2 | Tramos dentro de un proceso | Salida bit a bit igual al hito 1 con las capas partidas en 3 |
| 3 | Tramos por red, 3 procesos en una PC (puertos 7447-7449) | Misma salida que el hito 1; medir tok/s |
| 4 | Caída a mitad de una respuesta | Se mata un nodo; el texto final es idéntico (**puerta de la Fase 0**) |
| 5 | Prueba real entre 3 ciudades por Tailscale | tok/s, tiempo de recuperación, RTT |
| 6 | Pestaña "Chat" en la interfaz | Uso manual |

## Rendimiento esperado

Qwen3-0.6B en fp32 son ~2.4 GB de pesos repartidos. A ~15 GB/s de ancho de banda de memoria son ~160 ms por token de cómputo, más ~90 ms de red con 3 saltos de ~30 ms: **unos 4 tokens/s**. Es más lento que llama.cpp en una sola PC. El objetivo de esta fase es el mecanismo y la tolerancia a caídas. Mejoras posteriores: pesos en fp16, multiplicación en int8 por bloques, Q4_K.

## Después (Fase 1 y siguientes)

- Recomputar el 10% de los tramos para verificarlos, usando los hashes de salida.
- Pasar a Q4_K_M y a modelos más grandes (Gemma 4 E2B/E4B), donde repartir sí compensa.
- Tokenizador BPE propio si queremos eliminar `tokenizers`.
