"""Formato das mensagens do protocolo JARVIS <-> ESP32 (ver docs/PROTOCOLO.md)."""
import json
import re
import secrets
from dataclasses import dataclass, field

PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 1024  # inclui a quebra de linha
MAX_JSON_DEPTH = 6
TYPES = {"command", "ack", "error", "event"}
PEERS = {"jarvis", "esp32"}
_ID = re.compile(r"[A-Za-z0-9_-]{1,40}")
_NAME = re.compile(r"[a-z0-9_]{1,24}")
_KEYS = {
    "protocol_version", "message_id", "type", "source", "destination",
    "device", "action", "event", "data", "reply_to", "timestamp",
}


class ProtocolError(Exception):
    """Mensagem inválida: deve ser descartada, sem executar nada."""


def new_id() -> str:
    return secrets.token_hex(8)


@dataclass(frozen=True)
class Message:
    type: str
    source: str
    destination: str
    device: str
    name: str = ""  # "action" nos comandos, "event" nos eventos
    data: dict = field(default_factory=dict)
    message_id: str = field(default_factory=new_id)
    reply_to: str | None = None
    timestamp: int | None = None


def _matches(pattern: re.Pattern, value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def encode(message: Message) -> bytes:
    """Serializa uma mensagem como uma linha JSON terminada em newline."""
    body = {
        "protocol_version": PROTOCOL_VERSION,
        "message_id": message.message_id,
        "type": message.type,
        "source": message.source,
        "destination": message.destination,
        "device": message.device,
        "data": message.data,
    }
    if message.type == "command":
        body["action"] = message.name
    elif message.type == "event":
        body["event"] = message.name
    if message.reply_to is not None:
        body["reply_to"] = message.reply_to
    if message.timestamp is not None:
        body["timestamp"] = message.timestamp

    try:
        line = json.dumps(
            body, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode("utf-8") + b"\n"
    except (TypeError, ValueError) as error:
        raise ProtocolError("Dados não podem virar JSON.") from error

    decode(line)  # o que sai passa pelas mesmas regras do que entra
    return line


def _reject_constant(_: str):
    raise ValueError("NaN e Infinity não são permitidos")


def _check_depth(value: object, depth: int = 0) -> None:
    if depth > MAX_JSON_DEPTH:
        raise ProtocolError("JSON aninhado demais.")
    if isinstance(value, dict):
        for item in value.values():
            _check_depth(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_depth(item, depth + 1)


def decode(line: bytes) -> Message:
    """Valida uma linha recebida. Lança ProtocolError se algo estiver errado."""
    if len(line.rstrip(b"\r\n")) >= MAX_MESSAGE_BYTES:
        raise ProtocolError("Mensagem grande demais.")
    try:
        body = json.loads(line.decode("utf-8"), parse_constant=_reject_constant)
    except (ValueError, RecursionError) as error:
        raise ProtocolError("JSON inválido.") from error

    _check_depth(body)
    if not isinstance(body, dict) or set(body) - _KEYS:
        raise ProtocolError("Estrutura desconhecida.")
    version = body.get("protocol_version")
    if type(version) is not int or version != PROTOCOL_VERSION:
        raise ProtocolError("Versão de protocolo não suportada.")

    kind = body.get("type")
    if not isinstance(kind, str) or kind not in TYPES:
        raise ProtocolError("Tipo inválido.")
    source, destination = body.get("source"), body.get("destination")
    if not all(isinstance(p, str) and p in PEERS for p in (source, destination)):
        raise ProtocolError("Origem ou destino inválido.")
    if not _matches(_ID, body.get("message_id")):
        raise ProtocolError("message_id inválido.")
    if not _matches(_NAME, body.get("device")):
        raise ProtocolError("device inválido.")

    name = ""
    if kind in ("command", "event"):
        name = body.get("action" if kind == "command" else "event")
        if not _matches(_NAME, name):
            raise ProtocolError("Ação ou evento inválido.")
    reply_to = body.get("reply_to")
    if kind in ("ack", "error") and not _matches(_ID, reply_to):
        raise ProtocolError("Resposta sem reply_to válido.")

    data = body.get("data", {})
    timestamp = body.get("timestamp")
    if not isinstance(data, dict):
        raise ProtocolError("data deve ser um objeto.")
    if timestamp is not None and (type(timestamp) is not int or timestamp < 0):
        raise ProtocolError("timestamp deve ser inteiro não negativo.")

    return Message(
        kind, source, destination, body["device"], name, data,
        body["message_id"], reply_to, timestamp,
    )
