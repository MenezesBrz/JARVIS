"""Abstrações e adaptadores simulados para periféricos do inventário JARVIS.

Os modelos físicos ainda aguardam entrega. Nenhum driver aqui assume pinagem
definitiva nem afirma funcionamento físico sem teste em bancada.
"""
from dataclasses import dataclass

from hardware.registry import (
    AudioOutputInterface,
    DeviceDescriptor,
    DeviceState,
    HardwareRegistry,
    I2CMultiplexerInterface,
    NotificationBuzzerInterface,
    SensorInterface,
)


@dataclass(frozen=True)
class MPU6050Reading:
    """Leitura normalizada de acelerômetro (g) e giroscópio (deg/s)."""

    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float
    calibrated: bool = False


class GenericTemperatureDriver(SensorInterface):
    """Interface agnóstica ao modelo (DS18B20, DHT22, NTC ou outro a confirmar)."""

    name = "temperature"

    def __init__(self, backend=None, model: str = "unconfirmed"):
        self._backend = backend
        self.model = model

    def read_dict(self) -> dict:
        if self._backend is None:
            raise RuntimeError("Sensor de temperatura não conectado/configurado.")
        reading = self._backend.read()
        return {"celsius": reading.celsius, "unit": "C", "model": self.model}


class SimulatedMPU6050(SensorInterface):
    """Simulador de IMU GY-521 (MPU6050) para desenvolvimento sem hardware."""

    name = "mpu6050"

    def __init__(self) -> None:
        self.calibrated = False
        self._reading = MPU6050Reading(0.0, 0.0, 1.0, 0.0, 0.0, 0.0, calibrated=False)

    def read(self) -> MPU6050Reading:
        return self._reading

    def read_dict(self) -> dict:
        r = self._reading
        return {
            "accel": {"x": r.ax, "y": r.ay, "z": r.az},
            "gyro": {"x": r.gx, "y": r.gy, "z": r.gz},
            "calibrated": self.calibrated,
            "simulated": True,
        }


class SimulatedDFPlayer(AudioOutputInterface):
    """Simulador de DFPlayer Mini para validação lógica sem alto-falante."""

    def __init__(self) -> None:
        self.playing_track: int | None = None

    def play_track(self, track_id: int) -> None:
        if type(track_id) is not int or not 1 <= track_id <= 2999:
            raise ValueError("track_id deve ser inteiro entre 1 e 2999.")
        self.playing_track = track_id

    def stop(self) -> None:
        self.playing_track = None


class SimulatedTCA9548A(I2CMultiplexerInterface):
    """Simulador lógico do multiplexador I2C TCA9548A (canais 0..7)."""

    def __init__(self) -> None:
        self.active_channel: int | None = None

    def select_channel(self, channel: int) -> None:
        if type(channel) is not int or not 0 <= channel <= 7:
            raise ValueError("Canal do TCA9548A deve ser inteiro entre 0 e 7.")
        self.active_channel = channel


class BuzzerAdapter(NotificationBuzzerInterface):
    """Adaptador de notificação sonora sobre o driver de buzzer existente."""

    def __init__(self, buzzer_device) -> None:
        self._device = buzzer_device

    def beep(self, duration_ms: int = 200) -> None:
        self._device.beep(duration_ms)


def build_inventory_registry(hardware_service=None, simulated: bool = False) -> HardwareRegistry:
    """Cria um HardwareRegistry refletindo estado real/desconectado do inventário."""
    reg = HardwareRegistry()
    base_state = DeviceState.SIMULATED if simulated else DeviceState.DISCONNECTED
    connected = bool(
        hardware_service is not None
        and getattr(getattr(hardware_service, "link", None), "connected", False)
    )
    available = set(hardware_service.available()) if connected else set()

    def _module_state(mod: str) -> DeviceState:
        if simulated:
            return DeviceState.SIMULATED
        if connected:
            return DeviceState.CONNECTED if mod in available else DeviceState.UNAVAILABLE
        return DeviceState.DISCONNECTED

    reg.register(DeviceDescriptor(
        name="esp32_main",
        device_type="controller",
        state=(
            DeviceState.SIMULATED if simulated
            else (DeviceState.CONNECTED if connected else DeviceState.DISCONNECTED)
        ),
        simulated=simulated,
        capabilities=("serial", "wifi_tcp", "protocol_v1"),
        operations=("system.hello", "system.ping", "system.status"),
        notes="ESP32 DevKitC-32 (CH340C) — target esp32dev.",
    ))
    reg.register(DeviceDescriptor(
        name="temperature",
        device_type="sensor",
        state=_module_state("temperature"),
        simulated=simulated,
        capabilities=("temperature",),
        operations=("temperature.read",),
        notes="Modelo físico exato a confirmar na entrega (DS18B20/DHT22/outro).",
    ))
    reg.register(DeviceDescriptor(
        name="presence",
        device_type="sensor",
        state=_module_state("presence"),
        simulated=simulated,
        capabilities=("presence",),
        operations=("presence.read",),
        notes="Interface preparada para HLK-LD2410C (UART 3.3V).",
    ))
    reg.register(DeviceDescriptor(
        name="display",
        device_type="display",
        state=_module_state("display"),
        simulated=simulated,
        capabilities=("display",),
        operations=("display.show", "display.clear"),
        notes="OLED 0.96\" (provável SSD1306 I2C — confirmar controlador).",
    ))
    reg.register(DeviceDescriptor(
        name="buzzer",
        device_type="actuator",
        state=_module_state("buzzer"),
        simulated=simulated,
        capabilities=("buzzer",),
        operations=("buzzer.beep",),
        notes="Buzzer ativo — usar transistor se corrente exceder limite seguro do GPIO.",
    ))
    reg.register(DeviceDescriptor(
        name="mpu6050",
        device_type="sensor",
        state=DeviceState.SIMULATED if simulated else base_state,
        simulated=simulated,
        capabilities=("accelerometer", "gyroscope"),
        operations=("read",),
        notes="GY-521 MPU6050 I2C — driver de firmware ainda pendente.",
    ))
    reg.register(DeviceDescriptor(
        name="tca9548a",
        device_type="bus",
        state=DeviceState.SIMULATED if simulated else base_state,
        simulated=simulated,
        capabilities=("i2c_mux_8ch",),
        operations=("select_channel",),
        notes="Multiplexador I2C de 8 canais — aguardando hardware físico.",
    ))
    reg.register(DeviceDescriptor(
        name="dfplayer_mini",
        device_type="audio",
        state=DeviceState.SIMULATED if simulated else base_state,
        simulated=simulated,
        capabilities=("audio_playback",),
        operations=("play_track", "stop"),
        notes="DFPlayer Mini — aguardando hardware físico e fonte adequada.",
    ))
    return reg
