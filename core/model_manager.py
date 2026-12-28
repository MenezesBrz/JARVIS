"""Diagnóstico e gerenciamento de modelos locais do Ollama."""
from dataclasses import dataclass, field
import json
import socket
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from config import Settings


@dataclass(frozen=True)
class InstalledModel:
    """Resumo de um modelo instalado no servidor Ollama."""

    name: str
    size_bytes: int = 0
    family: str = ""
    parameter_size: str = ""
    quantization: str = ""


@dataclass(frozen=True)
class ModelDetails:
    """Metadados e capacidades reportados pelo Ollama para um modelo."""

    name: str
    capabilities: tuple[str, ...] = ()
    family: str = ""
    parameter_size: str = ""
    quantization: str = ""
    context_length: int | None = None


@dataclass(frozen=True)
class OllamaStatus:
    """Estado de disponibilidade e prontidão do servidor Ollama."""

    available: bool
    base_url: str
    version: str = ""
    latency_ms: float | None = None
    active_model: str = ""
    model_installed: bool | None = None
    installed_models: tuple[InstalledModel, ...] = field(default_factory=tuple)
    error: str = ""


def _model_matches(installed_name: str, target: str) -> bool:
    if installed_name == target:
        return True
    if ":" not in target and installed_name == f"{target}:latest":
        return True
    return False


class ModelManager:
    """Consulta disponibilidade, modelos instalados e metadados do Ollama."""

    def __init__(self, base_url: str, timeout: float = 3.0):
        normalized = base_url.rstrip("/")
        if normalized.endswith("/api/chat"):
            normalized = normalized[: -len("/api/chat")]
        self._base_url = normalized
        self._timeout = timeout
        self._opener = build_opener(ProxyHandler({}))

    @classmethod
    def from_settings(cls, settings: Settings, timeout: float = 3.0) -> "ModelManager":
        return cls(settings.ollama_base_url(), timeout=timeout)

    def _get_json(self, path: str) -> dict:
        request = Request(f"{self._base_url}{path}", method="GET")
        with self._opener.open(request, timeout=self._timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Resposta inesperada do Ollama.")
        return payload

    def _post_json(self, path: str, body: dict) -> dict:
        request = Request(
            f"{self._base_url}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self._opener.open(request, timeout=self._timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Resposta inesperada do Ollama.")
        return payload

    def list_models(self) -> list[InstalledModel]:
        payload = self._get_json("/api/tags")
        raw_models = payload.get("models")
        if not isinstance(raw_models, list):
            raise ValueError("Lista de modelos em formato inválido.")
        models: list[InstalledModel] = []
        for entry in raw_models:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                continue
            details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
            size = entry.get("size")
            models.append(
                InstalledModel(
                    name=entry["name"],
                    size_bytes=size if type(size) is int and size >= 0 else 0,
                    family=str(details.get("family", "")),
                    parameter_size=str(details.get("parameter_size", "")),
                    quantization=str(details.get("quantization_level", "")),
                )
            )
        return models

    def get_model_info(self, model_name: str) -> ModelDetails:
        payload = self._post_json("/api/show", {"model": model_name})
        details = payload.get("details") if isinstance(payload.get("details"), dict) else {}
        caps_raw = payload.get("capabilities")
        caps = tuple(c for c in caps_raw if isinstance(c, str)) if isinstance(caps_raw, list) else ()
        context_length = None
        model_info = payload.get("model_info")
        if isinstance(model_info, dict):
            for key, value in model_info.items():
                if key.endswith(".context_length") and type(value) is int and value > 0:
                    context_length = value
                    break
        return ModelDetails(
            name=model_name,
            capabilities=caps,
            family=str(details.get("family", "")),
            parameter_size=str(details.get("parameter_size", "")),
            quantization=str(details.get("quantization_level", "")),
            context_length=context_length,
        )

    def check_readiness(self, active_model: str = "") -> OllamaStatus:
        start = time.monotonic()
        try:
            version_payload = self._get_json("/api/version")
            version = str(version_payload.get("version", ""))
            models = self.list_models()
            latency_ms = round((time.monotonic() - start) * 1000, 1)
        except HTTPError as error:
            try:
                error.close()
            except Exception:
                pass
            return OllamaStatus(
                available=False,
                base_url=self._base_url,
                active_model=active_model,
                error=f"Ollama respondeu com erro HTTP {error.code}.",
            )
        except (URLError, socket.timeout, TimeoutError, OSError, HTTPException) as error:
            reason = getattr(error, "reason", error)
            if isinstance(reason, (socket.timeout, TimeoutError)):
                msg = "Tempo esgotado ao consultar o Ollama."
            else:
                msg = "Ollama indisponível (verifique se o serviço está em execução)."
            return OllamaStatus(
                available=False,
                base_url=self._base_url,
                active_model=active_model,
                error=msg,
            )
        except ValueError:
            return OllamaStatus(
                available=False,
                base_url=self._base_url,
                active_model=active_model,
                error="O Ollama devolveu uma resposta malformada.",
            )

        installed = None
        error_msg = ""
        if active_model:
            installed = any(_model_matches(m.name, active_model) for m in models)
            if not installed:
                error_msg = (
                    f"Modelo '{active_model}' não encontrado. "
                    f"Execute: ollama pull {active_model}"
                )
        return OllamaStatus(
            available=True,
            base_url=self._base_url,
            version=version,
            latency_ms=latency_ms,
            active_model=active_model,
            model_installed=installed,
            installed_models=tuple(models),
            error=error_msg,
        )
