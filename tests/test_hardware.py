"""Tudo aqui usa SIMULADORES; nenhuma ESP32 real é necessária."""
import hashlib
import hmac
import logging
import socket
import threading
import time
from types import SimpleNamespace

import pytest

from config import Settings
from core.ai_engine import SimulatedProvider
from core.assistant import Assistant
from fake_esp32 import FakeTransport, reply_to
from hardware.communication.connection_manager import ConnectionManager, HardwareError
from hardware.communication.message import Message, decode, encode
from hardware.communication.protocol import LineBuffer
from hardware.communication.serial_manager import SerialTransport, find_port
from hardware.communication.transport import TransportError
from hardware.communication.wifi_manager import TcpTransport, resolve_local
from hardware.service import HardwareService
from memory.database import Database
from memory.memory_manager import MemoryManager
from tools.registry import Action, ActionError, ActionRegistry

TOKEN = "token-de-teste-123456"


def until(condition, seconds=3.0):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "tempo esgotado"
        time.sleep(0.01)


@pytest.fixture
def link():
    manager = ConnectionManager(FakeTransport(), timeout=0.3, handshake_timeout=1,
                                retry_delay=0.05)
    manager.start()
    assert manager.wait_connected(3)
    yield manager
    manager.stop()


def test_sensores_e_dispositivos(link):
    hw = HardwareService(link)
    assert hw.temperature.read().celsius == 25.5
    assert hw.presence.read().distance_cm == 80
    hw.display.show("Olá")
    hw.buzzer.beep(50)
    hw.display.clear()
    assert [(m.device, m.name) for m in link.transport.sent][-3:] == [
        ("display", "show"), ("buzzer", "beep"), ("display", "clear")]


@pytest.mark.parametrize("value", [None, "25", True, 999])
def test_leitura_invalida_nao_e_aceita(link, value):
    link.transport.replies[("temperature", "read")] = {"value": value}
    with pytest.raises(HardwareError):
        HardwareService(link).temperature.read()


@pytest.mark.parametrize("call", [
    lambda h: h.buzzer.beep(999999), lambda h: h.display.show(""),
    lambda h: h.display.show("a" * 65), lambda h: h.display.show("a\nb")])
def test_parametros_invalidos_nao_sao_enviados(link, call):
    before = len(link.transport.sent)
    with pytest.raises(ValueError):
        call(HardwareService(link))
    assert len(link.transport.sent) == before


def test_timeout_nao_vira_sucesso_nem_repete(link):
    link.transport.silent.add(("buzzer", "beep"))
    with pytest.raises(HardwareError, match="não confirmou"):
        HardwareService(link).buzzer.beep()
    assert sum(m.name == "beep" for m in link.transport.sent) == 1


def test_recusa_da_placa(link):
    link.transport.write = lambda data: link.transport.incoming.put(
        reply_to(decode(data), {"code": "unavailable", "message": "x"}, "error"))
    with pytest.raises(HardwareError, match="unavailable"):
        link.request("temperature", "read")


def test_eventos_sem_duplicatas_e_lixo_ignorado(link):
    events = []
    link.on_event(events.append)
    line = encode(Message("event", "esp32", "jarvis", "presence", "changed", {"present": True}))
    for chunk in (b"ets boot lixo\n", line, line):
        link.transport.incoming.put(chunk)
    until(lambda: events)
    time.sleep(0.1)
    assert len(events) == 1 and events[0].data == {"present": True}


def test_desconexao_e_reconexao(link):
    link.transport.incoming.put(TransportError("cabo removido"))
    until(lambda: link.transport.opened >= 2 and link.connected)


def test_sem_conexao_falha_na_hora():
    with pytest.raises(HardwareError, match="não conectada"):
        ConnectionManager(FakeTransport()).request("buzzer", "beep")


def test_comandos_concorrentes(link):
    hw, results = HardwareService(link), []
    threads = [threading.Thread(target=lambda: results.append(hw.temperature.read()))
               for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(results) == 10


class FakeSerialPort:
    """SIMULADOR da porta do pyserial: responde como uma ESP32 falsa."""

    def __init__(self, *args, **kwargs):
        self.fake = FakeTransport()
        self.fake.open()
        self.data = bytearray()
        self.unplugged = False

    @property
    def in_waiting(self):
        if self.unplugged:
            raise OSError("removida")
        while not self.fake.incoming.empty():
            self.data += self.fake.incoming.get()
        return len(self.data)

    def read(self, size):
        chunk, self.data = bytes(self.data[:size]), self.data[size:]
        if not chunk:
            time.sleep(0.01)
        return chunk

    def write(self, data):
        self.fake.write(data)

    def close(self):
        pass


def test_serial_simulada():
    ports = []
    def factory(*args, **kwargs):
        ports.append(FakeSerialPort())
        return ports[-1]
    link = ConnectionManager(SerialTransport("COM_TESTE", factory=factory),
                             timeout=1, retry_delay=0.05)
    link.start()
    try:
        assert link.wait_connected(3)
        assert HardwareService(link).temperature.read().celsius == 25.5
        ports[0].unplugged = True
        until(lambda: len(ports) >= 2 and link.connected)
    finally:
        link.stop()


def test_identificacao_de_porta():
    esp = SimpleNamespace(device="COM7", vid=0x10C4)
    other = SimpleNamespace(device="COM1", vid=None)
    assert find_port([other, esp]) == "COM7"
    for ports in ([], [other], [esp, esp]):
        with pytest.raises(TransportError):
            find_port(ports)


def fake_tcp_server(accepted_token):
    """SIMULADOR da ESP32 no Wi-Fi, com o desafio de autenticação."""
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        try:
            client, _ = server.accept()
            with client:
                send = client.sendall
                send(encode(Message("event", "esp32", "jarvis", "system", "challenge",
                                    {"nonce": "abc123"})))
                fake, buffer = FakeTransport(), LineBuffer()
                while chunk := client.recv(512):
                    for line in buffer.feed(chunk):
                        command = decode(line)
                        if command.name == "auth":
                            good = hmac.new(accepted_token.encode(), b"abc123",
                                            hashlib.sha256).hexdigest()
                            ok = command.data["hmac"] == good
                            send(reply_to(command, {}, "ack" if ok else "error"))
                        else:
                            key = (command.device, command.name)
                            send(reply_to(command, fake.replies.get(key, {})))
        except OSError:
            pass

    threading.Thread(target=serve, daemon=True).start()
    return server


@pytest.mark.parametrize("token,ok", [(TOKEN, True), ("token-errado-000000", False)])
def test_wifi_simulado(token, ok):
    with fake_tcp_server(TOKEN) as server:
        link = ConnectionManager(TcpTransport("127.0.0.1", server.getsockname()[1]),
                                 token, handshake_timeout=1, retry_delay=5)
        link.start()
        try:
            assert link.wait_connected(2) is ok
            if ok:
                assert link.request("temperature", "read")["value"] == 25.5
            else:
                assert "token" in link.last_error
        finally:
            link.stop()


def test_wifi_recusa_internet():
    with pytest.raises(TransportError, match="rede local"):
        resolve_local("8.8.8.8", 8765)


def test_camada_de_acoes():
    done = []
    registry = ActionRegistry()
    registry.register(Action("x", lambda n: done.append(n) or "ok", {"n": int}))
    for kwargs in ({"name": "os.system", "params": {}},
                   {"name": "x", "params": {"n": "1"}},
                   {"name": "x", "params": {"n": 1, "extra": 2}},
                   {"name": "x", "params": {"n": 1}, "origin": "ai"},
                   {"name": "x", "params": {"n": 1}, "origin": "web"}):
        with pytest.raises(ActionError):
            registry.execute(**kwargs)
    assert done == []
    assert registry.execute("x", {"n": 1}, origin="ai", confirmed=True) == "ok"


def test_assistente_com_e_sem_hardware(link):
    seen = []
    provider = SimulatedProvider()
    provider.generate = lambda system, messages: seen.append(system) or "/buzzer 100"

    def make(hardware):
        return Assistant(Settings(), provider, MemoryManager(Database(":memory:")),
                         logging.getLogger("teste"), hardware)

    without = make(None)
    assert "desativado" in without.run_command("/temperatura")
    without.ask("oi")
    assert "Não há sensores" in seen[-1]

    jarvis = make(HardwareService(link))
    before = len(link.transport.sent)
    jarvis.ask("toque o buzzer")
    assert "Há uma ESP32 conectada" in seen[-1]
    assert len(link.transport.sent) == before  # resposta da IA não executa nada
    assert "25.5" in jarvis.run_command("/temperatura")
    assert "80 cm" in jarvis.run_command("/presença")
    assert "confirmou" in jarvis.run_command("/buzzer 100")
    assert "Uso" in jarvis.run_command("/buzzer abc")
    assert "1 a 64" in jarvis.run_command("/display")
