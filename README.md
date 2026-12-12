# Piscis · Prototipo de la Fase 0

Nodo de escritorio que:

1. mide la capacidad de tu PC (CPU, RAM, GPU y ancho de banda de memoria),
2. se conecta a otros nodos por una red P2P sencilla, y
3. calcula la capacidad conjunta de la red: qué tamaño de modelo puede servir, cómo se repartiría entre los nodos y cuántos tokens por segundo cabe esperar.

Todavía no ejecuta ningún modelo. Eso viene en el siguiente prototipo.

## Instalación

Requiere Python 3.9 o superior.

```
pip install psutil numpy
```

Tkinter viene con Python en Windows y Mac. En Linux: `sudo apt install python3-tk`.

## Uso

```
python app.py
```

Abre la ventana, mide tu PC y queda escuchando en el puerto 7447. Para unirte a la red, escribe la dirección de otro nodo (`IP:puerto`) y pulsa Conectar. Basta con conocer a un nodo: él te presenta al resto.

Opciones:

| Opción | Para qué sirve |
| --- | --- |
| `--nombre NOMBRE` | Nombre visible del nodo (por defecto, el nombre del equipo) |
| `--puerto N` | Puerto de escucha (por defecto 7447) |
| `--conectar IP:PUERTO` | Se conecta al arrancar; se puede repetir |
| `--ram-limite GB` | Simula una PC con menos RAM libre |
| `--sin-interfaz` | Modo consola, sin ventana |

## Simular la red en una sola PC

Abre tres terminales:

```
python app.py --nombre nodo-a --puerto 7447 --ram-limite 6
python app.py --nombre nodo-b --puerto 7448 --ram-limite 4 --conectar 127.0.0.1:7447
python app.py --nombre nodo-c --puerto 7449 --ram-limite 3 --conectar 127.0.0.1:7448
```

`nodo-c` solo conoce a `nodo-b`, pero descubre a `nodo-a` por sí solo. Cierra una ventana y, en unos 12 segundos, las demás lo marcan como caído y recalculan la capacidad. Al volver a abrirlo, se reincorpora con la misma identidad.

Para simular la latencia entre ciudades en Linux: `sudo tc qdisc add dev lo root netem delay 20ms` (y `sudo tc qdisc del dev lo root` para quitarla).

## Red real entre ciudades

1. Cada uno instala [Tailscale](https://tailscale.com) e inicia sesión en la misma red (tailnet).
2. Cada uno abre `python app.py`.
3. Uno comparte su IP de Tailscale (empieza por `100.`) y los demás se conectan a `IP:7447`.

**Importante:** este prototipo no tiene autenticación ni cifrado propio. Úsalo solo dentro de Tailscale o WireGuard, nunca con el puerto abierto a internet.

## Cómo se calcula la capacidad

- Cada nodo aporta el 70% de su RAM libre (o el 90% de su VRAM, si tiene GPU NVIDIA). El resto queda para el sistema y la caché.
- Un modelo en 4 bits ocupa unos 0.6 GB por cada mil millones de parámetros.
- En CPU, cada token obliga a leer todos los pesos alojados: tiempo = GB alojados ÷ ancho de banda de memoria.
- Al repartir, se usan los menos nodos posibles (los de más memoria primero), y a cada salto se suma la latencia medida con ping.

Son estimaciones para comparar opciones. La cifra real llegará al ejecutar el modelo con llama.cpp.

## Archivos

| Archivo | Contenido |
| --- | --- |
| `app.py` | Punto de entrada y modo consola |
| `interfaz.py` | Ventana (Tkinter) |
| `red.py` | Red P2P: presentación, descubrimiento de pares, ping y reconexión |
| `capacidad.py` | Detección de hardware y mediciones |
| `calculo.py` | Capacidad conjunta y reparto de modelos |

## Próximos pasos

- Ejecutar un modelo diminuto repartido entre los nodos con el reparto que calcula `calculo.py`.
- Identidad con claves ed25519 y mensajes firmados.
- Descubrimiento con DHT (libp2p) en lugar de conexiones manuales.

## Licencia

Apache 2.0. Ver [LICENSE](LICENSE).
