
"""Comunicação com a IA. O resto do sistema conhece apenas AIProvider."""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
import json
import socket
import threading
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from config import ConfigError, Settings

Message = dict[str, str]
TokenCallback = Callable[[str], None]

_MAX_ERROR_BODY_BYTES = 2048


class AIError(Exception):
    """Falha da IA, com mensagem pronta para mostrar ao usuário."""


class AICancelledError(AIError):
    """Geração cancelada pelo usuário antes da conclusão."""


@dataclass(frozen=True)
class ProviderCapabilities:
    """Capacidades declaradas por um provedor de IA."""

    streaming: bool = False
    tool_calling: bool = False
    structured_output: bool = False
    vision: bool = False
    embeddings: bool = False
    context_window: int | None = None


STATUS_MESSAGES = {
    402: "Problema de cobrança na conta da API. Verifique os créditos e o pagamento.",
    413: "A conversa ficou grande demais. Use /limpar e tente novamente.",
    504: "A API demorou demais para responder. Tente novamente.",
    529: "A API está sobrecarregada. Tente novamente em instantes.",
}


def _extract_json_object(raw: str) -> dict:
    """Extrai e valida um objeto JSON de uma resposta textual da IA."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(text)
    except ValueError as error:
        raise AIError("A IA não devolveu um JSON válido.") from error
    if not isinstance(parsed, dict):
        raise AIError("A saída estruturada da IA deve ser um objeto JSON.")
    return parsed


class AIProvider(ABC):
    name: str

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Capacidades suportadas pelo provedor atual."""
        return ProviderCapabilities()

    @abstractmethod
    def generate(self, system: str, messages: list[Message]) -> str:
        """Devolve a resposta em texto ou lança AIError."""

    def generate_stream(
        self,
        system: str,
        messages: list[Message],
        on_token: TokenCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> str:
        """Gera resposta incrementalmente; fallback chama generate()."""
        if cancel_event and cancel_event.is_set():
            raise AICancelledError("Solicitação cancelada.")
        text = self.generate(system, messages)
        if cancel_event and cancel_event.is_set():
            raise AICancelledError("Solicitação cancelada.")
        if on_token is not None:
            on_token(text)
        return text

    def generate_structured(
        self,
        system: str,
        messages: list[Message],
        required_keys: dict[str, type] | None = None,
    ) -> dict:
        """Solicita e valida saída JSON estruturada. Nunca executa código."""
        raw = self.generate(system, messages)
        data = _extract_json_object(raw)
        if required_keys:
            for key, expected_type in required_keys.items():
                if key not in data or type(data[key]) is not expected_type:
                    raise AIError(
                        f"Saída estruturada inválida: campo '{key}' ausente ou com tipo incorreto."
                    )
        return data


class SimulatedProvider(AIProvider):
    """Modo sem internet e sem chave, para testar o programa."""

    name = "simulado (sem IA real)"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(streaming=False, structured_output=False)

    def generate(self, system: str, messages: list[Message]) -> str:
        turns = sum(1 for m in messages if m["role"] == "user")
        return f"[simulação] Mensagem {turns} recebida: {messages[-1]['content']}"


class AnthropicProvider(AIProvider):
    """Provedor de IA pela API da Anthropic."""

    def __init__(self, settings: Settings, client=None):
        try:
            import anthropic
        except ImportError as e:
            raise ConfigError(
                "Biblioteca 'anthropic' não instalada. "
                "Execute: pip install -r requirements-anthropic.txt"
            ) from e

        self._sdk = anthropic
        self._model = settings.anthropic_model
        self._max_tokens = settings.max_tokens
        self.name = f"Anthropic ({settings.anthropic_model})"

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

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            streaming=False,
            tool_calling=False,
            structured_output=True,
            vision=False,
            embeddings=False,
            context_window=None,
        )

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
                "Verifique JARVIS_ANTHROPIC_MODEL."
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
    """Provedor de IA local utilizando a API direta do Ollama."""

    def __init__(
        self,
        settings: Settings,
        url: str | None = None,
    ):
        self._model = settings.ollama_model
        self._timeout = settings.timeout
        self._num_ctx = settings.ollama_num_ctx
        self._options: dict[str, object] = {
            "num_ctx": settings.ollama_num_ctx,
            "num_predict": settings.ollama_num_predict,
        }
        if settings.ollama_temperature is not None:
            self._options["temperature"] = settings.ollama_temperature
        if settings.ollama_top_p is not None:
            self._options["top_p"] = settings.ollama_top_p
        if settings.ollama_repeat_penalty is not None:
            self._options["repeat_penalty"] = settings.ollama_repeat_penalty

        if url is not None:
            normalized = url.rstrip("/")
            self._url = normalized if normalized.endswith("/api/chat") else f"{normalized}/api/chat"
        else:
            self._url = settings.ollama_chat_url()

        self._base_url = (
            self._url[: -len("/api/chat")]
            if self._url.endswith("/api/chat")
            else self._url
        )

        # Evita que requisições locais passem por um proxy do sistema.
        self._opener = build_opener(ProxyHandler({}))

        self.name = f"Ollama ({self._model})"

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            streaming=True,
            tool_calling=False,  # habilitado somente quando validado pelo modelo
            structured_output=True,
            vision=False,
            embeddings=False,
            context_window=self._num_ctx,
        )

    def _build_payload(
        self,
        system: str,
        messages: list[Message],
        stream: bool = False,
        response_format: str | dict | None = None,
    ) -> dict:
        conversation = [
            {"role": "system", "content": system},
            *messages,
        ]
        payload: dict[str, object] = {
            "model": self._model,
            "messages": conversation,
            "stream": stream,
            "options": dict(self._options),
        }
        if response_format is not None:
            payload["format"] = response_format
        return payload

    def _make_request(self, payload: dict) -> Request:
        return Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

    def _handle_http_error(self, error: HTTPError) -> AIError:
        detail = ""
        try:
            raw = error.read(_MAX_ERROR_BODY_BYTES)
            if raw:
                body = json.loads(raw.decode("utf-8", "replace"))
                if isinstance(body, dict) and body.get("error"):
                    detail = str(body["error"])[:300]
        except Exception:
            detail = ""
        finally:
            try:
                error.close()
            except Exception:
                pass

        if error.code == 404:
            return AIError(
                f"Modelo '{self._model}' não encontrado no Ollama. "
                f"Execute: ollama pull {self._model}"
            )
        if detail and ("context" in detail.lower() or "num_ctx" in detail.lower()):
            return AIError(
                f"Contexto excedido no Ollama: {detail}. "
                "Use /limpar ou ajuste JARVIS_OLLAMA_NUM_CTX."
            )
        if detail:
            return AIError(f"Erro do Ollama (HTTP {error.code}): {detail}")
        return AIError(
            f"Erro do Ollama (HTTP {error.code}). Verifique o serviço."
        )

    def _handle_network_error(self, error: Exception) -> AIError:
        reason = getattr(error, "reason", error)
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return AIError(
                "O Ollama demorou demais para responder. "
                "Tente novamente ou aumente JARVIS_TIMEOUT."
            )
        return AIError(
            "Não foi possível conectar ao Ollama. "
            "Verifique se ele está instalado e em execução."
        )

    def generate(self, system: str, messages: list[Message]) -> str:
        request = self._make_request(
            self._build_payload(system, messages, stream=False)
        )

        try:
            with self._opener.open(
                request,
                timeout=self._timeout,
            ) as response:
                result = json.loads(response.read().decode("utf-8"))

        except HTTPError as e:
            raise self._handle_http_error(e) from e

        except (URLError, socket.timeout, TimeoutError, OSError, HTTPException) as e:
            raise self._handle_network_error(e) from e

        except (ValueError, RecursionError) as e:
            # ValueError cobre JSON e UTF-8 inválidos.
            raise AIError(
                "O Ollama devolveu uma resposta inválida."
            ) from e

        return self._parse(result)

    def generate_stream(
        self,
        system: str,
        messages: list[Message],
        on_token: TokenCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> str:
        """Lê resposta NDJSON do Ollama em streaming, com cancelamento seguro."""
        if cancel_event and cancel_event.is_set():
            raise AICancelledError("Solicitação cancelada.")

        request = self._make_request(
            self._build_payload(system, messages, stream=True)
        )
        chunks: list[str] = []
        done = False
        done_reason = ""

        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                for raw_line in response:
                    if cancel_event and cancel_event.is_set():
                        raise AICancelledError("Solicitação cancelada.")
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line.decode("utf-8"))
                    except (ValueError, RecursionError) as error:
                        raise AIError(
                            "O Ollama devolveu um trecho inválido durante o streaming."
                        ) from error

                    if not isinstance(event, dict):
                        raise AIError(
                            "O Ollama devolveu uma resposta em formato inesperado."
                        )
                    if event.get("error"):
                        raise AIError(
                            f"Erro do Ollama: {str(event['error'])[:300]}"
                        )

                    message = event.get("message")
                    if message is not None:
                        if not isinstance(message, dict) or not isinstance(
                            message.get("content", ""), str
                        ):
                            raise AIError(
                                "O Ollama devolveu uma resposta em formato inesperado."
                            )
                        piece = message.get("content", "")
                        if piece:
                            chunks.append(piece)
                            if on_token is not None:
                                on_token(piece)

                    if event.get("done") is True:
                        done = True
                        if isinstance(event.get("done_reason"), str):
                            done_reason = event["done_reason"]
                        break

        except AICancelledError:
            raise
        except HTTPError as e:
            raise self._handle_http_error(e) from e
        except (URLError, socket.timeout, TimeoutError, OSError, HTTPException) as e:
            raise self._handle_network_error(e) from e

        if not done:
            raise AIError(
                "A resposta do Ollama foi interrompida antes de concluir."
            )

        text = "".join(chunks).strip()
        truncated = done_reason == "length"
        if not text:
            if truncated:
                raise AIError(
                    "O limite acabou antes do texto. "
                    "Aumente JARVIS_OLLAMA_NUM_PREDICT."
                )
            raise AIError("O Ollama devolveu uma resposta vazia.")

        if truncated:
            text += (
                "\n\n*(resposta cortada pelo limite de tokens; "
                "peça para continuar)*"
            )
        return text

    def generate_structured(
        self,
        system: str,
        messages: list[Message],
        required_keys: dict[str, type] | None = None,
    ) -> dict:
        """Solicita JSON estruturado ao Ollama usando format='json'."""
        request = self._make_request(
            self._build_payload(
                system, messages, stream=False, response_format="json"
            )
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as e:
            raise self._handle_http_error(e) from e
        except (URLError, socket.timeout, TimeoutError, OSError, HTTPException) as e:
            raise self._handle_network_error(e) from e
        except (ValueError, RecursionError) as e:
            raise AIError("O Ollama devolveu uma resposta inválida.") from e

        raw_text = self._parse(result)
        data = _extract_json_object(raw_text)
        if required_keys:
            for key, expected_type in required_keys.items():
                if key not in data or type(data[key]) is not expected_type:
                    raise AIError(
                        f"Saída estruturada inválida: campo '{key}' ausente ou com tipo incorreto."
                    )
        return data

    def _parse(self, result: object) -> str:
        """Confere o tipo de cada campo antes de usar."""
        unexpected = "O Ollama devolveu uma resposta em formato inesperado."

        if not isinstance(result, dict):
            raise AIError(unexpected)

        if result.get("error"):
            raise AIError(f"Erro do Ollama: {str(result['error'])[:300]}")

        message = result.get("message")
        if not isinstance(message, dict) or not isinstance(
            message.get("content"), str
        ):
            raise AIError(unexpected)

        if result.get("done") is False:
            raise AIError("O Ollama devolveu uma resposta incompleta.")

        text = message["content"].strip()
        truncated = result.get("done_reason") == "length"

        if not text:
            if truncated:
                raise AIError(
                    "O limite acabou antes do texto. "
                    "Aumente JARVIS_OLLAMA_NUM_PREDICT."
                )
            raise AIError("O Ollama devolveu uma resposta vazia.")

        if truncated:
            text += (
                "\n\n*(resposta cortada pelo limite de tokens; "
                "peça para continuar)*"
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
