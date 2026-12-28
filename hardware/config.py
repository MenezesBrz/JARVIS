"""Configuração centralizada e segura da camada de hardware (Fase 9).

Todos os pinos permanecem em -1 (não configurados) por padrão até que a placa
física e os sensores sejam inspecionados em bancada.
"""
from dataclasses import dataclass

from config import ConfigError, Settings

UNCONFIGURED_PIN = -1


@dataclass(frozen=True)
class PinConfig:
    """Pinos GPIO explícitos (-1 indica módulo não ligado)."""

    buzzer_pin: int = UNCONFIGURED_PIN
    ld2410_rx_pin: int = UNCONFIGURED_PIN
    ld2410_tx_pin: int = UNCONFIGURED_PIN
    temp_pin: int = UNCONFIGURED_PIN
    i2c_sda_pin: int = UNCONFIGURED_PIN
    i2c_scl_pin: int = UNCONFIGURED_PIN

    def validate(self) -> None:
        for field_name, value in self.__dict__.items():
            if type(value) is not int or value < -1 or value > 39:
                raise ConfigError(
                    f"Pino inválido em {field_name}: {value}. Use -1 (desligado) ou 0..39."
                )
        if (self.i2c_sda_pin >= 0) != (self.i2c_scl_pin >= 0):
            raise ConfigError(
                "Configure ambos I2C_SDA_PIN e I2C_SCL_PIN, ou mantenha ambos em -1."
            )
        active_pins = [v for v in self.__dict__.values() if v >= 0]
        if len(active_pins) != len(set(active_pins)):
            raise ConfigError("Conflito de pinagem: o mesmo GPIO foi atribuído a mais de um módulo.")


@dataclass(frozen=True)
class HardwareConfig:
    """Configuração tipada de transporte, controlador e periféricos."""

    board_target: str = "esp32dev"
    mode: str = "off"
    serial_port: str = "auto"
    serial_baud: int = 115200
    wifi_host: str = ""
    wifi_port: int = 8765
    timeout_s: float = 3.0
    oled_i2c_address: int = 0x3C
    temp_sensor_model: str = "unconfirmed"
    pins: PinConfig = PinConfig()

    def validate(self) -> None:
        if self.mode not in {"off", "serial", "wifi"}:
            raise ConfigError("Modo de hardware deve ser off, serial ou wifi.")
        if not 0x03 <= self.oled_i2c_address <= 0x77:
            raise ConfigError("Endereço I2C do OLED fora da faixa válida (0x03..0x77).")
        if self.timeout_s <= 0 or self.timeout_s > 30:
            raise ConfigError("Timeout de hardware deve estar entre 0 e 30 s.")
        self.pins.validate()

    @classmethod
    def from_settings(cls, settings: Settings) -> "HardwareConfig":
        cfg = cls(
            mode=settings.hardware,
            serial_port=settings.serial_port,
            serial_baud=settings.serial_baud,
            wifi_host=settings.wifi_host,
            wifi_port=settings.wifi_port,
            timeout_s=settings.hardware_timeout,
        )
        cfg.validate()
        return cfg
