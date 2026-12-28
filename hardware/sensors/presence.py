"""Sensor de presença humana HLK-LD2410C."""
from dataclasses import dataclass

from hardware.communication.connection_manager import HardwareError


@dataclass(frozen=True)
class PresenceReading:
    present: bool
    moving: bool
    stationary: bool
    distance_cm: int


class PresenceSensor:
    def __init__(self, link):
        self._link = link

    def read(self) -> PresenceReading:
        data = self._link.request("presence", "read")
        flags = [data.get(k) for k in ("present", "moving", "stationary")]
        distance = data.get("distance_cm")
        if not all(type(f) is bool for f in flags) or type(distance) is not int:
            raise HardwareError("Leitura de presença inválida.")
        return PresenceReading(*flags, distance)
