"""Testes das Fases 8.1 (auditoria de rejeições) e 9 (HardwareConfig/PinConfig)."""
import pytest

from config import ConfigError, Settings
from core.tool_orchestrator import ToolOrchestrator
from hardware.config import HardwareConfig, PinConfig
from tools.registry import Action, ActionError, ActionParam, ActionRegistry, PermissionLevel


def test_audit_log_registra_todas_rejeicoes_ai_sem_duplicar():
    reg = ActionRegistry()
    reg.register(Action(
        "sensor.read",
        lambda: "ok",
        {},
        permission=PermissionLevel.READ,
        allow_ai_read=True,
    ))
    reg.register(Action(
        "buzzer.beep",
        lambda ms: f"beep {ms}",
        {"ms": int},
        permission=PermissionLevel.CONTROL,
        param_specs={"ms": ActionParam(int, min_value=10, max_value=2000)},
    ))
    reg.register(Action(
        "relay.set",
        lambda on: f"relay {on}",
        {"on": bool},
        permission=PermissionLevel.SENSITIVE,
    ))
    orch = ToolOrchestrator(reg)

    # Schema inválido
    assert orch.propose_ai_call("nao-e-objeto").status == "rejected"
    assert orch.propose_ai_call({"tool": "sensor.read", "extra": 1}).status == "rejected"
    # Ferramenta desconhecida
    assert orch.propose_ai_call({"tool": "os.system", "arguments": {}}).status == "rejected"
    # Parâmetro inválido
    assert orch.propose_ai_call({"tool": "buzzer.beep", "arguments": {"ms": 99999}}).status == "rejected"
    # Sucesso READ
    assert orch.propose_ai_call({"tool": "sensor.read", "arguments": {}}).status == "executed"
    # Rejeição humana de SENSITIVE
    pending = orch.propose_ai_call({"tool": "relay.set", "arguments": {"on": True}})
    assert pending.status == "awaiting_confirmation"
    assert orch.reject(pending.pending.request_id).status == "rejected"

    statuses = [entry.status for entry in reg.audit_log()]
    assert statuses == [
        "rejected_schema",
        "rejected_schema",
        "rejected_unknown_tool",
        "rejected_params",
        "executed",
        "rejected_by_user",
    ]


def test_hardware_config_padroes_seguros_e_validacao():
    cfg = HardwareConfig.from_settings(Settings())
    assert cfg.mode == "off"
    assert cfg.board_target == "esp32dev"
    assert cfg.pins.buzzer_pin == -1
    assert cfg.pins.i2c_sda_pin == -1
    assert cfg.pins.i2c_scl_pin == -1

    with pytest.raises(ConfigError, match="I2C"):
        HardwareConfig(pins=PinConfig(i2c_sda_pin=21, i2c_scl_pin=-1)).validate()

    with pytest.raises(ConfigError, match="Conflito"):
        HardwareConfig(pins=PinConfig(buzzer_pin=21, temp_pin=21)).validate()

    with pytest.raises(ConfigError, match="I2C"):
        HardwareConfig(oled_i2c_address=0x99).validate()

    with pytest.raises(ConfigError, match="Pino"):
        HardwareConfig(pins=PinConfig(buzzer_pin=99)).validate()
