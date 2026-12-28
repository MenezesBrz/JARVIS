"""Integração opcional: protocolo C++ do firmware (compilado no PC) x Python.

Roda só se houver g++ e ArduinoJson 7 (variável ARDUINOJSON_DIR ou pasta do
PlatformIO). O hardware dentro do harness é SIMULADO.
"""
import hashlib
import hmac
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from hardware.communication.message import Message, decode, encode

FIRMWARE = Path(__file__).resolve().parents[1] / "firmware" / "esp32"


def arduinojson():
    found = [os.getenv("ARDUINOJSON_DIR", "")]
    found += map(str, FIRMWARE.glob(".pio/libdeps/*/ArduinoJson/src"))
    return next((p for p in found if p and Path(p, "ArduinoJson.h").exists()), None)


@pytest.fixture(scope="module")
def harness(tmp_path_factory):
    compiler, library = shutil.which("g++"), arduinojson()
    if not compiler or not library:
        pytest.skip("g++ ou ArduinoJson indisponível")
    binary = tmp_path_factory.mktemp("fw") / ("harness.exe" if os.name == "nt" else "harness")
    subprocess.run([compiler, "-std=c++17", f"-I{FIRMWARE / 'include'}", f"-I{library}",
                    str(FIRMWARE / "test_host" / "harness.cpp"), "-o", str(binary)],
                   check=True)
    return str(binary)


def run(binary, data: bytes, *args):
    result = subprocess.run([binary, *args], input=data, capture_output=True, timeout=10, check=True)
    return [decode(line) for line in result.stdout.splitlines()], result.stderr


def command(device, action, data=None, message_id="c1"):
    return encode(Message("command", "jarvis", "esp32", device, action, data or {},
                          message_id=message_id))


def test_hello_e_leitura(harness):
    replies, _ = run(harness, command("system", "hello") + command("temperature", "read", message_id="c2"))
    assert replies[0].data["capabilities"] == ["temperature", "display", "buzzer"]
    assert (replies[1].reply_to, replies[1].data["value"]) == ("c2", 25.5)


def test_duplicado_nao_executa_duas_vezes(harness):
    line = command("buzzer", "beep", {"duration_ms": 50})
    replies, log = run(harness, line + line)
    assert len(replies) == 2 and replies[0] == replies[1]
    assert log.split() == [b"beep", b"1"]


def test_invalidas_nao_acionam_nada(harness):
    data = (b"lixo\n" + b"x" * 3000 + b"\n"
            + command("buzzer", "beep", {"duration_ms": 999999})
            + command("buzzer", "beep", {"duration_ms": "50"}, "c2")
            + command("gpio", "write", {}, "c3")
            + command("buzzer", "beep", {"duration_ms": 50}, "c4").replace(b'"jarvis"', b'"esp32"', 1))
    replies, log = run(harness, data)
    assert [r.data["code"] for r in replies] == ["invalid_params", "invalid_params", "unknown_command"]
    assert log == b""


def test_autenticacao_wifi(harness):
    mac = hmac.new(b"segredo", b"n1", hashlib.sha256).hexdigest()
    beep = command("buzzer", "beep", {"duration_ms": 50})
    replies, log = run(harness, beep + command("system", "auth", {"hmac": mac}, "a1") + beep, "n1", mac)
    assert [r.type for r in replies] == ["error", "ack", "ack"]
    assert log.split() == [b"beep", b"1"]
    replies, log = run(harness, command("system", "auth", {"hmac": "0" * 64}, "a1") + beep, "n1", mac)
    assert [r.type for r in replies] == ["error", "error"] and log == b""


def test_leitor_ld2410(harness):
    # quadro básico: estado 3, movimento 30 cm, parado 45 cm, detecção 50 cm
    frame = "F4F3F2F10D0002AA031E00642D00503200 5500F8F7F6F5".replace(" ", "")
    result = subprocess.run([harness, "--ld2410", "00F4" + frame], capture_output=True,
                            text=True, check=True)
    assert result.stdout.split() == ["3", "30", "45", "50"]
