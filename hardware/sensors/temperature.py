"""Sensor de temperatura (o modelo físico é definido no firmware)."""
from dataclasses import dataclass

from hardware.communication.connection_manager import HardwareError


@dataclass(frozen=True)
class TemperatureReading:
    celsius: float


class TemperatureSensor:
    def __init__(self, link):
        self._link = link

    def read(self) -> TemperatureReading:
        value = self._link.request("temperature", "read").get("value")
        if type(value) not in (int, float) or not -55 <= value <= 125:
            raise HardwareError("Leitura de temperatura inválida.")
        return TemperatureReading(float(value))
