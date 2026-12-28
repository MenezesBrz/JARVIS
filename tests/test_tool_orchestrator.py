"""Testes da Fase 6: ToolOrchestrator com permissões, confirmação e linguagem natural."""
from core.tool_orchestrator import ToolOrchestrator
from tools.registry import Action, ActionParam, ActionRegistry, PermissionLevel


def _make_orchestrator():
    executed = []
    reg = ActionRegistry()
    reg.register(Action(
        "system.status",
        lambda: "OK",
        {},
        permission=PermissionLevel.READ,
        allow_ai_read=True,
    ))
    reg.register(Action(
        "display.show",
        lambda text: executed.append(("display", text)) or f"Exibido: {text}",
        {"text": str},
        permission=PermissionLevel.CONTROL,
        needs_confirmation=True,
        param_specs={"text": ActionParam(str, max_length=64)},
    ))
    reg.register(Action(
        "relay.set",
        lambda on: executed.append(("relay", on)) or f"Relé: {on}",
        {"on": bool},
        permission=PermissionLevel.SENSITIVE,
    ))
    return ToolOrchestrator(reg), executed, reg


def test_read_liberada_e_control_exige_confirmacao():
    orch, executed, reg = _make_orchestrator()
    res_read = orch.propose_ai_call({"tool": "system.status", "arguments": {}})
    assert res_read.status == "executed" and res_read.message == "OK"

    res_ctrl = orch.propose_ai_call({"tool": "display.show", "arguments": {"text": "Oi"}})
    assert res_ctrl.status == "awaiting_confirmation"
    assert res_ctrl.pending is not None
    assert executed == []

    confirmed = orch.confirm(res_ctrl.pending.request_id)
    assert confirmed.status == "executed"
    assert executed == [("display", "Oi")]
    assert len(reg.audit_log()) >= 2


def test_sensitive_rejeitada_e_argumentos_invalidos():
    orch, executed, _ = _make_orchestrator()
    res = orch.propose_ai_call({"tool": "relay.set", "arguments": {"on": True}})
    assert res.status == "awaiting_confirmation"
    rejected = orch.reject(res.pending.request_id)
    assert rejected.status == "rejected"
    assert executed == []

    bad = orch.propose_ai_call({"tool": "os.system", "arguments": {}})
    assert bad.status == "rejected"
    bad2 = orch.propose_ai_call({"tool": "display.show", "arguments": {"text": "x" * 70}})
    assert bad2.status == "rejected"


def test_roteamento_linguagem_natural():
    orch, executed, _ = _make_orchestrator()
    r1 = orch.route_natural_language("JARVIS, qual o status do sistema?")
    assert r1 is not None and r1.status == "executed"

    r2 = orch.route_natural_language('Mostre no display "Alerta"')
    assert r2 is not None and r2.status == "awaiting_confirmation"
    assert executed == []
    assert orch.route_natural_language("Explique o que é um capacitor") is None
