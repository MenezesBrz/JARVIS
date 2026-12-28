"""SIMULADORES de ESP32 e de transporte. Não representam hardware real."""
from collections import OrderedDict
import hashlib
import hmac
import queue
import secrets
import socket
import threading
import time

from hardware.communication.message import Message, ProtocolError, decode, encode
from hardware.communication.protocol import LineBuffer
from hardware.communication.transport import Transport, TransportError

HELLO = {
    "device_id": "simulada",
    "firmware": "0.2.0-sim",
    "capabilities": ["temperature", "presence", "display", "buzzer"],
}
REPLIES = {
    ("system", "hello"): HELLO,
    ("system", "status"): {
        "device_id": "simulada",
        "firmware": "0.2.0-sim",
        "uptime_ms": 12345,
        "free_heap": 240000,
        "init_errors": [],
    },
    ("temperature", "read"): {"value": 25.5, "unit": "C"},
    ("presence", "read"): {"present": True, "moving": False, "stationary": True, "distance_cm": 80},
}


def reply_to(command: Message, data: dict, kind: str = "ack") -> bytes:
    return encode(Message(kind, "esp32", "jarvis", command.device, data=data,
                          reply_to=command.message_id))


class FakeTransport(Transport):
    name = "simulador"

    def __init__(self):
        self.incoming: queue.Queue = queue.Queue()
        self.sent: list[Message] = []
        self.replies = dict(REPLIES)
        self.silent: set = set()
        self.opened = 0
        self.closed = True

    def open(self):
        self.opened += 1
        self.closed = False

    def read(self):
        try:
            item = self.incoming.get(timeout=0.01)
        except queue.Empty:
            return b""
        if isinstance(item, Exception):
            raise item
        return item

    def write(self, data):
        if self.closed:
            raise TransportError("fechado")
        command = decode(data)
        self.sent.append(command)
        key = (command.device, command.name)
        if key in self.silent:
            return
        line = reply_to(command, self.replies.get(key, {}))
        # entrega em dois pedaços para exercitar a remontagem
        self.incoming.put(line[:7])
        self.incoming.put(line[7:])

    def close(self):
        self.closed = True


class SimulatedESP32:
    """Endpoint ESP32 simulado que implementa o protocolo v1 completo.

    Permite testar handshake, HMAC, cache de duplicatas, latência,
    módulos indisponíveis, eventos e desconexões sem placa física.
    """

    def __init__(
        self,
        token: str = "",
        capabilities: list[str] | None = None,
        unavailable: set[str] | None = None,
        latency_s: float = 0.0,
        device_id: str = "esp32-sim",
        firmware: str = "0.2.0-sim",
    ):
        self.token = token
        self.capabilities = (
            list(capabilities)
            if capabilities is not None
            else ["temperature", "presence", "display", "buzzer"]
        )
        self.unavailable = set(unavailable or ())
        self.latency_s = latency_s
        self.device_id = device_id
        self.firmware = firmware
        self.temperature_c = 24.5
        self.presence = {"present": True, "moving": False, "stationary": True, "distance_cm": 95}
        self.display_text = ""
        self.beeps: list[int] = []
        self.init_errors: list[str] = []
        self.started_at = time.monotonic()
        self._cache: OrderedDict[str, bytes] = OrderedDict()
        self._server: socket.socket | None = None
        self._stop = threading.Event()
        self._client: socket.socket | None = None
        self._lock = threading.Lock()
        self.port = 0

    def handle_line(
        self,
        line: bytes,
        *,
        needs_auth: bool = False,
        authed: bool = True,
        nonce: str = "",
    ) -> tuple[bytes | None, bool, str]:
        """Processa uma linha JSON segundo o protocolo v1."""
        try:
            msg = decode(line)
        except ProtocolError:
            return None, authed, nonce

        if msg.type != "command" or msg.source != "jarvis" or msg.destination != "esp32":
            return None, authed, nonce

        if self.latency_s > 0:
            time.sleep(self.latency_s)

        is_system = msg.device == "system"
        is_auth = is_system and msg.name == "auth"
        if needs_auth and not authed and not is_auth:
            return reply_to(msg, {"code": "unauthorized", "message": "autentique primeiro"}, "error"), False, nonce

        if not is_system and msg.message_id in self._cache:
            return self._cache[msg.message_id], authed, nonce

        reply, authed, nonce = self._execute(msg, authed, nonce)
        if not is_system:
            self._cache[msg.message_id] = reply
            while len(self._cache) > 16:
                self._cache.popitem(last=False)
        return reply, authed, nonce

    def _execute(self, msg: Message, authed: bool, nonce: str) -> tuple[bytes, bool, str]:
        dev, act, data = msg.device, msg.name, msg.data
        if (dev, act) == ("system", "auth"):
            if authed:
                return reply_to(msg, {"code": "already_authed", "message": "ja autenticado"}, "error"), True, nonce
            mac = data.get("hmac", "")
            expected = (
                hmac.new(self.token.encode(), nonce.encode(), hashlib.sha256).hexdigest()
                if self.token and nonce
                else ""
            )
            ok = bool(expected) and isinstance(mac, str) and hmac.compare_digest(expected, mac)
            if ok:
                return reply_to(msg, {}), True, ""
            return reply_to(msg, {"code": "unauthorized", "message": "token incorreto"}, "error"), False, ""
        if (dev, act) == ("system", "ping"):
            return reply_to(msg, {}), authed, nonce
        if (dev, act) == ("system", "hello"):
            active_caps = [c for c in self.capabilities if c not in self.unavailable]
            return reply_to(msg, {
                "device_id": self.device_id,
                "firmware": self.firmware,
                "capabilities": active_caps,
            }), authed, nonce
        if (dev, act) == ("system", "status"):
            return reply_to(msg, {
                "device_id": self.device_id,
                "firmware": self.firmware,
                "uptime_ms": int((time.monotonic() - self.started_at) * 1000),
                "free_heap": 240000,
                "init_errors": list(self.init_errors),
            }), authed, nonce
        if (dev, act) == ("temperature", "read"):
            if "temperature" in self.unavailable or "temperature" not in self.capabilities:
                return reply_to(msg, {"code": "unavailable", "message": "sensor sem leitura"}, "error"), authed, nonce
            return reply_to(msg, {"value": self.temperature_c, "unit": "C"}), authed, nonce
        if (dev, act) == ("presence", "read"):
            if "presence" in self.unavailable or "presence" not in self.capabilities:
                return reply_to(msg, {"code": "unavailable", "message": "sensor sem leitura"}, "error"), authed, nonce
            return reply_to(msg, dict(self.presence)), authed, nonce
        if (dev, act) == ("display", "show"):
            text = data.get("text")
            if not isinstance(text, str) or not 1 <= len(text) <= 64 or not text.isprintable():
                return reply_to(msg, {"code": "invalid_params", "message": "texto invalido"}, "error"), authed, nonce
            if "display" in self.unavailable or "display" not in self.capabilities:
                return reply_to(msg, {"code": "unavailable", "message": "sem display"}, "error"), authed, nonce
            self.display_text = text
            return reply_to(msg, {}), authed, nonce
        if (dev, act) == ("display", "clear"):
            if "display" in self.unavailable or "display" not in self.capabilities:
                return reply_to(msg, {"code": "unavailable", "message": "sem display"}, "error"), authed, nonce
            self.display_text = ""
            return reply_to(msg, {}), authed, nonce
        if (dev, act) == ("buzzer", "beep"):
            ms = data.get("duration_ms")
            if type(ms) is not int or not 10 <= ms <= 2000:
                return reply_to(msg, {"code": "invalid_params", "message": "duration_ms"}, "error"), authed, nonce
            if "buzzer" in self.unavailable or "buzzer" not in self.capabilities:
                return reply_to(msg, {"code": "unavailable", "message": "sem buzzer"}, "error"), authed, nonce
            self.beeps.append(ms)
            return reply_to(msg, {}), authed, nonce
        return reply_to(msg, {"code": "unknown_command", "message": "comando desconhecido"}, "error"), authed, nonce

    def start_tcp(self) -> int:
        self._stop.clear()
        self._server = socket.create_server(("127.0.0.1", 0))
        self._server.settimeout(0.2)
        self.port = self._server.getsockname()[1]
        threading.Thread(target=self._serve_loop, daemon=True).start()
        return self.port

    def emit_event(self, device: str, name: str, data: dict) -> None:
        raw = encode(Message("event", "esp32", "jarvis", device, name, data))
        with self._lock:
            if self._client is not None:
                try:
                    self._client.sendall(raw)
                except OSError:
                    pass

    def disconnect_client(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                except OSError:
                    pass
                self._client = None

    def stop_tcp(self) -> None:
        self._stop.set()
        self.disconnect_client()
        if self._server is not None:
            try:
                self._server.close()
            except OSError:
                pass
            self._server = None

    def _serve_loop(self) -> None:
        assert self._server is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with self._lock:
                self._client = conn
            self._handle_client(conn)

    def _handle_client(self, conn: socket.socket) -> None:
        conn.settimeout(0.2)
        nonce = secrets.token_hex(8)
        authed = not bool(self.token)
        buf = LineBuffer()
        try:
            if self.token:
                conn.sendall(
                    encode(Message("event", "esp32", "jarvis", "system", "challenge", {"nonce": nonce}))
                )
            while not self._stop.is_set():
                try:
                    chunk = conn.recv(1024)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                for line in buf.feed(chunk):
                    reply, authed, nonce = self.handle_line(
                        line, needs_auth=bool(self.token), authed=authed, nonce=nonce
                    )
                    if reply is not None:
                        conn.sendall(reply)
                    if self.token and not authed and not nonce:
                        return
        except OSError:
            pass
        finally:
            with self._lock:
                if self._client is conn:
                    self._client = None
            try:
                conn.close()
            except OSError:
                pass
