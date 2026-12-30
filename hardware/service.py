"""Reúne a conexão, os sensores, os dispositivos e o estado da ESP32."""
from dataclasses import dataclass, field
import threading
import time

from config import Settings
from hardware.communication.connection_manager import ConnectionManager, HardwareError
from hardware.communication.message import Message
from hardware.communication.serial_manager import SerialTransport
from hardware.communication.wifi_manager import TcpTransport
from hardware.devices.buzzer import Buzzer
from hardware.devices.display import Display
from hardware.sensors.presence import PresenceSensor
from hardware.sensors.temperature import TemperatureSensor

COMMANDS = {
    "temperature": "/temperatura (lê o sensor de temperatura)",
    "presence": "/presenca (lê o sensor de presença)",
    "display": "/display <texto> (mostra um texto no display)",
    "buzzer": "/buzzer [ms] (toca o buzzer)",
}


@dataclass(frozen=True)
class HardwareState:
    """Modelo unificado do estado físico conhecido pelo JARVIS."""

    connected: bool
    state: str
    transport: str
    device_id: str = ""
    firmware: str = ""
    declared_modules: tuple[str, ...] = field(default_factory=tuple)
    unavailable_modules: tuple[str, ...] = field(default_factory=tuple)
    last_error: str = ""
    reconnect_attempts: int = 0
    last_rtt_ms: float | None = None
    last_rx_age_s: float | None = None
    simulated: bool = False


class HardwareService:
    def __init__(self, link: ConnectionManager, *, simulated: bool = False):
        self.link = link
        self.simulated = simulated
        self.temperature = TemperatureSensor(link)
        self.presence = PresenceSensor(link)
        self.display = Display(link)
        self.buzzer = Buzzer(link)
        self._event_lock = threading.Lock()
        self._last_events: dict[str, tuple[float, dict]] = {}
        self.link.on_event(self._record_event)

    @classmethod
    def from_settings(cls, settings: Settings) -> "HardwareService":
        if settings.hardware == "wifi":
            transport = TcpTransport(settings.wifi_host, settings.wifi_port)
        else:
            transport = SerialTransport(settings.serial_port, settings.serial_baud)
        return cls(ConnectionManager(
            transport, settings.device_token, settings.hardware_timeout
        ))

    def _record_event(self, message: Message) -> None:
        key = f"{message.device}.{message.name}"
        with self._event_lock:
            self._last_events[key] = (time.monotonic(), dict(message.data))

    def last_event(self, device: str, name: str) -> tuple[float, dict] | None:
        """Retorna (idade_em_segundos, dados) do último evento recebido."""
        with self._event_lock:
            entry = self._last_events.get(f"{device}.{name}")
        if entry is None:
            return None
        return (round(max(time.monotonic() - entry[0], 0.0), 1), entry[1])

    def start(self) -> None:
        self.link.start()

    def stop(self) -> None:
        self.link.stop()

    def available(self) -> list[str]:
        """O que a placa conectada declarou ter (distingue de configurado)."""
        declared = self.link.device_info.get("capabilities")
        if not self.link.connected or not isinstance(declared, list):
            return []
        return [name for name in COMMANDS if name in declared]

    def capabilities(self) -> list[str]:
        return [COMMANDS[name] for name in self.available()]

    def status(self) -> HardwareState:
        """Retorna o estado unificado da ponte e da ESP32."""
        snap = self.link.status_snapshot()
        info = snap["device_info"]
        declared = tuple(self.available())
        unavailable = (
            tuple(name for name in COMMANDS if name not in declared)
            if snap["connected"]
            else tuple(COMMANDS.keys())
        )
        effective_state = snap["state"]
        if self.simulated and snap["connected"]:
            effective_state = "simulated"
        elif not snap["connected"] and snap["last_error"]:
            effective_state = "error"
        return HardwareState(
            connected=snap["connected"],
            state=effective_state,
            transport=snap["transport"],
            device_id=str(info.get("device_id", "")) if snap["connected"] else "",
            firmware=str(info.get("firmware", "")) if snap["connected"] else "",
            declared_modules=declared,
            unavailable_modules=unavailable,
            last_error=snap["last_error"],
            reconnect_attempts=snap["reconnect_attempts"],
            last_rtt_ms=snap["last_rtt_ms"],
            last_rx_age_s=snap["last_rx_age_s"],
            simulated=self.simulated,
        )

    def diagnostics(self) -> dict:
        """Consulta system.status no firmware; degrada se não suportado."""
        if not self.link.connected:
            raise HardwareError("ESP32 não conectada.")
        return self.link.request("system", "status")
