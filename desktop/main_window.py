"""Janela principal do JARVIS Desktop Command Center (PySide6)."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from dataclasses import replace
import html

from core.markdown_render import markdown_to_safe_html
from desktop.controller import JarVisController
from desktop.theme import DARK_QSS, STATUS_COLORS


class StatusCard(QFrame):
    def __init__(self, title: str, value: str = "—", color: str = "#64748b"):
        super().__init__()
        self.setProperty("class", "Card")
        layout = QVBoxLayout(self)
        self._title = QLabel(title)
        self._title.setProperty("class", "CardTitle")
        self._value = QLabel(value)
        self._value.setProperty("class", "CardValue")
        self._value.setStyleSheet(f"color: {color};")
        layout.addWidget(self._title)
        layout.addWidget(self._value)

    def set_state(self, value: str, status_key: str) -> None:
        color = STATUS_COLORS.get(status_key, "#e2e8f0")
        self._value.setText(value)
        self._value.setStyleSheet(f"color: {color};")


class MainWindow(QMainWindow):
    NAV_ITEMS = [
        "Dashboard",
        "AI Chat",
        "Knowledge",
        "Web Intelligence",
        "Benchmark",
        "Hardware",
        "Sensors",
        "Voice",
        "Diagnostics",
        "Memory",
        "Settings",
    ]

    def __init__(self, controller: JarVisController):
        super().__init__()
        self.controller = controller
        self._streaming_active = False
        self.setWindowTitle("J.A.R.V.I.S. — Desktop Command Center")
        self.resize(1180, 740)
        self.setStyleSheet(DARK_QSS)

        self._build_ui()
        self._connect_signals()
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(5000)
        self._status_timer.timeout.connect(self._on_auto_refresh)
        self._status_timer.start()
        self._apply_snapshot(self.controller.build_offline_snapshot())

    def _on_auto_refresh(self) -> None:
        if self.controller.is_running:
            self.controller.refresh_status_async()

    def _build_ui(self) -> None:
        root = QWidget()
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side_layout = QVBoxLayout(sidebar)
        brand = QLabel("J.A.R.V.I.S.")
        brand.setObjectName("BrandTitle")
        subtitle = QLabel("Command Center • Local First")
        subtitle.setObjectName("BrandSubtitle")
        side_layout.addWidget(brand)
        side_layout.addWidget(subtitle)
        side_layout.addSpacing(12)

        self.nav = QListWidget()
        self.nav.setObjectName("NavList")
        self.nav.addItems(self.NAV_ITEMS)
        self.nav.setCurrentRow(0)
        side_layout.addWidget(self.nav, 1)

        self.btn_start = QPushButton("Start Core")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_stop = QPushButton("Stop Core")
        self.btn_stop.setObjectName("DangerBtn")
        self.btn_stop.setEnabled(False)
        side_layout.addWidget(self.btn_start)
        side_layout.addWidget(self.btn_stop)

        # Content stack
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_dashboard())
        self.stack.addWidget(self._build_chat())
        self.stack.addWidget(self._build_knowledge())
        self.stack.addWidget(self._build_web_intelligence())
        self.stack.addWidget(self._build_benchmark())
        self.stack.addWidget(self._build_hardware())
        self.stack.addWidget(self._build_sensors())
        self.stack.addWidget(self._build_voice())
        self.stack.addWidget(self._build_diagnostics())
        self.stack.addWidget(self._build_memory())
        self.stack.addWidget(self._build_settings())

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Offline — clique em Start Core para inicializar.")

    def _build_dashboard(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Dashboard")
        title.setStyleSheet("font-size: 16pt; font-weight: 700;")
        layout.addWidget(title)

        grid = QGridLayout()
        self.card_core = StatusCard("JARVIS Core", "OFFLINE", "offline")
        self.card_ollama = StatusCard("Ollama / IA", "OFFLINE", "offline")
        self.card_hw = StatusCard("ESP32 Hardware", "DISCONNECTED", "disconnected")
        self.card_db = StatusCard("SQLite Memory", "DISCONNECTED", "disconnected")
        self.card_voice = StatusCard("Voice Subsystem", "OPTIONAL", "unavailable")
        self.card_pending = StatusCard("Pending Actions", "0", STATUS_COLORS["online"])
        self.card_latency = StatusCard("Latency (last / med / p95)", "Sem dados", "unavailable")
        self.card_tps = StatusCard("TTFT / tok/s", "Sem dados", "unavailable")
        self.card_kb = StatusCard("Knowledge Base", "0 docs", "unavailable")
        grid.addWidget(self.card_core, 0, 0)
        grid.addWidget(self.card_ollama, 0, 1)
        grid.addWidget(self.card_hw, 0, 2)
        grid.addWidget(self.card_db, 1, 0)
        grid.addWidget(self.card_voice, 1, 1)
        grid.addWidget(self.card_pending, 1, 2)
        grid.addWidget(self.card_latency, 2, 0)
        grid.addWidget(self.card_tps, 2, 1)
        grid.addWidget(self.card_kb, 2, 2)
        layout.addLayout(grid)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton("Refresh Status")
        row.addWidget(self.btn_refresh)
        row.addStretch()
        layout.addLayout(row)

        layout.addWidget(QLabel("Notificações / Eventos Recentes"))
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box, 1)
        return page

    def _build_chat(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("AI Chat (execução em thread separada — não trava a GUI)"))
        self.chat_view = QTextBrowser()
        self.chat_view.setReadOnly(True)
        self.chat_view.setOpenExternalLinks(True)
        layout.addWidget(self.chat_view, 1)

        input_row = QHBoxLayout()
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Digite uma mensagem ou comando (ex.: /status)...")
        self.btn_send = QPushButton("Send")
        self.btn_send.setObjectName("PrimaryBtn")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_clear_chat = QPushButton("New Session")
        input_row.addWidget(self.chat_input, 1)
        input_row.addWidget(self.btn_send)
        input_row.addWidget(self.btn_cancel)
        input_row.addWidget(self.btn_clear_chat)
        layout.addLayout(input_row)
        return page

    def _build_knowledge(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Knowledge Engine (SQLite FTS5 / BM25 incremental)"))
        self.kb_summary_label = QLabel("Base não carregada.")
        layout.addWidget(self.kb_summary_label)
        brow = QHBoxLayout()
        self.kb_search_input = QLineEdit()
        self.kb_search_input.setPlaceholderText("Buscar na base verificada...")
        self.btn_kb_search = QPushButton("Buscar")
        self.btn_kb_reindex = QPushButton("Reindexar")
        self.btn_kb_reindex.setObjectName("PrimaryBtn")
        brow.addWidget(self.kb_search_input, 1)
        brow.addWidget(self.btn_kb_search)
        brow.addWidget(self.btn_kb_reindex)
        layout.addLayout(brow)
        self.kb_results = QPlainTextEdit()
        self.kb_results.setReadOnly(True)
        layout.addWidget(self.kb_results, 1)
        return page

    def _build_web_intelligence(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Web Intelligence (Project A.R.I.A.)")
        title.setProperty("class", "SectionTitle")
        self.web_status_label = QLabel(
            "Modo: Offline (local-first) | Provedor: offline | Cache: 0 entradas"
        )
        self.web_citation_label = QLabel("Validação de citações: sem pesquisa recente")
        self.web_history_table = QTableWidget(0, 5)
        self.web_history_table.setHorizontalHeaderLabels(
            ["Timestamp", "Consulta", "Status", "Fontes", "Duração (s)"]
        )
        self.web_history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(title)
        layout.addWidget(self.web_status_label)
        layout.addWidget(self.web_citation_label)
        layout.addWidget(self.web_history_table, 1)
        return page

    def _build_benchmark(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Intelligence Benchmark (dados reais salvos em benchmarks/results/latest.json)"))
        self.bench_text = QPlainTextEdit()
        self.bench_text.setReadOnly(True)
        layout.addWidget(self.bench_text, 1)
        return page

    def _build_hardware(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Dispositivos & Hardware Registry (distingue físico vs simulado)"))
        self.hw_table = QTableWidget(0, 5)
        self.hw_table.setHorizontalHeaderLabels(["Nome", "Tipo", "Estado", "Simulado", "Notas"])
        self.hw_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.hw_table, 1)

        layout.addWidget(QLabel("Portas Seriais Detectadas (CH340C / CP210x / ESP32)"))
        self.serial_box = QPlainTextEdit()
        self.serial_box.setReadOnly(True)
        self.serial_box.setMaximumHeight(120)
        layout.addWidget(self.serial_box)
        return page

    def _build_sensors(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Sensores (valores exibidos somente quando lidos de hardware ou simulação explícita)"))
        self.sensor_table = QTableWidget(0, 4)
        self.sensor_table.setHorizontalHeaderLabels(["Sensor", "Estado", "Última Leitura", "Atualizado"])
        self.sensor_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.sensor_table, 1)
        return page

    def _build_voice(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Voice Subsystem (Push-to-Talk, processamento local opcional)"))
        self.voice_status_label = QLabel("Detectando backends...")
        layout.addWidget(self.voice_status_label)
        privacy = QLabel(
            "Privacidade: o microfone nunca fica ativo em segundo plano "
            "e nenhum áudio é gravado em disco por padrão."
        )
        privacy.setStyleSheet("color: #94a3b8;")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        layout.addStretch()
        return page

    def _build_diagnostics(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Diagnóstico Técnico"))
        self.diag_text = QPlainTextEdit()
        self.diag_text.setReadOnly(True)
        self.diag_text.setMaximumHeight(200)
        layout.addWidget(self.diag_text)

        layout.addWidget(QLabel("Ações Aguardando Confirmação"))
        self.pending_list = QListWidget()
        self.pending_list.setMaximumHeight(120)
        layout.addWidget(self.pending_list)
        prow = QHBoxLayout()
        self.btn_confirm_action = QPushButton("Confirm Selected")
        self.btn_confirm_action.setObjectName("PrimaryBtn")
        self.btn_reject_action = QPushButton("Reject Selected")
        self.btn_reject_action.setObjectName("DangerBtn")
        prow.addWidget(self.btn_confirm_action)
        prow.addWidget(self.btn_reject_action)
        prow.addStretch()
        layout.addLayout(prow)

        layout.addWidget(QLabel("Audit Trail (ActionRegistry)"))
        self.audit_table = QTableWidget(0, 6)
        self.audit_table.setHorizontalHeaderLabels(
            ["Timestamp", "Ação", "Origem", "Permissão", "Status", "ms"]
        )
        self.audit_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.audit_table, 1)
        return page

    def _build_memory(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        self.mem_input = QLineEdit()
        self.mem_input.setPlaceholderText("Adicionar memória (/lembrar)...")
        self.btn_mem_add = QPushButton("Remember")
        self.btn_mem_refresh = QPushButton("Refresh")
        self.btn_mem_backup = QPushButton("Backup DB")
        row.addWidget(self.mem_input, 1)
        row.addWidget(self.btn_mem_add)
        row.addWidget(self.btn_mem_refresh)
        row.addWidget(self.btn_mem_backup)
        layout.addLayout(row)

        self.mem_table = QTableWidget(0, 3)
        self.mem_table.setHorizontalHeaderLabels(["ID", "Categoria", "Conteúdo"])
        self.mem_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.mem_table, 1)
        return page

    def _build_settings(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form = QFormLayout()
        s = self.controller.settings
        self.set_provider = QComboBox()
        self.set_provider.addItems(["ollama", "simulado", "anthropic"])
        self.set_provider.setCurrentText(s.provider)
        self.set_model = QComboBox()
        self.set_model.setEditable(True)
        self.set_model.setCurrentText(s.ollama_model)
        self.set_url = QLineEdit(s.ollama_url)
        self.set_stream = QCheckBox("Ativar streaming NDJSON")
        self.set_stream.setChecked(s.ollama_stream)
        self.set_hw = QComboBox()
        self.set_hw.addItems(["off", "serial", "wifi"])
        self.set_hw.setCurrentText(s.hardware)
        self.set_data_dir = QLabel(str(s.data_dir))
        form.addRow("Provedor:", self.set_provider)
        form.addRow("Modelo Ollama:", self.set_model)
        form.addRow("URL Ollama:", self.set_url)
        form.addRow("Streaming:", self.set_stream)
        form.addRow("Hardware Mode:", self.set_hw)
        form.addRow("Diretório de dados:", self.set_data_dir)
        layout.addLayout(form)
        self.btn_apply_settings = QPushButton("Apply Settings")
        self.btn_apply_settings.setObjectName("PrimaryBtn")
        layout.addWidget(self.btn_apply_settings, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        return page

    def _connect_signals(self) -> None:
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.btn_start.clicked.connect(self._on_start)
        self.btn_stop.clicked.connect(self.controller.stop_core)
        self.btn_refresh.clicked.connect(self.controller.refresh_status_async)
        self.btn_send.clicked.connect(self._on_send)
        self.chat_input.returnPressed.connect(self._on_send)
        self.btn_cancel.clicked.connect(self.controller.cancel_generation)
        self.btn_clear_chat.clicked.connect(lambda: self.chat_view.append(f"<i>{self.controller.run_command('/limpar')}</i>"))
        self.btn_mem_add.clicked.connect(self._on_mem_add)
        self.btn_mem_refresh.clicked.connect(self._refresh_memories)
        self.btn_mem_backup.clicked.connect(lambda: QMessageBox.information(self, "Backup", self.controller.run_command("/memoria backup")))
        self.btn_confirm_action.clicked.connect(self._on_confirm_action)
        self.btn_reject_action.clicked.connect(self._on_reject_action)
        self.btn_apply_settings.clicked.connect(self._on_apply_settings)
        self.btn_kb_search.clicked.connect(self._on_kb_search)
        self.btn_kb_reindex.clicked.connect(self.controller.reindex_knowledge_async)

        self.controller.running_changed.connect(self._on_running_changed)
        self.controller.status_updated.connect(self._apply_snapshot)
        self.controller.models_updated.connect(self._on_models_updated)
        self.controller.chat_token.connect(self._on_chat_token)
        self.controller.chat_finished.connect(self._on_chat_finished)
        self.controller.chat_error.connect(self._on_chat_error)
        self.controller.log_message.connect(lambda lvl, msg: self.log_box.appendPlainText(f"[{lvl}] {msg}"))
        self.controller.pending_updated.connect(self._on_pending_updated)

    def _on_start(self) -> None:
        try:
            self.controller.start_core()
            self._refresh_memories()
        except Exception as error:
            QMessageBox.critical(self, "Erro ao iniciar JARVIS", str(error))

    def _on_running_changed(self, running: bool) -> None:
        self.btn_start.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.card_core.set_state("ONLINE" if running else "OFFLINE", "online" if running else "offline")
        self.statusBar().showMessage("Online" if running else "Offline")

    def _on_send(self) -> None:
        text = self.chat_input.text().strip()
        if not text:
            return
        self.chat_input.clear()
        safe_user = html.escape(text)
        self.chat_view.append(f"<div style='margin:6px 0;'><b style='color:#22c55e'>USUÁRIO:</b> {safe_user}</div>")
        self._streaming_active = False
        self.controller.send_message_async(text)

    def _on_chat_token(self, token: str) -> None:
        if not self._streaming_active:
            self.chat_view.append("<b style='color:#38bdf8'>JARVIS:</b> ")
            self._streaming_active = True
        cursor = self.chat_view.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(token)
        self.chat_view.setTextCursor(cursor)

    def _on_chat_finished(self, reply: str) -> None:
        if not self._streaming_active:
            rendered = markdown_to_safe_html(reply)
            self.chat_view.append(f"<div style='margin:6px 0;'><b style='color:#38bdf8'>JARVIS:</b> {rendered}</div>")
        self._streaming_active = False
        self._refresh_memories()

    def _on_chat_error(self, error: str) -> None:
        self._streaming_active = False
        self.chat_view.append(f"<div style='margin:6px 0;'><b style='color:#ef4444'>ERRO:</b> {html.escape(error)}</div>")

    def _on_models_updated(self, models: list[str], active: str) -> None:
        self.set_model.blockSignals(True)
        self.set_model.clear()
        if models:
            self.set_model.addItems(models)
        if active and active not in models:
            self.set_model.addItem(active)
        self.set_model.setCurrentText(active)
        self.set_model.blockSignals(False)

    def _on_pending_updated(self, items: list[dict]) -> None:
        self.pending_list.clear()
        for item in items:
            self.pending_list.addItem(
                f"{item['id']} | {item['tool']} [{item['permission']}] {item['args']} — {item['reason']}"
            )
        self.card_pending.set_state(str(len(items)), "awaiting" if items else "online")

    def _selected_pending_id(self) -> str | None:
        item = self.pending_list.currentItem()
        if item is None:
            return None
        return item.text().split("|", 1)[0].strip()

    def _on_confirm_action(self) -> None:
        req_id = self._selected_pending_id()
        if req_id:
            QMessageBox.information(self, "Ação confirmada", self.controller.confirm_action(req_id))

    def _on_reject_action(self) -> None:
        req_id = self._selected_pending_id()
        if req_id:
            QMessageBox.information(self, "Ação recusada", self.controller.reject_action(req_id))

    def _on_mem_add(self) -> None:
        text = self.mem_input.text().strip()
        if not text:
            return
        self.mem_input.clear()
        msg = self.controller.run_command(f"/lembrar {text}")
        self.log_box.appendPlainText(msg)
        self._refresh_memories()

    def _on_kb_search(self) -> None:
        q = self.kb_search_input.text().strip()
        if not q:
            return
        self.kb_results.setPlainText(self.controller.run_command(f"/conhecimento buscar {q}"))

    def _refresh_memories(self) -> None:
        rows = self.controller.list_memories()
        self.mem_table.setRowCount(len(rows))
        for r, (mid, cat, content) in enumerate(rows):
            self.mem_table.setItem(r, 0, QTableWidgetItem(str(mid)))
            self.mem_table.setItem(r, 1, QTableWidgetItem(cat))
            self.mem_table.setItem(r, 2, QTableWidgetItem(content))

    def _on_apply_settings(self) -> None:
        s = self.controller.settings
        updated = replace(
            s,
            provider=self.set_provider.currentText(),
            ollama_model=self.set_model.currentText().strip() or s.ollama_model,
            ollama_url=self.set_url.text().strip() or s.ollama_url,
            ollama_stream=self.set_stream.isChecked(),
            hardware=self.set_hw.currentText(),
        )
        try:
            self.controller.apply_settings(updated)
            self.log_box.appendPlainText("[INFO] Configurações aplicadas.")
        except Exception as error:
            QMessageBox.warning(self, "Configuração inválida", str(error))

    def _apply_snapshot(self, snap: dict) -> None:
        running = snap["running"]
        self.card_core.set_state("ONLINE" if running else "OFFLINE", "online" if running else "offline")
        if snap["ollama_available"]:
            self.card_ollama.set_state(
                f"ONLINE ({snap['ollama_model']})", "online"
            )
        else:
            self.card_ollama.set_state(
                "OFFLINE" if not running else "UNAVAILABLE",
                "offline" if not running else "error",
            )
        hw_state = snap["hardware_state"]
        self.card_hw.set_state(hw_state.upper(), hw_state)
        self.card_db.set_state(
            snap["db_summary"], "online" if snap["db_ok"] else "offline"
        )
        self.card_voice.set_state(
            "READY" if snap["voice_ready"] else "UNAVAILABLE",
            "online" if snap["voice_ready"] else "unavailable",
        )

        # Hardware table
        devices = snap["devices"]
        self.hw_table.setRowCount(len(devices))
        sensors = []
        for r, dev in enumerate(devices):
            self.hw_table.setItem(r, 0, QTableWidgetItem(dev["name"]))
            self.hw_table.setItem(r, 1, QTableWidgetItem(dev["device_type"]))
            self.hw_table.setItem(r, 2, QTableWidgetItem(dev["state"]))
            self.hw_table.setItem(r, 3, QTableWidgetItem("Sim" if dev["simulated"] else "Não"))
            self.hw_table.setItem(r, 4, QTableWidgetItem(dev["notes"]))
            if dev["device_type"] == "sensor":
                sensors.append(dev)

        # Sensors table
        self.sensor_table.setRowCount(len(sensors))
        for r, dev in enumerate(sensors):
            self.sensor_table.setItem(r, 0, QTableWidgetItem(dev["name"]))
            self.sensor_table.setItem(r, 1, QTableWidgetItem(dev["state"]))
            self.sensor_table.setItem(r, 2, QTableWidgetItem(str(dev["last_reading"] or "Sem leitura")))
            self.sensor_table.setItem(r, 3, QTableWidgetItem(str(dev["last_update"] or "—")))

        # Serial ports
        ports = snap["serial_ports"]
        if ports:
            self.serial_box.setPlainText("\n".join(
                f"{p['device']} — {p['description']} (VID={p['vid']}, ESP32={p['esp32_likely']})"
                for p in ports
            ))
        else:
            self.serial_box.setPlainText("Nenhuma porta serial detectada (ou pyserial não disponível).")

        # Voice
        vb = snap["voice_backends"]
        self.voice_status_label.setText(
            f"Backends locais detectados: faster_whisper={vb['faster_whisper']}, "
            f"whisper={vb['whisper']}, piper={vb['piper']}, "
            f"sounddevice={vb['sounddevice']}, pyaudio={vb['pyaudio']}"
        )

        # Diagnostics + Audit
        self.diag_text.setPlainText(snap["diagnostics_text"])

        # Real inference metrics
        inf = snap.get("inference") or {}
        if inf.get("samples", 0) > 0:
            self.card_latency.set_state(
                f"{inf['last_total_s']}s / {inf['median_s']}s / {inf['p95_s']}s",
                "online",
            )
            ttft_s = f"{inf['last_ttft_s']}s" if inf.get("last_ttft_s") is not None else "n/a"
            tps_s = f"{inf['last_tps']} tok/s" if inf.get("last_tps") is not None else "n/a"
            self.card_tps.set_state(f"{ttft_s} | {tps_s}", "online")
        else:
            self.card_latency.set_state("Sem dados", "unavailable")
            self.card_tps.set_state("Sem dados", "unavailable")

        # Knowledge Engine
        kb = snap.get("knowledge") or {}
        docs = kb.get("documents", 0)
        chunks = kb.get("chunks", 0)
        err_docs = kb.get("error_documents", 0)
        self.card_kb.set_state(
            f"{docs} docs / {chunks} trechos",
            "online" if docs > 0 and err_docs == 0 else ("error" if err_docs > 0 else "unavailable"),
        )
        cats = ", ".join(kb.get("categories") or []) or "nenhuma"
        self.kb_summary_label.setText(
            f"Docs: {docs} (erros: {err_docs}) | Trechos: {chunks} | "
            f"FTS5: {'ativo' if kb.get('fts5_enabled') else 'fallback'} | "
            f"Embeddings: {'sim' if kb.get('embeddings_enabled') else 'não'} | "
            f"Categorias: {cats} | Última indexação: {kb.get('last_indexed_at') or 'nunca'}"
        )

        # Web Intelligence
        wi = snap.get("web_intelligence") or {}
        wi_enabled = bool(wi.get("enabled"))
        wi_provider = wi.get("provider") or "offline"
        wi_cache = wi.get("cache") or {}
        self.web_status_label.setText(
            f"Modo: {'Online' if wi_enabled else 'Offline (local-first)'} | "
            f"Provedor: {wi_provider} | "
            f"Último status: {wi.get('last_status', 'idle')} | "
            f"Cache: {wi_cache.get('entries', 0)} (hits={wi_cache.get('hits', 0)}, misses={wi_cache.get('misses', 0)})"
        )
        cit = wi.get("last_citation")
        if isinstance(cit, dict):
            self.web_citation_label.setText(
                f"Validação de citações: status={cit.get('status')} | "
                f"precisão={cit.get('precision')} | cobertura={cit.get('coverage')} | "
                f"quebradas={cit.get('broken_ids', [])}"
            )
        else:
            self.web_citation_label.setText("Validação de citações: nenhuma fonte citada recentemente")
        wi_rows = wi.get("history") or []
        self.web_history_table.setRowCount(len(wi_rows))
        for i, row in enumerate(wi_rows):
            self.web_history_table.setItem(i, 0, QTableWidgetItem(str(row.get("timestamp", ""))))
            self.web_history_table.setItem(i, 1, QTableWidgetItem(str(row.get("query", ""))))
            self.web_history_table.setItem(i, 2, QTableWidgetItem(str(row.get("status", ""))))
            self.web_history_table.setItem(i, 3, QTableWidgetItem(str(row.get("sources", 0))))
            self.web_history_table.setItem(i, 4, QTableWidgetItem(str(row.get("latency_s", 0.0))))

        # Benchmark summary
        bench = snap.get("benchmark")
        if bench and isinstance(bench.get("summaries"), dict):
            meta = bench.get("metadata") or {}
            lines = [
                f"Label: {meta.get('label', '?')} | Data: {meta.get('timestamp', '?')}",
                f"Dataset: v{meta.get('dataset_version', '?')} | RAG: {meta.get('use_rag')} | Router: {meta.get('use_router')}",
                f"Ollama: {meta.get('ollama_version', '?')} | Commit: {meta.get('git_commit', '?')}",
                "",
            ]
            for model_name, s in bench["summaries"].items():
                lines.append(
                    f"Modelo: {model_name}\n"
                    f"  Accuracy: {s.get('accuracy')} (dev={s.get('dev_accuracy')}, val={s.get('val_accuracy')})\n"
                    f"  Hallucination rate: {s.get('hallucination_rate')} | Retrieval recall: {s.get('retrieval_recall')}\n"
                    f"  Warm mediana: {s.get('warm_latency_median_s')}s | p95: {s.get('warm_latency_p95_s')}s\n"
                    f"  TTFT mediana: {s.get('ttft_median_s')}s | tok/s mediana: {s.get('tokens_per_sec_median')}\n"
                )
            self.bench_text.setPlainText("\n".join(lines))
        else:
            self.bench_text.setPlainText("Nenhum resultado de benchmark salvo ainda.")
        audit = snap["audit_rows"]
        self.audit_table.setRowCount(len(audit))
        for r, row in enumerate(audit):
            self.audit_table.setItem(r, 0, QTableWidgetItem(str(row["timestamp"])))
            self.audit_table.setItem(r, 1, QTableWidgetItem(str(row["name"])))
            self.audit_table.setItem(r, 2, QTableWidgetItem(str(row["origin"])))
            self.audit_table.setItem(r, 3, QTableWidgetItem(str(row["permission"])))
            self.audit_table.setItem(r, 4, QTableWidgetItem(str(row["status"])))
            self.audit_table.setItem(r, 5, QTableWidgetItem(str(row["duration_ms"])))

    def closeEvent(self, event) -> None:
        self._status_timer.stop()
        self.controller.stop_core()
        super().closeEvent(event)
