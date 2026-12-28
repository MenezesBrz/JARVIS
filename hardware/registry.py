"""Interfaces abstratas de dispositivos/periféricos e estados unificados.

Mantém o JARVIS Core independente do modelo físico exato de cada sensor
enquanto os componentes aguardam entrega e validação em bancada.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import threading


class DeviceState(str, Enum):
    """Estados canônicos de um controlador, sensor ou atuador."""

    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    UNAVAILABLE = "unavailable"
    ERROR = "error"
    SIMULATED = "simulated"


@dataclass(frozen=True)
class DeviceDescriptor:
    """Metadados e estado atual expostos pelo HardwareRegistry."""

    name: str
    device_type: str  # controller | sensor | actuator | bus | audio | display
    state: DeviceState
    simulated: bool = False
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    operations: tuple[str, ...] = field(default_factory=tuple)
    last_reading: dict | None = None
    last_update: str | None = None
    error: str = ""
    notes: str = ""


class SensorInterface(ABC):
    """Contrato base para sensores (temperatura, presença, IMU, etc.)."""

    name: str
    device_type: str = "sensor"

    @abstractmethod
    def read_dict(self) -> dict:
        """Retorna leitura normalizada em dicionário."""


class DisplayInterface(ABC):
    """Contrato base para displays de texto/status (ex.: OLED SSD1306)."""

    name: str = "display"

    @abstractmethod
    def show(self, text: str) -> None:
        """Exibe texto curto validado."""

    @abstractmethod
    def clear(self) -> None:
        """Limpa o display."""


class AudioOutputInterface(ABC):
    """Contrato base para módulos de áudio (ex.: DFPlayer Mini)."""

    name: str = "audio_output"

    @abstractmethod
    def play_track(self, track_id: int) -> None:
        """Reproduz faixa numerada."""

    @abstractmethod
    def stop(self) -> None:
        """Interrompe reprodução."""


class I2CMultiplexerInterface(ABC):
    """Contrato base para multiplexador I2C (ex.: TCA9548A)."""

    name: str = "i2c_mux"

    @abstractmethod
    def select_channel(self, channel: int) -> None:
        """Seleciona canal lógico 0..7."""


class NotificationBuzzerInterface(ABC):
    """Contrato base para buzzer ativo de notificação."""

    name: str = "buzzer"

    @abstractmethod
    def beep(self, duration_ms: int = 200) -> None:
        """Emite pulso sonoro curto (validado)."""


class HardwareRegistry:
    """Registro central thread-safe de dispositivos, estados e últimas leituras."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._devices: dict[str, DeviceDescriptor] = {}

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def register(self, descriptor: DeviceDescriptor) -> None:
        with self._lock:
            self._devices[descriptor.name] = descriptor

    def update_state(
        self,
        name: str,
        state: DeviceState,
        *,
        error: str = "",
        simulated: bool | None = None,
    ) -> None:
        with self._lock:
            current = self._devices.get(name)
            if current is None:
                return
            self._devices[name] = DeviceDescriptor(
                name=current.name,
                device_type=current.device_type,
                state=state,
                simulated=current.simulated if simulated is None else simulated,
                capabilities=current.capabilities,
                operations=current.operations,
                last_reading=current.last_reading,
                last_update=self._now_iso(),
                error=error,
                notes=current.notes,
            )

    def record_reading(self, name: str, reading: dict) -> None:
        with self._lock:
            current = self._devices.get(name)
            if current is None:
                return
            self._devices[name] = DeviceDescriptor(
                name=current.name,
                device_type=current.device_type,
                state=current.state,
                simulated=current.simulated,
                capabilities=current.capabilities,
                operations=current.operations,
                last_reading=dict(reading),
                last_update=self._now_iso(),
                error="",
                notes=current.notes,
            )

    def get(self, name: str) -> DeviceDescriptor | None:
        with self._lock:
            return self._devices.get(name)

    def list_devices(self) -> list[DeviceDescriptor]:
        with self._lock:
            return list(self._devices.values())

    def to_dicts(self) -> list[dict]:
        """Serialização simples para CLI, API local e Desktop Command Center."""
        items: list[dict] = []
        for dev in self.list_devices():
            items.append({
                "name": dev.name,
                "device_type": dev.device_type,
                "state": dev.state.value,
                "simulated": dev.simulated,
                "capabilities": list(dev.capabilities),
                "operations": list(dev.operations),
                "last_reading": dev.last_reading,
                "last_update": dev.last_update,
                "error": dev.error,
                "notes": dev.notes,
            })
        return items
