"""Transporte Wi-Fi: cliente TCP na rede local, com as mesmas linhas JSON."""
import ipaddress
import select
import socket

from hardware.communication.transport import Transport, TransportError


def resolve_local(host: str, port: int) -> str:
    """Resolve o host e recusa endereços fora da rede local."""
    if not host or any(c.isspace() for c in host):
        raise TransportError(f"Endereço da ESP32 inválido: {host}")
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise TransportError(f"Endereço da ESP32 não encontrado: {host}") from error
    if not infos:
        raise TransportError(f"Endereço da ESP32 não encontrado: {host}")

    addresses: list[str] = []
    for info in infos:
        address = info[4][0]
        ip = ipaddress.ip_address(address)
        if ip.is_unspecified or ip.is_multicast or ip.is_reserved:
            raise TransportError("Recusado: endereço reservado ou inválido.")
        if not (ip.is_private or ip.is_loopback or ip.is_link_local):
            raise TransportError("Recusado: o endereço não é da rede local.")
        addresses.append(address)
    return addresses[0]


class TcpTransport(Transport):
    requires_auth = True

    def __init__(self, host: str, port: int = 8765):
        self._host, self._port = host, port
        self._socket: socket.socket | None = None
        self.name = f"Wi-Fi ({host}:{port})"

    def open(self) -> None:
        address = resolve_local(self._host, self._port)
        sock = None
        try:
            sock = socket.create_connection((address, self._port), timeout=3)
            sock.settimeout(2)
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            except OSError:
                pass
            self._socket = sock
        except OSError as error:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
            raise TransportError(f"Sem conexão com {self.name}.") from error

    def read(self) -> bytes:
        sock = self._socket
        if sock is None:
            raise TransportError("Conexão fechada.")
        try:
            if not select.select([sock], [], [], 0.1)[0]:
                return b""
            data = sock.recv(4096)
        except (OSError, ValueError) as error:
            raise TransportError("A conexão Wi-Fi caiu.") from error
        if not data:
            raise TransportError("A ESP32 encerrou a conexão.")
        return data

    def write(self, data: bytes) -> None:
        sock = self._socket
        if sock is None:
            raise TransportError("Conexão fechada.")
        try:
            sock.sendall(data)
        except OSError as error:
            raise TransportError("Falha ao enviar pelo Wi-Fi.") from error

    def close(self) -> None:
        sock, self._socket = self._socket, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
