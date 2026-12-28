"""Transporte USB/Serial (requer pyserial: requirements-hardware.txt)."""
from hardware.communication.transport import Transport, TransportError

# Fabricantes comuns de conversores USB de placas ESP32 (CP210x, CH340/CH341, ESP32-S2/S3/C3, FTDI).
ESP32_USB_VENDORS = {0x10C4, 0x1A86, 0x303A, 0x0403}


def list_serial_ports() -> list[dict]:
    """Lista portas seriais disponíveis com metadados úteis para diagnóstico CH340C/ESP32."""
    try:
        _, list_ports = _pyserial()
    except TransportError:
        return []
    result: list[dict] = []
    for port in list_ports.comports():
        vid = getattr(port, "vid", None)
        pid = getattr(port, "pid", None)
        desc = str(getattr(port, "description", "") or "")
        result.append({
            "device": str(port.device),
            "description": desc,
            "vid": f"0x{vid:04X}" if isinstance(vid, int) else None,
            "pid": f"0x{pid:04X}" if isinstance(pid, int) else None,
            "esp32_likely": vid in ESP32_USB_VENDORS,
        })
    return result


def _pyserial():
    try:
        import serial
        from serial.tools import list_ports
    except ImportError as error:
        raise TransportError(
            "pyserial não instalado: pip install -r requirements-hardware.txt"
        ) from error
    return serial, list_ports


def find_port(ports) -> str:
    """Escolhe a única porta que parece uma ESP32; senão, pede a configuração."""
    matches = [p.device for p in ports if p.vid in ESP32_USB_VENDORS]
    if len(matches) == 1:
        return matches[0]
    available = ", ".join(p.device for p in ports) or "nenhuma"
    raise TransportError(
        "Não foi possível identificar a porta da ESP32 "
        f"(portas: {available}). Defina JARVIS_SERIAL_PORT."
    )


class SerialTransport(Transport):
    def __init__(self, port: str = "auto", baud: int = 115200, factory=None):
        self._port, self._baud, self._factory = port, baud, factory
        self._serial = None
        self.name = f"USB serial ({port})"

    def open(self) -> None:
        factory, port = self._factory, self._port.strip()
        if not port:
            raise TransportError("JARVIS_SERIAL_PORT está vazio.")
        if factory is None:
            serial, list_ports = _pyserial()
            factory = serial.Serial
            if port == "auto":
                port = find_port(list(list_ports.comports()))
        try:
            self._serial = factory(port, self._baud, timeout=0.1, write_timeout=2)
        except (OSError, ValueError) as error:  # SerialException herda de OSError
            raise TransportError(f"Não foi possível abrir {port}: {error}") from error
        self.name = f"USB serial ({port})"

    def read(self) -> bytes:
        port = self._serial
        if port is None:
            raise TransportError("Porta fechada.")
        try:
            return port.read(port.in_waiting or 1)
        except (OSError, TypeError, AttributeError) as error:
            # TypeError/AttributeError: pyserial quando a porta fecha no meio.
            raise TransportError("A conexão USB caiu.") from error

    def write(self, data: bytes) -> None:
        port = self._serial
        if port is None:
            raise TransportError("Porta fechada.")
        try:
            port.write(data)
        except (OSError, TypeError, AttributeError) as error:
            raise TransportError("Falha ao escrever na porta USB.") from error

    def close(self) -> None:
        port, self._serial = self._serial, None
        if port is not None:
            try:
                port.close()
            except OSError:
                pass  # a porta já sumiu; não há o que liberar
