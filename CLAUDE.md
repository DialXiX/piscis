# Piscis

Red P2P para compartir cómputo (CPU, RAM, GPU) y datos con el fin de afinar y servir un modelo de lenguaje abierto sin depender de centros de datos. Quien más aporta, más puede usar el modelo.

## Estado actual: Fase 0

El prototipo actual es una app de escritorio en Python que:
- mide la capacidad de la PC (`capacidad.py`),
- se une a una red P2P mínima por TCP con mensajes JSON por línea: hola, capacidad, ping/pong, descubrimiento de pares y reconexión (`red.py`),
- calcula la capacidad conjunta y cómo se repartiría un modelo entre nodos (`calculo.py`),
- lo muestra en una ventana Tkinter (`interfaz.py`) o en consola (`app.py --sin-interfaz`).

Todavía no ejecuta ningún modelo.

## Restricciones del entorno de prueba

- 3 PCs de confianza en ciudades distintas, unidas por Tailscale.
- Al menos una PC no tiene GPU: la inferencia es en CPU y RAM.
- Modelo de desarrollo: Qwen de ~1B en 4 bits (GGUF). Modelo para la demo: Gemma 4 E2B/E4B.
- La red no tiene autenticación ni cifrado propio: nunca exponer puertos a internet, solo dentro de la VPN.

## Decisiones de diseño (ver documento técnico)

- Inferencia distribuida por tramos de capas (pipeline); modelos pequeños replicados enteros.
- Créditos de uso no transferibles, emitidos por época de 6 horas: la mitad en partes iguales y la otra mitad por reputación. Margen de seguridad de la emisión: 15%.
- Verificación: recómputo del 10% de los tramos, elegidos al azar.
- Versionado: hashes de modelo base, adaptadores LoRA y datos en un log firmado, y después en blockchain. Los pesos nunca van en la cadena.
- El filtro de uso aceptable vive en el modelo (sus rechazos se conservan en cada versión); el cliente, la licencia y la reputación son capas adicionales.

## Hoja de ruta

- Fase 0: demostración de inferencia repartida entre 3 PCs. Puerta: una sesión sobrevive a la caída de un nodo.
- Fase 1: créditos por época y verificación.
- Fase 2: fine-tuning distribuido con LoRA y versiones en testnet.
- Fase 3: red abierta y gobernanza.

## Convenciones

- Código, comentarios, interfaz y mensajes en español.
- Python 3.9+, solo dependencias necesarias (en `requirements.txt`).
- Debe funcionar en Windows, Linux y Mac.
- Probar los cambios de red simulando varios nodos en una sola máquina con puertos distintos (`--puerto`, `--ram-limite`).
