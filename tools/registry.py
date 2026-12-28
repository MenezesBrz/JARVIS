"""Camada entre um pedido e uma ação real: só o que está registrado roda."""
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import logging
import threading
import time


class ActionError(Exception):
    """Ação recusada, com o motivo."""


class PermissionLevel(str, Enum):
    """Classes de permissão para ações/ferramentas registradas."""

    READ = "read"            # consulta não destrutiva
    CONTROL = "control"      # operação reversível em dispositivo aprovado
    SENSITIVE = "sensitive"  # operação que exige confirmação explícita


@dataclass(frozen=True)
class ActionParam:
    """Esquema validável de um parâmetro de ferramenta."""

    type: type
    description: str = ""
    min_value: int | float | None = None
    max_value: int | float | None = None
    max_length: int | None = None


@dataclass(frozen=True)
class Action:
    name: str
    handler: Callable[..., str]
    params: dict[str, type]
    needs_confirmation: bool = False
    permission: PermissionLevel = PermissionLevel.CONTROL
    description: str = ""
    param_specs: dict[str, ActionParam] = field(default_factory=dict)
    dedup_window_s: float = 0.0
    allow_ai_read: bool = False


@dataclass(frozen=True)
class ToolResult:
    """Resultado estruturado de uma execução de ferramenta."""

    name: str
    origin: str
    permission: PermissionLevel
    status: str  # "executed" | "rejected" | "error" | "duplicate"
    output: str
    duration_ms: float
    timestamp: str


@dataclass(frozen=True)
class AuditEntry:
    """Registro de auditoria sem valores sensíveis dos parâmetros."""

    timestamp: str
    name: str
    origin: str
    permission: str
    status: str
    duration_ms: float


_TYPE_TO_JSON = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
}


class ActionRegistry:
    def __init__(
        self,
        logger: logging.Logger | None = None,
        audit_size: int = 200,
    ):
        self._actions: dict[str, Action] = {}
        self._log = logger or logging.getLogger("jarvis.acoes")
        self._lock = threading.Lock()
        self._audit: deque[AuditEntry] = deque(maxlen=audit_size)
        self._recent_calls: dict[tuple[str, str], float] = {}

    def register(self, action: Action) -> None:
        with self._lock:
            self._actions[action.name] = action

    def list_actions(self) -> list[Action]:
        with self._lock:
            return list(self._actions.values())

    def get(self, name: str) -> Action | None:
        with self._lock:
            return self._actions.get(name)

    def audit_log(self, limit: int = 20) -> list[AuditEntry]:
        with self._lock:
            items = list(self._audit)
        return items[-limit:] if limit > 0 else []

    def to_json_schema(self) -> list[dict]:
        """Exporta esquemas explícitos das ferramentas registradas."""
        schemas: list[dict] = []
        for action in self.list_actions():
            properties: dict[str, dict] = {}
            for param_name, param_type in action.params.items():
                spec = action.param_specs.get(param_name)
                prop: dict[str, object] = {
                    "type": _TYPE_TO_JSON.get(param_type, "string"),
                }
                if spec:
                    if spec.description:
                        prop["description"] = spec.description
                    if spec.min_value is not None:
                        prop["minimum"] = spec.min_value
                    if spec.max_value is not None:
                        prop["maximum"] = spec.max_value
                    if spec.max_length is not None:
                        prop["maxLength"] = spec.max_length
                properties[param_name] = prop
            schemas.append({
                "name": action.name,
                "description": action.description,
                "permission": action.permission.value,
                "needs_confirmation": action.needs_confirmation,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": list(action.params.keys()),
                    "additionalProperties": False,
                },
            })
        return schemas

    def _validate_params(self, action: Action, params: dict) -> None:
        if not isinstance(params, dict):
            raise ActionError("Parâmetros inválidos.")
        if set(params) - set(action.params):
            raise ActionError("Parâmetros inválidos.")
        for key, value in params.items():
            expected = action.params[key]
            if type(value) is not expected:
                raise ActionError("Parâmetros inválidos.")
            spec = action.param_specs.get(key)
            if spec is None:
                continue
            if expected in (int, float):
                if spec.min_value is not None and value < spec.min_value:
                    raise ActionError(f"Parâmetro '{key}' abaixo do mínimo permitido.")
                if spec.max_value is not None and value > spec.max_value:
                    raise ActionError(f"Parâmetro '{key}' acima do máximo permitido.")
            if expected is str and spec.max_length is not None and len(value) > spec.max_length:
                raise ActionError(f"Parâmetro '{key}' excede o tamanho máximo.")

    def validate_ai_call(self, payload: object) -> tuple[Action, dict]:
        """Valida uma proposta JSON vinda de um modelo de IA sem executá-la."""
        if not isinstance(payload, dict):
            self._record_audit("invalid_payload", "ai", "unknown", "rejected_schema", 0.0)
            raise ActionError("Chamada de ferramenta inválida: esperado objeto JSON.")
        if set(payload) - {"tool", "arguments"}:
            name_hint = str(payload.get("tool", "invalid_payload"))[:40]
            self._record_audit(name_hint, "ai", "unknown", "rejected_schema", 0.0)
            raise ActionError("Chamada de ferramenta contém campos desconhecidos.")
        name = payload.get("tool")
        args = payload.get("arguments", {})
        if not isinstance(name, str) or not isinstance(args, dict):
            self._record_audit("invalid_payload", "ai", "unknown", "rejected_schema", 0.0)
            raise ActionError("Chamada de ferramenta deve conter 'tool' (texto) e 'arguments' (objeto).")
        action = self.get(name)
        if action is None:
            self._record_audit(name[:40], "ai", "unknown", "rejected_unknown_tool", 0.0)
            raise ActionError(f"Ferramenta desconhecida: {name}")
        try:
            self._validate_params(action, args)
        except ActionError:
            self._record_audit(action.name, "ai", action.permission.value, "rejected_params", 0.0)
            raise
        return action, args

    def record_decision(
        self,
        name: str,
        origin: str,
        permission: str,
        status: str,
    ) -> None:
        """Registra decisões externas de orquestração (ex.: recusa explícita)."""
        self._record_audit(name[:40], origin, permission, status, 0.0)

    def _record_audit(
        self,
        name: str,
        origin: str,
        permission: str,
        status: str,
        duration_ms: float,
    ) -> str:
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._lock:
            self._audit.append(
                AuditEntry(ts, name, origin, permission, status, round(duration_ms, 2))
            )
        return ts

    def execute_tool(
        self,
        name: str,
        params: dict,
        origin: str = "user",
        confirmed: bool = False,
    ) -> ToolResult:
        """Executa ação registrada retornando resultado estruturado."""
        start = time.monotonic()
        action = self.get(name)
        if action is None:
            self._record_audit(name, origin, "unknown", "rejected", 0.0)
            raise ActionError("Ação desconhecida.")
        if origin not in ("user", "ai"):
            self._record_audit(name, origin, action.permission.value, "rejected", 0.0)
            raise ActionError("Origem não permitida.")

        try:
            self._validate_params(action, params)
        except ActionError:
            self._record_audit(name, origin, action.permission.value, "rejected", 0.0)
            raise

        ai_auto_read = (
            origin == "ai"
            and action.permission == PermissionLevel.READ
            and action.allow_ai_read
            and not action.needs_confirmation
        )
        requires_confirmation = (
            action.needs_confirmation
            or action.permission == PermissionLevel.SENSITIVE
            or (origin == "ai" and not ai_auto_read)
        )
        if requires_confirmation and not confirmed:
            self._record_audit(name, origin, action.permission.value, "rejected", 0.0)
            raise ActionError("Esta ação precisa da sua confirmação.")

        # Prevenção opcional de ações idênticas repetidas em janela curta.
        if action.dedup_window_s > 0:
            call_key = (name, repr(sorted(params.items())))
            now = time.monotonic()
            is_duplicate = False
            with self._lock:
                previous = self._recent_calls.get(call_key)
                if previous is not None and (now - previous) < action.dedup_window_s:
                    is_duplicate = True
                else:
                    self._recent_calls[call_key] = now
                    if len(self._recent_calls) > 128:
                        cutoff = now - 60.0
                        self._recent_calls = {
                            k: v for k, v in self._recent_calls.items() if v >= cutoff
                        }
            if is_duplicate:
                self._record_audit(name, origin, action.permission.value, "duplicate", 0.0)
                raise ActionError("Ação repetida ignorada (aguarde um instante).")

        self._log.info("Ação %s (origem: %s, permissão: %s)", name, origin, action.permission.value)
        try:
            output = action.handler(**params)
        except Exception:
            duration_ms = (time.monotonic() - start) * 1000
            self._record_audit(name, origin, action.permission.value, "error", duration_ms)
            raise
        duration_ms = (time.monotonic() - start) * 1000
        ts = self._record_audit(name, origin, action.permission.value, "executed", duration_ms)
        return ToolResult(
            name=name,
            origin=origin,
            permission=action.permission,
            status="executed",
            output=output,
            duration_ms=round(duration_ms, 2),
            timestamp=ts,
        )

    def execute(
        self, name: str, params: dict, origin: str = "user", confirmed: bool = False
    ) -> str:
        """origin: "user" (digitou o comando) ou "ai" (sempre exige confirmação)."""
        return self.execute_tool(name, params, origin=origin, confirmed=confirmed).output
