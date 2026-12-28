
"""Testes do provedor Ollama, sem depender de um servidor real."""

import json
from io import BytesIO
from urllib.error import HTTPError

import pytest

from config import Settings
from core.ai_engine import AIError, OllamaProvider


class FakeResponse:
    """Simula uma resposta HTTP do Ollama."""

    def __init__(self, payload):
        self.data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class FakeOpener:
    """Registra a requisição e devolve uma resposta simulada."""

    def __init__(self, payload):
        self.payload = payload
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        return FakeResponse(self.payload)


def make_provider(payload=None):
    provider = OllamaProvider(Settings())
    opener = FakeOpener(
        payload or {
            "message": {"content": "Olá!"},
            "done_reason": "stop",
        }
    )
    provider._opener = opener
    return provider, opener


MSG = [{"role": "user", "content": "oi"}]


def test_modelo_e_opcoes_enviados_corretamente():
    provider, opener = make_provider()

    result = provider.generate("sistema", MSG)

    payload = json.loads(opener.request.data.decode("utf-8"))

    assert result == "Olá!"
    assert payload["model"] == "qwen2.5:3b"
    assert payload["options"]["num_ctx"] == 4096
    assert payload["options"]["num_predict"] == 1024
    assert payload["stream"] is False


def test_contexto_do_sistema_e_historico_enviados():
    provider, opener = make_provider()

    provider.generate(
        "Você é JARVIS.",
        [
            {"role": "user", "content": "Meu nome é Alex."},
            {"role": "assistant", "content": "Olá, Alex!"},
            {"role": "user", "content": "Qual é meu nome?"},
        ],
    )

    payload = json.loads(opener.request.data.decode("utf-8"))

    assert payload["messages"] == [
        {"role": "system", "content": "Você é JARVIS."},
        {"role": "user", "content": "Meu nome é Alex."},
        {"role": "assistant", "content": "Olá, Alex!"},
        {"role": "user", "content": "Qual é meu nome?"},
    ]


def test_timeout_configurado_e_utilizado():
    settings = Settings(timeout=180)
    provider = OllamaProvider(settings)
    opener = FakeOpener({
        "message": {"content": "ok"},
        "done_reason": "stop",
    })
    provider._opener = opener

    provider.generate("sistema", MSG)

    assert opener.timeout == 180


def test_resposta_cortada_recebe_aviso():
    provider, _ = make_provider({
        "message": {"content": "Resposta incompleta"},
        "done_reason": "length",
    })

    result = provider.generate("sistema", MSG)

    assert "Resposta incompleta" in result
    assert "resposta cortada" in result


def test_resposta_vazia_gera_erro():
    provider, _ = make_provider({
        "message": {"content": ""},
        "done_reason": "stop",
    })

    with pytest.raises(AIError, match="vazia"):
        provider.generate("sistema", MSG)


def test_resposta_em_formato_invalido_gera_erro():
    provider, _ = make_provider({
        "unexpected": "formato",
    })

    with pytest.raises(AIError, match="formato inesperado"):
        provider.generate("sistema", MSG)


def test_json_invalido_gera_erro():
    provider = OllamaProvider(Settings())

    class InvalidOpener:
        def open(self, request, timeout):
            return FakeResponse.__new__(FakeResponse)

    class InvalidResponse:
        def read(self):
            return "<html>inválido</html>".encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    class InvalidJsonOpener:
        def open(self, request, timeout):
            return InvalidResponse()

    provider._opener = InvalidJsonOpener()

    with pytest.raises(AIError, match="resposta inválida"):
        provider.generate("sistema", MSG)


def test_modelo_personalizado():
    settings = Settings(ollama_model="llama3.2:1b")
    provider, opener = make_provider()

    provider = OllamaProvider(settings)
    provider._opener = opener

    provider.generate("sistema", MSG)

    payload = json.loads(opener.request.data.decode("utf-8"))

    assert payload["model"] == "llama3.2:1b"


def test_erro_http_404_identifica_modelo():
    provider = OllamaProvider(Settings())

    class ErrorOpener:
        def open(self, request, timeout):
            raise HTTPError(
                request.full_url,
                404,
                "Not Found",
                {},
                BytesIO(b""),
            )

    provider._opener = ErrorOpener()

    with pytest.raises(AIError, match="ollama pull qwen2.5:3b"):
        provider.generate("sistema", MSG)
