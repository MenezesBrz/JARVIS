import json

import pytest

from hardware.communication.message import (
    MAX_MESSAGE_BYTES, Message, ProtocolError, decode, encode,
)
from hardware.communication.protocol import DuplicateFilter, LineBuffer

COMMAND = Message("command", "jarvis", "esp32", "buzzer", "beep", {"duration_ms": 50})


def altered(**changes) -> bytes:
    body = json.loads(encode(COMMAND))
    body.update(changes)
    return json.dumps(body).encode()


def test_ida_e_volta():
    assert decode(encode(COMMAND)) == COMMAND


@pytest.mark.parametrize("line", [
    b"", b"lixo", b"[1]", b'{"protocol_version":1', b"\xff\xfe", b"[" * 1000,
    altered(protocol_version=2), altered(protocol_version=True), altered(type="x"),
    altered(type=[]), altered(source="intruso"), altered(source={}),
    altered(message_id=""), altered(message_id=5), altered(device="../x"),
    altered(action=None), altered(data=[]), altered(extra=1),
    altered(type="ack"), altered(timestamp="agora"),
    altered(data={"v": float("nan")}),
])
def test_mensagens_invalidas(line):
    with pytest.raises(ProtocolError):
        decode(line)


def test_limite_de_tamanho():
    with pytest.raises(ProtocolError):
        encode(Message("command", "jarvis", "esp32", "display", "show",
                       {"text": "a" * MAX_MESSAGE_BYTES}))


def test_fragmentos_incompletos_e_juntos():
    buffer = LineBuffer()
    assert buffer.feed(b'{"a"') == []
    assert buffer.feed(b':1}') == []
    assert buffer.feed(b'\n{"b":2}\n{"c"') == [b'{"a":1}', b'{"b":2}']
    assert buffer.feed(b":3}\n") == [b'{"c":3}']


def test_linha_gigante_e_descartada_por_inteiro():
    buffer = LineBuffer(limit=10)
    assert buffer.feed(b"x" * 8) == []
    assert buffer.feed(b"x" * 8) == []
    assert buffer.feed(b"cauda\nok\n") == [b"ok"]
    assert buffer.discarded == 1


def test_duplicatas_e_limite():
    seen = DuplicateFilter(size=2)
    assert not seen.seen("a") and seen.seen("a")
    seen.seen("b"), seen.seen("c")
    assert not seen.seen("a")
