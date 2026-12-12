"""Red P2P mínima de Piscis (Fase 0).

Cada nodo escucha en un puerto TCP e intercambia mensajes JSON, uno por línea.
Al conectarse, los nodos se presentan y comparten la lista de pares que conocen:
así, conectando con un solo nodo, se descubre al resto (malla completa).

Mensajes:
    hola       -> identidad, puerto de escucha, capacidad y pares conocidos
    capacidad  -> la capacidad de un nodo cambió
    ping/pong  -> mide la latencia (RTT) entre nodos

Aviso: no hay autenticación ni cifrado. Úsalo solo dentro de una VPN
(Tailscale o WireGuard) o en tu propia máquina.
"""

import asyncio
import json
import threading
import time
import uuid

INTERVALO_PING = 3.0
TIEMPO_INACTIVO = 12.0
INTERVALO_RECONEXION = 10.0


class Par:
    def __init__(self, id_nodo, nombre, host, puerto):
        self.id = id_nodo
        self.nombre = nombre
        self.host = host
        self.puerto = puerto
        self.capacidad = None
        self.rtt_ms = None
        self.visto = time.time()
        self.writer = None

    @property
    def activo(self):
        return time.time() - self.visto < TIEMPO_INACTIVO


class Nodo:
    def __init__(self, nombre, puerto, capacidad=None, id_nodo=None):
        self.id = id_nodo or uuid.uuid4().hex[:12]
        self.nombre = nombre
        self.puerto = puerto
        self.capacidad = capacidad
        self.pares = {}
        self.eventos = []
        self._conectando = set()
        self._direcciones_propias = set()
        self._loop = None
        self._hilo = None

    # ---------- arranque en un hilo aparte (para usarlo desde la interfaz) ----------

    def iniciar_en_hilo(self):
        listo = threading.Event()

        def correr():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._iniciar())
            listo.set()
            self._loop.run_forever()

        self._hilo = threading.Thread(target=correr, daemon=True)
        self._hilo.start()
        listo.wait(10)

    def conectar(self, host, puerto):
        """Seguro de llamar desde cualquier hilo."""
        asyncio.run_coroutine_threadsafe(self._conectar(host, int(puerto)), self._loop)

    def actualizar_capacidad(self, capacidad):
        """Seguro de llamar desde cualquier hilo."""
        self.capacidad = capacidad
        asyncio.run_coroutine_threadsafe(self._difundir({"tipo": "capacidad", "id": self.id,
                                                          "capacidad": capacidad}), self._loop)

    def estado(self):
        """Foto de la red para la interfaz: este nodo primero, luego los pares."""
        filas = [{"id": self.id, "nombre": self.nombre, "local": True, "activo": True,
                  "rtt_ms": 0.0, "capacidad": self.capacidad,
                  "direccion": f"puerto {self.puerto}"}]
        for par in list(self.pares.values()):
            filas.append({"id": par.id, "nombre": par.nombre, "local": False,
                          "activo": par.activo, "rtt_ms": par.rtt_ms,
                          "capacidad": par.capacidad,
                          "direccion": f"{par.host}:{par.puerto}"})
        return filas

    def _registrar(self, texto):
        self.eventos.append(f"{time.strftime('%H:%M:%S')}  {texto}")
        del self.eventos[:-200]

    # ---------- red ----------

    async def _iniciar(self):
        self._servidor = await asyncio.start_server(self._atender, "0.0.0.0", self.puerto)
        self._direcciones_propias.update({("127.0.0.1", self.puerto), ("localhost", self.puerto)})
        asyncio.create_task(self._mantenimiento())
        self._registrar(f"Escuchando en el puerto {self.puerto}")

    def _hola(self):
        pares = [[p.host, p.puerto] for p in self.pares.values() if p.activo]
        return {"tipo": "hola", "id": self.id, "nombre": self.nombre, "puerto": self.puerto,
                "capacidad": self.capacidad, "pares": pares}

    async def _enviar(self, writer, mensaje):
        try:
            writer.write((json.dumps(mensaje) + "\n").encode())
            await writer.drain()
        except Exception:
            pass

    async def _difundir(self, mensaje):
        for par in list(self.pares.values()):
            if par.writer is not None:
                await self._enviar(par.writer, mensaje)

    async def _conectar(self, host, puerto):
        clave = (host, puerto)
        if clave in self._conectando or clave in self._direcciones_propias:
            return
        if any(p.host == host and p.puerto == puerto and p.writer is not None
               for p in self.pares.values()):
            return
        self._conectando.add(clave)
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, puerto), 5)
        except Exception as e:
            self._registrar(f"No se pudo conectar a {host}:{puerto} ({type(e).__name__})")
            return
        finally:
            self._conectando.discard(clave)
        await self._enviar(writer, self._hola())
        asyncio.create_task(self._leer(reader, writer, host))

    async def _atender(self, reader, writer):
        host = writer.get_extra_info("peername")[0]
        await self._enviar(writer, self._hola())
        await self._leer(reader, writer, host)

    async def _leer(self, reader, writer, host):
        par = None
        try:
            while True:
                linea = await reader.readline()
                if not linea:
                    break
                par = await self._procesar(json.loads(linea), writer, host, par)
                if par is False:
                    break
        except Exception:
            pass
        finally:
            if par and par.writer is writer:
                par.writer = None
                self._registrar(f"Se perdió la conexión con {par.nombre}")
            writer.close()

    async def _procesar(self, msg, writer, host, par):
        tipo = msg.get("tipo")
        if tipo == "hola":
            if msg["id"] == self.id:  # me conecté a mí mismo
                self._direcciones_propias.add((host, msg["puerto"]))
                return False
            par = self.pares.get(msg["id"])
            if par is None:
                par = Par(msg["id"], msg["nombre"], host, msg["puerto"])
                self.pares[par.id] = par
                self._registrar(f"Nuevo nodo: {par.nombre} ({host}:{par.puerto})")
            elif not par.activo:
                self._registrar(f"{par.nombre} volvió a la red")
            par.host, par.puerto = host, msg["puerto"]
            par.capacidad = msg.get("capacidad")
            par.writer = writer
            par.visto = time.time()
            for h, p in msg.get("pares", []):
                if h in ("127.0.0.1", "localhost") and host not in ("127.0.0.1", "localhost"):
                    h = host  # el par se refiere a su propia máquina
                asyncio.create_task(self._conectar(h, int(p)))
            return par
        if par is None:
            return None
        par.visto = time.time()
        if tipo == "ping":
            await self._enviar(writer, {"tipo": "pong", "t": msg["t"]})
        elif tipo == "pong":
            par.rtt_ms = round((time.perf_counter() - msg["t"]) * 1000, 1)
        elif tipo == "capacidad":
            par.capacidad = msg.get("capacidad")
        return par

    async def _mantenimiento(self):
        ultimo_intento = 0.0
        while True:
            await asyncio.sleep(INTERVALO_PING)
            await self._difundir({"tipo": "ping", "t": time.perf_counter()})
            for par in list(self.pares.values()):
                if par.writer is None and par.rtt_ms is not None and not par.activo:
                    par.rtt_ms = None
            if time.time() - ultimo_intento > INTERVALO_RECONEXION:
                ultimo_intento = time.time()
                for par in list(self.pares.values()):
                    if par.writer is None:
                        asyncio.create_task(self._conectar(par.host, par.puerto))
