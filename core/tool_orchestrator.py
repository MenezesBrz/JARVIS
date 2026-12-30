"""Orquestração controlada de ferramentas para o JARVIS Core.

Todas as chamadas propostas por IA ou linguagem natural passam por:
  1. Validação de schema (ActionRegistry.validate_ai_call)
  2. Verificação de classe de permissão (READ / CONTROL / SENSITIVE)
  3. Confirmação humana explícita para ações CONTROL/SENSITIVE (origem AI)
  4. Auditoria sem segredos
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import re
import threading
import unicodedata
import uuid

from tools.registry import Action, ActionError, ActionRegistry, PermissionLevel, ToolResult


@dataclass(frozen=True)
class PendingToolRequest:
    """Ação aguardando confirmação explícita do usuário."""

    request_id: str
    tool_name: str
    arguments: dict
    permission: PermissionLevel
    reason: str
    requested_at: str


@dataclass(frozen=True)
class OrchestrationResult:
    """Resultado explícito de uma tentativa de orquestração."""

    status: str  # "executed" | "awaiting_confirmation" | "rejected" | "error"
    message: str
    tool_name: str = ""
    pending: PendingToolRequest | None = None
    result: ToolResult | None = None


def _norm(text: str) -> str:
    value = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in value if not unicodedata.combining(c)).strip()


class ToolOrchestrator:
    """Camada segura entre propostas da IA/usuário e o ActionRegistry."""

    def __init__(self, registry: ActionRegistry) -> None:
        self._registry = registry
        self._lock = threading.Lock()
        self._pending: dict[str, PendingToolRequest] = {}

    def pending_requests(self) -> list[PendingToolRequest]:
        with self._lock:
            return list(self._pending.values())

    def propose_ai_call(
        self,
        payload: object,
        reason: str = "Solicitado pela IA",
    ) -> OrchestrationResult:
        """Recebe proposta JSON da IA; só executa READ liberada, nunca CONTROL/SENSITIVE."""
        try:
            action, args = self._registry.validate_ai_call(payload)
        except ActionError as error:
            return OrchestrationResult(status="rejected", message=str(error))

        if (
            action.permission == PermissionLevel.READ
            and action.allow_ai_read
            and not action.needs_confirmation
        ):
            return self._execute_safe(action.name, args, origin="ai", confirmed=False)

        req = self._queue_pending(action, args, reason)
        return OrchestrationResult(
            status="awaiting_confirmation",
            message=(
                f"Ação '{action.name}' [{action.permission.value}] aguarda "
                f"confirmação explícita (id={req.request_id})."
            ),
            tool_name=action.name,
            pending=req,
        )

    def confirm(self, request_id: str) -> OrchestrationResult:
        with self._lock:
            req = self._pending.pop(request_id, None)
        if req is None:
            self._registry.record_decision(
                request_id[:40] or "empty", "user", "unknown", "rejected_unknown_request"
            )
            return OrchestrationResult(
                status="rejected",
                message="Solicitação de ação não encontrada ou já processada.",
            )
        return self._execute_safe(
            req.tool_name, req.arguments, origin="ai", confirmed=True
        )

    def reject(self, request_id: str) -> OrchestrationResult:
        with self._lock:
            req = self._pending.pop(request_id, None)
        if req is None:
            self._registry.record_decision(
                request_id[:40] or "empty", "user", "unknown", "rejected_unknown_request"
            )
            return OrchestrationResult(
                status="rejected",
                message="Solicitação de ação não encontrada ou já processada.",
            )
        self._registry.record_decision(
            req.tool_name, "user", req.permission.value, "rejected_by_user"
        )
        return OrchestrationResult(
            status="rejected",
            message=f"Ação '{req.tool_name}' recusada pelo usuário.",
            tool_name=req.tool_name,
        )

    def route_natural_language(self, text: str) -> OrchestrationResult | None:
        """Roteia pedidos claros em português/inglês sem depender de tool calling nativo."""
        n = _norm(text)
        if not n:
            return None

        if any(p in n for p in ("status do sistema", "estado do sistema", "system status")):
            if self._registry.get("system.status") is not None:
                return self._execute_safe("system.status", {}, origin="user", confirmed=False)

        if any(p in n for p in ("diagnostico", "diagnostic", "check hardware", "verificar hardware")):
            if self._registry.get("hardware.diagnostics") is not None:
                return self._execute_safe("hardware.diagnostics", {}, origin="user", confirmed=False)

        if any(p in n for p in ("sensores disponiveis", "quais sensores", "available sensors", "listar sensores")):
            if self._registry.get("sensors.list") is not None:
                return self._execute_safe("sensors.list", {}, origin="user", confirmed=False)

        if any(p in n for p in ("temperatura", "temperature")):
            if self._registry.get("temperature.read") is not None:
                return self._execute_safe("temperature.read", {}, origin="user", confirmed=False)

        if any(p in n for p in ("presenca", "presence sensor", "sensor de presenca")):
            if self._registry.get("presence.read") is not None:
                return self._execute_safe("presence.read", {}, origin="user", confirmed=False)

        # Exemplo de controle explícito: sempre pede confirmação quando vindo de linguagem natural.
        match_disp = re.search(r"(?:exiba|mostre|display)\s+(?:no display\s+)?[\"']([^\"']{1,64})[\"']", text, re.IGNORECASE)
        if match_disp and self._registry.get("display.show") is not None:
            return self.propose_ai_call(
                {"tool": "display.show", "arguments": {"text": match_disp.group(1)}},
                reason=f"Pedido em linguagem natural: exibir texto",
            )

        return None

    def _queue_pending(self, action: Action, args: dict, reason: str) -> PendingToolRequest:
        req = PendingToolRequest(
            request_id=uuid.uuid4().hex[:8],
            tool_name=action.name,
            arguments=dict(args),
            permission=action.permission,
            reason=reason[:160],
            requested_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        with self._lock:
            self._pending[req.request_id] = req
        return req

    def _execute_safe(
        self,
        name: str,
        args: dict,
        *,
        origin: str,
        confirmed: bool,
    ) -> OrchestrationResult:
        try:
            res = self._registry.execute_tool(
                name, args, origin=origin, confirmed=confirmed
            )
            return OrchestrationResult(
                status="executed",
                message=res.output,
                tool_name=name,
                result=res,
            )
        except ActionError as error:
            return OrchestrationResult(
                status="rejected",
                message=str(error),
                tool_name=name,
            )
        except Exception as error:
            return OrchestrationResult(
                status="error",
                message=str(error),
                tool_name=name,
            )
