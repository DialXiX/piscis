# Piscis · Prototipo de la Fase 0

Nodo de escritorio que:

1. mide la capacidad de tu PC (CPU, RAM, GPU y ancho de banda de memoria),
2. se conecta a otros nodos por una red P2P sencilla, y
3. calcula la capacidad conjunta de la red: qué tamaño de modelo puede servir, cómo se repartiría entre los nodos y cuántos tokens por segundo cabe esperar.

Todavía no ejecuta ningún modelo. Eso viene en el siguiente prototipo.

## Instalación

Requiere Python 3.9 o superior.

```
python -m pip install -r requirements.txt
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

## Para colaboradores

Pasos para unir tu PC a la red de prueba. Hablamos de *anfitrión* para el nodo al que te conectas primero (el del dueño del repo); después tu nodo descubre al resto por sí solo.

### 1. Requisitos

- **Git** y **Python 3.9 o superior**.
  - Windows: `winget install Git.Git` y `winget install Python.Python.3.12`, y abre una terminal nueva (o usa los instaladores de git-scm.com y python.org; en este último marca *Add python.exe to PATH*).
  - Mac: `brew install git python python-tk`.
  - Linux (Debian/Ubuntu): `sudo apt install git python3 python3-venv python3-tk`.

### 2. Clonar el repositorio

```
git clone https://github.com/DialXiX/piscis.git
cd piscis
```

### 3. Instalar las dependencias en un entorno virtual

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell no deja activar el entorno, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Linux y Mac:

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Cada vez que abras una terminal nueva, vuelve a activar el entorno (la segunda línea) antes de usar `python app.py`.

Prueba que todo funciona en tu PC, sin red:

```
python app.py --sin-interfaz
```

Debe mostrar `Escuchando en el puerto 7447` y, a los pocos segundos, la capacidad de tu PC. Ciérralo con Ctrl+C.

### 4. Unirte a la red privada con Tailscale

1. Pídele al anfitrión una invitación. El anfitrión la crea en [login.tailscale.com/admin/users](https://login.tailscale.com/admin/users) → *Invite users* y te envía el enlace.
2. Instala Tailscale desde [tailscale.com/download](https://tailscale.com/download) (en Linux: `curl -fsSL https://tailscale.com/install.sh | sh` y luego `sudo tailscale up`).
3. Abre el enlace de invitación, acéptalo e inicia sesión en la app de Tailscale con la cuenta con la que lo aceptaste. Tu PC debe aparecer en la lista de equipos del anfitrión.
4. Pídele al anfitrión su IP de Tailscale (se obtiene con `tailscale ip -4`; empieza por `100.`). En estos pasos la llamamos `100.x.y.z`.
5. Comprueba que lo ves: `tailscale ping 100.x.y.z`. Debe responder `pong`.

### 5. Conectar tu nodo

Con el entorno virtual activado:

```
python app.py --nombre TU-NOMBRE --conectar 100.x.y.z:7447
```

O abre `python app.py`, escribe `100.x.y.z:7447` en *Conectar a la red* y pulsa *Conectar*. Añade `--sin-interfaz` si prefieres la consola.

En unos segundos deberías ver `Nuevo nodo: ...` con el anfitrión y con el resto de nodos activos. Tu identidad se guarda en `.piscis_id_7447`: si cierras y vuelves a abrir, la red te reconoce.

### 6. Permitir las conexiones entrantes

Los demás nodos también se conectan a ti, al puerto 7447.

- **Windows:** la primera vez aparece un aviso del Firewall para Python. Marca **solo** *Redes privadas* y pulsa *Permitir*. Nunca marques *Redes públicas*.
- **Mac:** acepta el aviso *¿Permitir conexiones entrantes?* para Python.
- **Linux:** si usas `ufw`, permite el puerto solo desde Tailscale: `sudo ufw allow in on tailscale0 to any port 7447 proto tcp`.

No abras ni redirijas el puerto 7447 en tu router: la red no tiene autenticación y solo debe usarse dentro de Tailscale.

### 7. Si algo falla

| Síntoma | Qué revisar |
| --- | --- |
| `No se pudo conectar a 100.x.y.z:7447 (TimeoutError)` | Que Tailscale esté conectado en ambas PCs (`tailscale status`) y que el anfitrión tenga el nodo abierto. |
| `ConnectionRefusedError` | El anfitrión no tiene el nodo abierto o usa otro puerto. |
| Ves al anfitrión pero otros nodos te marcan como caído | El firewall de tu PC bloquea conexiones entrantes (paso 6). En Windows, comprueba desde otra PC con `Test-NetConnection TU-IP-100 -Port 7447`. |
| `Falta Tkinter` | Instálalo (paso 1) o usa `--sin-interfaz`. |

### 8. Mantenerte al día

```
git pull
python -m pip install -r requirements.txt
```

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

- Ejecutar un modelo diminuto repartido entre los nodos con el reparto que calcula `calculo.py`, con un pipeline propio. Ver [PLAN.md](PLAN.md).
- Identidad con claves ed25519 y mensajes firmados.
- Descubrimiento con DHT (libp2p) en lugar de conexiones manuales.

## Licencia

Apache 2.0. Ver [LICENSE](LICENSE).
