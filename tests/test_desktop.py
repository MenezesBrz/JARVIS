"""Testes do JARVIS Desktop Command Center (executam em .venv-desktop com PySide6)."""
import os
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PySide6 = pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from config import Settings
from desktop.controller import JarVisController
from desktop.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    return app


def test_desktop_startup_core_lifecycle_e_confirmacao(qapp, tmp_path):
    settings = Settings(provider="simulado", data_dir=tmp_path)
    controller = JarVisController(settings=settings)
    window = MainWindow(controller)
    try:
        assert not controller.is_running
        controller.start_core(settings)
        assert controller.is_running
        assert "JARVIS" in controller.run_command("/status")

        # Confirmação de ação CONTROL via orquestrador.
        orch = controller._orchestrator
        assert orch is not None
        res = orch.propose_ai_call({"tool": "display.show", "arguments": {"text": "Teste"}})
        assert res.status == "awaiting_confirmation"
        rej = controller.reject_action(res.pending.request_id)
        assert "recusada" in rej

        # Propagação de estados físicos, simulados, desconectados e erro sem reiniciar a UI.
        for hw_state in ("connected", "simulated", "disconnected", "error"):
            snap = controller.build_offline_snapshot()
            snap["running"] = True
            snap["hardware_state"] = hw_state
            window._apply_snapshot(snap)
            assert window.card_hw._value.text() == hw_state.upper()

        # Shutdown repetido é seguro e idempotente.
        controller.stop_core()
        controller.stop_core()
        assert not controller.is_running
        snap = controller.build_offline_snapshot()
        assert snap["running"] is False
        assert snap["hardware_state"] == "disconnected"
    finally:
        window.close()
