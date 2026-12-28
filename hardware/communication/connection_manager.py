"""Conexão com a ESP32: handshake, comandos com confirmação e reconexão."""
import hashlib
import hmac
import logging
import threading
import time
from collections.abc import Callable

from hardware.communication.message import Message, ProtocolError, decode, encode
from hardware.communication.protocol import DuplicateFilter, LineBuffer
from hardware.communication.transport import Transport, TransportError


class HardwareError(Exception):
    """Operação física não confirmada, com mensagem para o usuário."""


class ConnectionManager:
    """Uma thread lê o transporte; `request` pode ser chamado de outras threads.

    Callbacks de evento rodam na thread de leitura e não devem chamar `request`.
    """

    def __init__(
        self,
        transport: Transport,
        token: str = "",
        timeout: float = 3.0,
        handshake_timeout: float = 8.0,
        ping_interval: float = 10.0,
        retry_delay: float = 1.0,
        max_retry_delay: float = 30.0,
        logger: logging.Logger | None = None,
    ):
        self.transport = transport
        self.device_info: dict = {}
        self.last_error = ""
        self.state = "disconnected"
        self.reconnect_attempts = 0
        self.messages_rx = 0
        self.messages_tx = 0
        self.protocol_errors = 0
        self.duplicates_dropped = 0
        self.last_rtt_ms: float | None = None
        self._last_rx_at: float | None = None
        self._pending_ping_id: str | None = None
        self._pending_ping_at: float = 0.0
        self._token = token
        self._timeout = timeout
        self._handshake_timeout = handshake_timeout
        self._ping_interval = ping_interval
        self._retry_delay = retry_delay
        self._max_retry_delay = max_retry_delay
        self._log = logger or logging.getLogger("jarvis.hardware")
        self._buffer = LineBuffer()
        self._duplicates = DuplicateFilter()
        self._pending: dict[str, list] = {}  # id -> [threading.Event, resposta]
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._connected = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._listeners: list[Callable[[Message], None]] = []

    @property
    def connected(self) -> bool:
        return self._connected.is_set()

    def status_snapshot(self) -> dict:
        """Retorna métricas atuais da conexão para diagnóstico."""
        now = time.monotonic()
        last_rx_age = (
            round(max(now - self._last_rx_at, 0.0), 1)
            if self._last_rx_at is not None
            else None
        )
        return {
            "state": self.state,
            "connected": self.connected,
            "transport": self.transport.name,
            "device_info": dict(self.device_info),
            "last_error": self.last_error,
            "reconnect_attempts": self.reconnect_attempts,
            "messages_rx": self.messages_rx,
            "messages_tx": self.messages_tx,
            "protocol_errors": self.protocol_errors,
            "duplicates_dropped": self.duplicates_dropped,
            "last_rtt_ms": self.last_rtt_ms,
            "last_rx_age_s": last_rx_age,
        }

    def on_event(self, callback: Callable[[Message], None]) -> None:
        with self._lock:
            self._listeners.append(callback)

    def wait_connected(self, timeout: float) -> bool:
        return self._connected.wait(timeout)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.state = "stopping"
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=self._handshake_timeout + 5)
        self._drop()
        self.state = "disconnected"

    def request(self, device: str, action: str, data: dict | None = None) -> dict:
        """Envia um comando e espera a confirmação. Não repete sozinho."""
        message = Message("command", "jarvis", "esp32", device, action, data or {})
        slot = [threading.Event(), None]
        with self._lock:
            if not self.connected:
                raise HardwareError("ESP32 não conectada.")
            self._pending[message.message_id] = slot
        try:
            self._send(message)
            if not slot[0].wait(self._timeout):
                raise HardwareError(
                    "A ESP32 não confirmou a tempo; não se sabe se executou."
                )
        except (TransportError, ProtocolError) as error:
            raise HardwareError(f"Falha na comunicação: {error}") from error
        finally:
            with self._lock:
                self._pending.pop(message.message_id, None)
        return self._result(slot[1])

    @staticmethod
    def _result(reply: Message | None) -> dict:
        if reply is None:
            raise HardwareError("Conexão perdida antes da confirmação.")
        if reply.type == "error":
            code = str(reply.data.get("code", "erro"))[:40]
            text = str(reply.data.get("message", ""))[:120]
            raise HardwareError(f"A ESP32 recusou ({code}): {text}")
        return reply.data

    def _send(self, message: Message) -> None:
        line = encode(message)
        with self._write_lock:
            self.transport.write(line)
            self.messages_tx += 1

    def _receive(self) -> list[Message]:
        messages = []
        for line in self._buffer.feed(self.transport.read()):
            try:
                message = decode(line)
            except ProtocolError as error:
                # Inclui o lixo que a placa imprime ao ligar. Não loga o conteúdo.
                self.protocol_errors += 1
                self._log.debug("Mensagem descartada: %s", error)
                continue
            if message.source != "esp32" or message.destination != "jarvis":
                self.protocol_errors += 1
                continue
            if self._duplicates.seen(message.message_id):
                self.duplicates_dropped += 1
                continue
            self.messages_rx += 1
            messages.append(message)
        return messages

    def _wait_for(self, wanted: Callable[[Message], bool], seconds: float) -> Message | None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not self._stop.is_set():
            for message in self._receive():
                if wanted(message):
                    return message
        return None

    def _call(self, action: str, data: dict, seconds: float) -> Message | None:
        """Comando do handshake, lido na própria thread de conexão."""
        command = Message("command", "jarvis", "esp32", "system", action, data)
        self._send(command)
        return self._wait_for(lambda m: m.reply_to == command.message_id, seconds)

    def _handshake(self) -> None:
        self.state = "handshaking"
        if self.transport.requires_auth:
            challenge = self._wait_for(
                lambda m: m.type == "event" and m.name == "challenge",
                self._handshake_timeout,
            )
            nonce = challenge.data.get("nonce") if challenge else None
            if not isinstance(nonce, str):
                raise TransportError("A ESP32 não enviou o desafio de autenticação.")
            digest = hmac.new(
                self._token.encode(), nonce.encode(), hashlib.sha256
            ).hexdigest()
            reply = self._call("auth", {"hmac": digest}, self._handshake_timeout)
            if reply is None or reply.type != "ack":
                raise TransportError("Autenticação recusada. Confira o token.")

        # Abrir a serial costuma reiniciar a placa: insiste no hello.
        deadline = time.monotonic() + self._handshake_timeout
        while time.monotonic() < deadline and not self._stop.is_set():
            reply = self._call("hello", {}, min(1.0, self._handshake_timeout))
            if reply is not None and reply.type == "ack":
                self.device_info = reply.data
                return
        raise TransportError("A ESP32 não respondeu ao hello.")

    def _run(self) -> None:
        delay = self._retry_delay
        ever_connected = False
        while not self._stop.is_set():
            try:
                self.state = "connecting"
                self._buffer = LineBuffer()
                self._duplicates.clear()
                self._pending_ping_id = None
                self.transport.open()
                self._handshake()
                if ever_connected:
                    self.reconnect_attempts += 1
                ever_connected = True
                self._connected.set()
                self.state = "connected"
                self._last_rx_at = time.monotonic()
                self.last_error, delay = "", self._retry_delay
                self._log.info("ESP32 conectada por %s.", self.transport.name)
                self._pump()
            except TransportError as error:
                if not self._stop.is_set():
                    if str(error) != self.last_error:
                        self._log.warning("Hardware: %s", error)
                    self.last_error = str(error)
            except Exception:  # a thread de reconexão não pode morrer calada
                if not self._stop.is_set():
                    self._log.exception("Erro inesperado na comunicação")
                    self.last_error = "Erro interno na comunicação."
            self._drop()
            if self._stop.is_set():
                break
            self.state = "disconnected"
            self._stop.wait(delay)
            delay = min(delay * 2, self._max_retry_delay)

    def _pump(self) -> None:
        last_rx = last_ping = time.monotonic()
        while not self._stop.is_set():
            messages = self._receive()
            now = time.monotonic()
            for message in messages:
                last_rx = now
                self._last_rx_at = now
                if (
                    self._pending_ping_id is not None
                    and message.reply_to == self._pending_ping_id
                ):
                    self.last_rtt_ms = round((now - self._pending_ping_at) * 1000, 1)
                    self._pending_ping_id = None
                self._dispatch(message)
            if now - last_rx > self._ping_interval * 2.5:
                raise TransportError("A ESP32 parou de responder.")
            if now - max(last_rx, last_ping) > self._ping_interval:
                ping = Message("command", "jarvis", "esp32", "system", "ping")
                self._pending_ping_id = ping.message_id
                self._pending_ping_at = now
                self._send(ping)
                last_ping = now

    def _dispatch(self, message: Message) -> None:
        if message.type == "event":
            with self._lock:
                listeners = list(self._listeners)
            for callback in listeners:
                try:
                    callback(message)
                except Exception:  # erro de um ouvinte não derruba a conexão
                    self._log.exception("Erro ao tratar evento")
            return
        with self._lock:
            slot = self._pending.get(message.reply_to)
        if slot and message.type in ("ack", "error"):
            slot[1] = message
            slot[0].set()

    def _drop(self) -> None:
        self._connected.clear()
        self.device_info = {}
        self._pending_ping_id = None
        self.transport.close()
        with self._lock:
            for event, _ in self._pending.values():
                event.set()
