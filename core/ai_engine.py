
"""Comunicação com a IA. O resto do sistema conhece apenas AIProvider."""

from abc import ABC, abstractmethod
import json
import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import ConfigError, Settings

Message = dict[str, str]  # {"role": "user" | "assistant", "content": "..."}


class AIError(Exception):
    """Falha da IA, com mensagem pronta para mostrar ao usuário."""


STATUS_MESSAGES = {
    402: "Problema de cobrança na conta da API. Verifique os créditos e o pagamento.",
    413: "A conversa ficou grande demais. Use /limpar e tente novamente.",
    504: "A API demorou demais para responder. Tente novamente.",
    529: "A API está sobrecarregada. Tente novamente em instantes.",
}


class AIProvider(ABC):
    name: str

    @abstractmethod
    def generate(self, system: str, messages: list[Message]) -> str:
        """Devolve a resposta em texto ou lança AIError."""


class SimulatedProvider(AIProvider):
    """Modo sem internet e sem chave, para testar o programa."""

    name = "simulado (sem IA real)"

    def generate(self, system: str, messages: list[Message]) -> str:
        turns = sum(1 for m in messages if m["role"] == "user")
        return f"[simulação] Mensagem {turns} recebida: {messages[-1]['content']}"


class AnthropicProvider(AIProvider):
    """Provedor de IA pela API da Anthropic."""

    def __init__(self, settings: Settings, client=None):
        import anthropic

        self._sdk = anthropic
        self._model = settings.model
        self._max_tokens = settings.max_tokens
        self.name = f"Anthropic ({settings.model})"

        if client is None:
            if not settings.api_key:
                raise ConfigError(
                    "ANTHROPIC_API_KEY não definida. Configure o arquivo .env."
                )

            client = anthropic.Anthropic(
                api_key=settings.api_key,
                timeout=settings.timeout,
                max_retries=2,
            )

        self._client = client

    def generate(self, system: str, messages: list[Message]) -> str:
        sdk = self._sdk

        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system,
                messages=messages,
            )

        except sdk.AuthenticationError as e:
            raise AIError(
                "Chave de API inválida. Verifique o arquivo .env."
            ) from e

        except sdk.PermissionDeniedError as e:
            raise AIError(
                "Sua chave não tem permissão para este modelo."
            ) from e

        except sdk.NotFoundError as e:
            raise AIError(
                f"Modelo '{self._model}' não encontrado. "
                "Verifique JARVIS_MODEL."
            ) from e

        except sdk.RateLimitError as e:
            raise AIError(
                "Limite de uso ou de gastos atingido. Aguarde um pouco; "
                "se persistir, verifique os limites da conta."
            ) from e

        except sdk.APITimeoutError as e:
            raise AIError(
                "A IA demorou demais para responder. Tente novamente."
            ) from e

        except sdk.APIConnectionError as e:
            raise AIError(
                "Sem conexão com a API. Verifique sua internet."
            ) from e

        except sdk.APIStatusError as e:
            message = STATUS_MESSAGES.get(e.status_code)

            if message is None and e.status_code >= 500:
                message = (
                    f"A API está com problemas (HTTP {e.status_code}). "
                    "Tente mais tarde."
                )

            raise AIError(
                message or f"Erro da API (HTTP {e.status_code}): {e.message[:300]}"
            ) from e

        except sdk.APIError as e:
            raise AIError("Resposta inválida da API.") from e

        return self._extract_text(response)

    def _extract_text(self, response) -> str:
        try:
            stop = response.stop_reason

            text = "".join(
                block.text
                for block in response.content
                if block.type == "text"
            ).strip()

        except (AttributeError, TypeError) as e:
            raise AIError(
                "A API devolveu uma resposta em formato inesperado."
            ) from e

        if stop == "refusal":
            raise AIError(
                "O modelo recusou esta solicitação. Tente reformular."
            )

        if not text:
            if stop == "max_tokens":
                raise AIError(
                    "O limite de tokens acabou antes do texto. "
                    "Aumente JARVIS_MAX_TOKENS."
                )

            raise AIError(
                "A IA devolveu uma resposta vazia. Tente novamente."
            )

        if stop == "max_tokens":
            text += (
                "\n\n*(resposta cortada pelo limite de tokens; "
                "peça para continuar)*"
            )

        return text


class OllamaProvider(AIProvider):
    """Provedor de IA local utilizando a API do Ollama."""

    def __init__(self, settings: Settings):
        self._model = settings.model
        self._timeout = settings.timeout
        self._url = "http://localhost:11434/api/chat"
        self.name = f"Ollama ({settings.model})"

    def generate(self, system: str, messages: list[Message]) -> str:
        # O Ollama recebe o contexto do sistema junto com o histórico.
        conversation = [
            {"role": "system", "content": system},
            *messages,
        ]

        payload = {
            "model": self._model,
            "messages": conversation,
            "stream": False,
        }

        request = Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

        except HTTPError as e:
            raise AIError(
                f"Erro do Ollama (HTTP {e.code}). "
                "Verifique se o modelo está disponível."
            ) from e

        except (URLError, socket.timeout, TimeoutError) as e:
            raise AIError(
                "Não foi possível conectar ao Ollama. "
                "Verifique se ele está instalado e em execução."
            ) from e

        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise AIError(
                "O Ollama devolveu uma resposta inválida."
            ) from e

        try:
            text = result["message"]["content"].strip()

        except (KeyError, AttributeError, TypeError) as e:
            raise AIError(
                "O Ollama devolveu uma resposta em formato inesperado."
            ) from e

        if not text:
            raise AIError(
                "O Ollama devolveu uma resposta vazia."
            )

        return text


def create_provider(settings: Settings) -> AIProvider:
    """Cria o provedor configurado no arquivo .env."""

    providers = {
        "anthropic": lambda: AnthropicProvider(settings),
        "ollama": lambda: OllamaProvider(settings),
        "simulado": SimulatedProvider,
    }

    if settings.provider not in providers:
        raise ConfigError(
            f"Provedor desconhecido: {settings.provider}"
        )

    return providers[settings.provider]()
