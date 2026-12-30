"""Controlador do Desktop Command Center — orquestra o JARVIS Core real."""
from dataclasses import replace
import json
import logging
import os
from pathlib import Path
import sys
import threading

from PySide6.QtCore import QObject, Signal

from config import BASE_DIR, ConfigError, Settings, load_settings
from core.ai_engine import AICancelledError, AIError, create_provider
from core.assistant import Assistant
from core.model_manager import ModelManager
from core.tool_orchestrator import ToolOrchestrator
from hardware.communication.serial_manager import list_serial_ports
from hardware.peripherals import build_inventory_registry
from hardware.service import HardwareService
from memory.database import Database
from memory.memory_manager import MemoryManager
from tools.registry import Action, ActionParam, ActionRegistry, PermissionLevel
from utils.logger import setup_logger
from voice.pipeline import detect_voice_backends


def default_user_data_dir() -> Path:
    """Diretório de dados fora da pasta de instalação quando empacotado (.exe)."""
    if getattr(sys, "frozen", False):
        local = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(local) / "JARVIS"
    return Path(__file__).resolve().parents[1] / "data"


class JarVisController(QObject):
    """Ponte thread-safe entre a interface PySide6 e o JARVIS Core."""

    status_updated = Signal(dict)
    models_updated = Signal(list, str)
    chat_token = Signal(str)
    chat_finished = Signal(str)
    chat_error = Signal(str)
    log_message = Signal(str, str)
    pending_updated = Signal(list)
    running_changed = Signal(bool)

    def __init__(self, settings: Settings | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._settings = settings
        self._database: Database | None = None
        self._hardware: HardwareService | None = None
        self._assistant: Assistant | None = None
        self._logger: logging.Logger | None = None
        self._orchestrator: ToolOrchestrator | None = None
        self._registry = build_inventory_registry(None, simulated=False)
        self._cancel_event = threading.Event()
        self._stop_event = threading.Event()
        self._workers: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._busy = False

    def _spawn_worker(self, target, args: tuple = ()) -> threading.Thread:
        """Inicia thread daemon rastreada para shutdown determinístico."""
        def _runner():
            try:
                target(*args)
            finally:
                with self._lock:
                    self._workers = [w for w in self._workers if w is not thread and w.is_alive()]

        thread = threading.Thread(target=_runner, daemon=True)
        with self._lock:
            self._workers = [w for w in self._workers if w.is_alive()]
            self._workers.append(thread)
        thread.start()
        return thread

    @property
    def is_running(self) -> bool:
        return self._assistant is not None

    @property
    def settings(self) -> Settings:
        if self._settings is None:
            try:
                base = load_settings()
            except ConfigError:
                base = Settings()
            if getattr(sys, "frozen", False):
                base = replace(base, data_dir=default_user_data_dir())
            self._settings = base
        return self._settings

    def start_core(self, override: Settings | None = None) -> None:
        """Inicializa o JARVIS Core real (SQLite, provedor de IA e hardware opcional)."""
        with self._lock:
            if self._assistant is not None:
                return
            settings = override or self.settings
            self._settings = settings
            try:
                logger = setup_logger(settings.data_dir, settings.log_level)
                provider = create_provider(settings)
                database = Database(settings.data_dir / "jarvis.db")
                hardware = None
                if settings.hardware != "off":
                    hardware = HardwareService.from_settings(settings)
                    hardware.start()
                assistant = Assistant(
                    settings,
                    provider,
                    MemoryManager(database),
                    logger,
                    hardware,
                )
            except Exception as error:
                self.log_message.emit("ERROR", f"Falha ao iniciar Core: {error}")
                raise

            self._stop_event.clear()
            self._logger = logger
            self._database = database
            self._hardware = hardware
            self._assistant = assistant
            self._registry = build_inventory_registry(hardware, simulated=bool(getattr(hardware, "simulated", False)))
            self._orchestrator = self._build_orchestrator(assistant)

        self.log_message.emit("INFO", f"Core iniciado ({provider.name}).")
        self.running_changed.emit(True)
        self.refresh_status_async()
        self.refresh_models_async()

    def stop_core(self, join_timeout_s: float = 0.5) -> None:
        self._stop_event.set()
        self.cancel_generation()
        with self._lock:
            hw, db = self._hardware, self._database
            workers = list(self._workers)
            self._assistant = None
            self._hardware = None
            self._database = None
            self._orchestrator = None
            self._registry = build_inventory_registry(None, simulated=False)
        for worker in workers:
            if worker is not threading.current_thread():
                worker.join(timeout=join_timeout_s)
        with self._lock:
            self._workers = [w for w in self._workers if w.is_alive()]
        if hw is not None:
            hw.stop()
        if db is not None:
            db.close()
        self.log_message.emit("INFO", "Core encerrado.")
        self.running_changed.emit(False)
        self.status_updated.emit(self.build_offline_snapshot())

    def _build_orchestrator(self, assistant: Assistant) -> ToolOrchestrator:
        reg = ActionRegistry(self._logger)
        reg.register(Action(
            "system.status",
            lambda: assistant.run_command("/status"),
            {},
            permission=PermissionLevel.READ,
            description="Estado verificado do sistema JARVIS.",
            allow_ai_read=True,
        ))
        reg.register(Action(
            "hardware.diagnostics",
            lambda: assistant.run_command("/hardware"),
            {},
            permission=PermissionLevel.READ,
            description="Diagnóstico detalhado da ESP32.",
            allow_ai_read=True,
        ))
        reg.register(Action(
            "sensors.list",
            lambda: ", ".join(f"{d.name}:{d.state.value}" for d in self._registry.list_devices()),
            {},
            permission=PermissionLevel.READ,
            description="Lista sensores e dispositivos do registro.",
            allow_ai_read=True,
        ))
        reg.register(Action(
            "display.show",
            lambda text: assistant.run_command(f"/display {text}"),
            {"text": str},
            permission=PermissionLevel.CONTROL,
            needs_confirmation=True,
            description="Exibe texto curto no display OLED.",
            param_specs={"text": ActionParam(str, max_length=64)},
        ))
        return ToolOrchestrator(reg)

    def build_offline_snapshot(self) -> dict:
        voice = detect_voice_backends()
        return {
            "running": False,
            "provider": self.settings.provider,
            "ollama_available": False,
            "ollama_version": "",
            "ollama_model": self.settings.ollama_model,
            "ollama_error": "Core parado",
            "db_ok": False,
            "db_summary": "Desconectado",
            "hardware_mode": self.settings.hardware,
            "hardware_state": "disconnected",
            "devices": build_inventory_registry(None, simulated=False).to_dicts(),
            "serial_ports": list_serial_ports(),
            "voice_ready": voice.ready_for_live_audio,
            "voice_backends": {
                "faster_whisper": voice.stt_faster_whisper,
                "whisper": voice.stt_whisper,
                "piper": voice.tts_piper,
                "sounddevice": voice.audio_sounddevice,
                "pyaudio": voice.audio_pyaudio,
            },
            "diagnostics_text": "Core desligado.",
            "audit_rows": [],
            "pending_count": 0,
            "inference": {
                "samples": 0,
                "last_total_s": None,
                "median_s": None,
                "p95_s": None,
                "last_ttft_s": None,
                "last_tps": None,
            },
            "knowledge": {
                "documents": 0,
                "error_documents": 0,
                "chunks": 0,
                "categories": [],
                "fts5_enabled": False,
                "embeddings_enabled": False,
                "last_indexed_at": None,
            },
            "benchmark": self.load_latest_benchmark(),
            "web_intelligence": {
                "enabled": bool(self.settings.web_enabled),
                "provider": self.settings.web_provider,
                "online": False,
                "cache": {"entries": 0, "hits": 0, "misses": 0},
                "history_count": 0,
                "last_query": "",
                "last_status": "offline",
                "last_extracted": 0,
                "last_latency_s": 0.0,
                "history": [],
                "last_citation": None,
            },
        }

    @staticmethod
    def load_latest_benchmark() -> dict | None:
        path = BASE_DIR / "benchmarks" / "results" / "latest.json"
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def reindex_knowledge_async(self) -> None:
        assistant = self._assistant
        if assistant is None:
            self.log_message.emit("WARNING", "Inicie o Core antes de reindexar a base.")
            return

        def _worker():
            try:
                stats = assistant.knowledge.reindex()
                self.log_message.emit(
                    "INFO",
                    f"Knowledge Engine: +{stats.added} novos, ~{stats.updated} atualizados, "
                    f"={stats.unchanged} inalterados, -{stats.removed} removidos, {stats.errors} erros.",
                )
                self.refresh_status_async()
            except Exception as error:
                self.log_message.emit("ERROR", f"Erro ao reindexar base: {error}")

        self._spawn_worker(_worker)

    def refresh_status_async(self) -> None:
        if self._stop_event.is_set() and self._assistant is None:
            return
        self._spawn_worker(self._refresh_status_worker)

    def _refresh_status_worker(self) -> None:
        if self._stop_event.is_set():
            return
        assistant = self._assistant
        if assistant is None:
            self.status_updated.emit(self.build_offline_snapshot())
            return
        try:
            sys_snap = assistant.system_status()
            if self._stop_event.is_set() or self._assistant is not assistant:
                return
            is_sim = bool(getattr(self._hardware, "simulated", False))
            self._registry = build_inventory_registry(self._hardware, simulated=is_sim)
            ollama = sys_snap["ollama"]
            db = sys_snap["database"]
            hw = sys_snap["hardware"]
            voice = detect_voice_backends()
            pending = self._orchestrator.pending_requests() if self._orchestrator else []
            audit_entries = assistant._hardware_commands.registry.audit_log(20)
            payload = {
                "running": True,
                "provider": sys_snap["provider"],
                "ollama_available": bool(ollama.available) if ollama else False,
                "ollama_version": ollama.version if ollama else "",
                "ollama_model": self.settings.ollama_model,
                "ollama_error": ollama.error if ollama else "",
                "db_ok": bool(db["ok"]),
                "db_summary": f"v{db['schema_version']} | {db['memories_count']} memórias | {db['messages_count']} msgs",
                "hardware_mode": sys_snap["hardware_mode"],
                "hardware_state": ("connected" if hw.connected else hw.state) if hw else "disconnected",
                "devices": self._registry.to_dicts(),
                "serial_ports": list_serial_ports(),
                "voice_ready": voice.ready_for_live_audio,
                "voice_backends": {
                    "faster_whisper": voice.stt_faster_whisper,
                    "whisper": voice.stt_whisper,
                    "piper": voice.tts_piper,
                    "sounddevice": voice.audio_sounddevice,
                    "pyaudio": voice.audio_pyaudio,
                },
                "diagnostics_text": assistant.run_command("/diagnostico"),
                "audit_rows": [
                    {
                        "timestamp": e.timestamp,
                        "name": e.name,
                        "origin": e.origin,
                        "permission": e.permission,
                        "status": e.status,
                        "duration_ms": e.duration_ms,
                    }
                    for e in audit_entries
                ],
                "pending_count": len(pending),
                "inference": assistant.inference_summary(),
                "knowledge": assistant.knowledge.status(),
                "benchmark": self.load_latest_benchmark(),
                "web_intelligence": {
                    **assistant.research.status(),
                    "history": [
                        {
                            "timestamp": r.timestamp,
                            "query": r.query,
                            "status": r.status,
                            "provider": r.provider,
                            "extracted": r.extracted_count,
                            "latency_s": r.latency_s,
                            "sources": len(r.search_results),
                        }
                        for r in assistant.research.history()[:15]
                    ],
                    "last_citation": assistant.last_citation_report,
                },
            }
            self.status_updated.emit(payload)
            self.pending_updated.emit([
                {
                    "id": p.request_id,
                    "tool": p.tool_name,
                    "args": p.arguments,
                    "permission": p.permission.value,
                    "reason": p.reason,
                }
                for p in pending
            ])
        except Exception as error:
            self.log_message.emit("ERROR", f"Erro ao atualizar status: {error}")

    def refresh_models_async(self) -> None:
        if self._stop_event.is_set() and self._assistant is None:
            return
        self._spawn_worker(self._refresh_models_worker)

    def _refresh_models_worker(self) -> None:
        if self._stop_event.is_set():
            return
        mgr = ModelManager.from_settings(self.settings, timeout=3.0)
        status = mgr.check_readiness(self.settings.ollama_model)
        if self._stop_event.is_set():
            return
        names = [m.name for m in status.installed_models] if status.available else []
        self.models_updated.emit(names, self.settings.ollama_model)

    def send_message_async(self, text: str) -> None:
        if not text.strip():
            return
        if self._assistant is None:
            self.chat_error.emit("Inicie o Core antes de enviar mensagens.")
            return
        if self._busy:
            self.chat_error.emit("Aguarde ou cancele a geração atual.")
            return
        self._busy = True
        self._cancel_event.clear()
        self._spawn_worker(self._chat_worker, (text,))

    def _chat_worker(self, text: str) -> None:
        assistant = self._assistant
        assert assistant is not None
        try:
            if assistant.is_command(text):
                reply = assistant.run_command(text)
                self.chat_finished.emit(reply)
                self.refresh_status_async()
                return

            routed = self._orchestrator.route_natural_language(text) if self._orchestrator else None
            if routed is not None:
                self.chat_finished.emit(routed.message)
                self.refresh_status_async()
                return

            reply = assistant.ask(
                text,
                on_token=lambda tok: self.chat_token.emit(tok) if self.settings.ollama_stream else None,
                cancel_event=self._cancel_event,
            )
            self.chat_finished.emit(reply)
            self.refresh_status_async()
        except AICancelledError:
            self.chat_error.emit("Geração cancelada.")
        except AIError as error:
            self.chat_error.emit(str(error))
        except Exception as error:
            self.log_message.emit("ERROR", f"Erro no chat: {error}")
            self.chat_error.emit(f"Erro interno: {error}")
        finally:
            self._busy = False

    def cancel_generation(self) -> None:
        self._cancel_event.set()

    def confirm_action(self, request_id: str) -> str:
        if self._orchestrator is None:
            return "Core parado."
        res = self._orchestrator.confirm(request_id)
        self.log_message.emit("INFO", res.message)
        self.refresh_status_async()
        return res.message

    def reject_action(self, request_id: str) -> str:
        if self._orchestrator is None:
            return "Core parado."
        res = self._orchestrator.reject(request_id)
        self.log_message.emit("INFO", res.message)
        self.refresh_status_async()
        return res.message

    def apply_settings(self, new_settings: Settings) -> None:
        was_running = self.is_running
        if was_running:
            self.stop_core()
        self._settings = new_settings
        if was_running:
            self.start_core(new_settings)
        else:
            self.refresh_models_async()

    def list_memories(self) -> list[tuple[int, str, str]]:
        if self._assistant is None:
            return []
        return self._assistant.memory.list_memories_with_categories()

    def run_command(self, cmd: str) -> str:
        if self._assistant is None:
            return "Core parado."
        out = self._assistant.run_command(cmd)
        self.refresh_status_async()
        return out
