
"""Orquestra IA, conversa, memória e comandos. Não depende do terminal."""

from datetime import datetime
import json
import logging
import math
import re
import sqlite3
import statistics
import threading
import unicodedata
import uuid
from collections.abc import Callable

from config import BASE_DIR, Settings
from core.ai_engine import AICancelledError, AIError, AIProvider, TokenCallback
from core.conversation import Conversation
from core.deterministic import try_deterministic_answer
from core.knowledge import LocalKnowledgeBase
from core.memory_analyzer import MemoryAnalyzer
from core.model_manager import ModelManager
from core.presentation import classify_presentation
from core.system_prompt import build_system_prompt
from memory.memory_manager import MemoryManager
from memory.memory_suggestions import MemorySuggestions
from tools.hardware_actions import HardwareCommands
from web_intelligence.citations import associate_and_cite
from web_intelligence.orchestrator import ResearchOrchestrator, classify_route
from web_intelligence.search import create_search_provider
from web_intelligence.verification import EvidenceItem


MAX_MEMORY_CHARS = 1000

# Estimativa conservadora de caracteres por token, para caber no num_ctx.
CHARS_PER_TOKEN = 3
# Margem para overhead de template de chat/mensagens do Ollama.
PROMPT_OVERHEAD_TOKENS = 128

# Caracteres de controle (inclui ESC), exceto tab e quebra de linha.
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

# Bloqueia possíveis dados sensíveis ou credenciais em sugestões.
SENSITIVE_PATTERNS = [
    r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b",  # CPF
    r"\b(?:\d[ -]*?){13,19}\b",  # número parecido com cartão
    r"\bsk-ant-[a-z0-9_-]{8,}\b",  # chave Anthropic
    r"\bsk-[a-z0-9_-]{16,}\b",  # chave estilo OpenAI/API
    r"\bghp_[a-z0-9]{20,}\b",  # token GitHub
    r"\bbearer\s+[a-z0-9._-]{10,}",
    r"begin\s+[a-z ]*private key",
    r"\b(?:senha|password|api[\_ -]?key|token|secret)\b",
    r"\b(?:rua|avenida|av\.|logradouro|cep)\b",
    r"\b(?:tenho|sofro de|fui diagnosticado com)\b.{0,40}\b(?:doenca|transtorno|depressao|ansiedade)\b",
]

# Credenciais óbvias que não devem ser gravadas nem via /lembrar.
CREDENTIAL_PATTERNS = [
    r"\bsk-ant-[a-z0-9_-]{8,}\b",
    r"\bsk-[a-z0-9_-]{16,}\b",
    r"\bghp_[a-z0-9]{20,}\b",
    r"begin\s+[a-z ]*private key",
]


def _valid_utf8(text: str) -> str:
    return text.encode("utf-8", "replace").decode("utf-8")


def _normalize_ascii(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.lower())
    return "".join(
        char for char in normalized
        if not unicodedata.combining(char)
    )


def _contains_sensitive_data(text: str) -> bool:
    normalized = _normalize_ascii(text)
    return any(
        re.search(pattern, normalized, re.IGNORECASE)
        for pattern in SENSITIVE_PATTERNS
    )


def _contains_obvious_credential(text: str) -> bool:
    normalized = _normalize_ascii(text)
    return any(
        re.search(pattern, normalized, re.IGNORECASE)
        for pattern in CREDENTIAL_PATTERNS
    )


class Assistant:
    def __init__(
        self,
        settings: Settings,
        provider: AIProvider,
        memory: MemoryManager,
        logger: logging.Logger,
        hardware=None,
        model_manager: ModelManager | None = None,
    ):
        self.provider = provider
        self.memory = memory
        self.logger = logger
        self.conversation = Conversation(settings.history_limit)
        self.should_exit = False
        self.hardware = hardware
        self._settings = settings
        self._lock = threading.RLock()
        self._model_manager = model_manager or (
            ModelManager.from_settings(settings)
            if settings.provider == "ollama"
            else None
        )

        # Recupera a sessão ativa, inclusive quando ainda está vazia.
        session_id, messages = memory.load_latest_conversation(
            max(settings.history_limit // 2, 1) * 2  # sempre pares
        )

        if session_id is not None:
            self.conversation.restore(session_id, messages)

            if messages:
                self.logger.info(
                    "Histórico recuperado: %s mensagens.",
                    len(messages),
                )
            else:
                self.logger.info("Nova sessão ativa recuperada, sem histórico.")
        else:
            self.logger.info("Nenhuma sessão anterior encontrada.")

        self.memory_analyzer = MemoryAnalyzer()
        self.memory_suggestions = MemorySuggestions(memory)
        self.knowledge = LocalKnowledgeBase(BASE_DIR)
        self.research = ResearchOrchestrator(
            create_search_provider(settings),
            max_search_results=settings.web_max_results,
            timeout_s=settings.web_timeout,
        )
        self.last_context_breakdown: dict | None = None
        self.last_citation_report: dict | None = None
        self._hardware_commands = HardwareCommands(hardware)

        self._commands: dict[str, tuple[Callable[[str], str], str]] = {
            "/ajuda": (self._help, "lista os comandos"),
            "/status": (self._status, "resumo de saúde do sistema"),
            "/modelos": (self._models, "verifica o Ollama e modelos instalados"),
            "/diagnostico": (self._diagnostics, "diagnóstico técnico detalhado"),
            "/ferramentas": (self._tools, "lista ações registradas e permissões"),
            "/lembrar": (self._remember, "<texto> guarda uma informação"),
            "/memorias": (self._list_memories, "mostra o que está guardado"),
            "/memoria": (self._memory_command, "buscar <termo> | exportar | backup"),
            "/conhecimento": (self._knowledge_command, "status | listar | buscar <termo> | categorias | reindexar | remover <nome> confirmar"),
            "/pesquisa": (self._research_command, "status | historico"),
            "/esquecer": (self._forget, "<número> apaga uma memória"),
            "/pendente": (self._pending, "mostra a sugestão de memória"),
            "/confirmar": (self._confirm, "salva a sugestão pendente"),
            "/cancelar": (self._cancel, "descarta a sugestão pendente"),
            **self._hardware_commands.commands(),
            "/limpar": (self._clear, "reinicia o contexto da conversa"),
            "/sair": (self._exit, "encerra (ou apenas: sair)"),
        }

    def ask(
        self,
        user_text: str,
        on_token: TokenCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> str:
        user_text = _valid_utf8(user_text)

        with self._lock:
            # Tarefas determinísticas (aritmética segura via AST, data/hora local)
            # não devem depender de chute do modelo.
            det = try_deterministic_answer(user_text)
            if det is not None:
                tool_name, reply = det
                self.logger.info("Roteamento determinístico: %s", tool_name)
                try:
                    self.memory.save_exchange(
                        self.conversation.session_id,
                        user_text,
                        reply,
                    )
                except sqlite3.Error:
                    self.logger.exception("Não foi possível salvar o histórico")
                    return reply + "\n\n(aviso: esta troca não foi salva no histórico)"
                self.conversation.add_exchange(user_text, reply)
                if on_token is not None:
                    on_token(reply)
                return reply

            presentation = classify_presentation(user_text)
            memories = self.memory.facts_for_prompt(user_text)
            # Evita poluir saudações simples com trechos RAG irrelevantes.
            knowledge_hits = (
                []
                if presentation.kind == "conversational" and len(user_text.split()) <= 3
                else self.knowledge.search_hits(user_text)
            )
            knowledge_texts = [h.format_for_prompt() for h in knowledge_hits]
            evidence_items: list[EvidenceItem] = [
                EvidenceItem(
                    source_id=idx,
                    title=f"{h.source} > {h.heading}",
                    url=h.source,
                    domain="local",
                    content=h.content,
                    source_type="local",
                    source_category=h.category,
                    is_primary=True,
                )
                for idx, h in enumerate(knowledge_hits, 1)
            ]
            route = classify_route(user_text, web_enabled=self.research.web_enabled)
            if route in {"live_web", "hybrid"}:
                web_report = self.research.research(
                    user_text,
                    language=self._settings.web_language,
                    cancel_event=cancel_event,
                )
                if web_report.status == "ok" and web_report.evidence is not None:
                    base_id = len(evidence_items) + 1
                    for offset, witem in enumerate(web_report.evidence.items):
                        remapped = EvidenceItem(
                            source_id=base_id + offset,
                            title=witem.title,
                            url=witem.url,
                            domain=witem.domain,
                            content=witem.content,
                            source_type="web",
                            source_category=witem.source_category,
                            is_primary=witem.is_primary,
                            published_at=witem.published_at,
                            retrieved_at=witem.retrieved_at,
                            content_hash=witem.content_hash,
                            risk_level=witem.risk_level,
                        )
                        evidence_items.append(remapped)
                        knowledge_texts.append(f"[{remapped.title}] {remapped.content}")

            system = build_system_prompt(
                memories,
                capabilities=(
                    self.hardware.capabilities() if self.hardware else None
                ),
                provider_name=self.provider.name,
                knowledge=knowledge_texts,
                presentation_hint=presentation.prompt_hint,
            )
            messages = self.conversation.context_with(
                user_text, self._history_budget(system)
            )
            history_chars = sum(len(m["content"]) for m in messages[:-1])
            self.last_context_breakdown = {
                "route": route,
                "system_chars": len(system),
                "memory_items": len(memories),
                "memory_chars": sum(len(x) for x in memories),
                "knowledge_items": len(knowledge_texts),
                "knowledge_chars": sum(len(x) for x in knowledge_texts),
                "history_chars": history_chars,
                "question_chars": len(user_text),
                "num_ctx": self._settings.ollama_num_ctx if self._settings.provider == "ollama" else None,
            }

            try:
                if on_token is not None or cancel_event is not None:
                    reply = self.provider.generate_stream(
                        system,
                        messages,
                        on_token=on_token,
                        cancel_event=cancel_event,
                    )
                else:
                    reply = self.provider.generate(system, messages)
            except AICancelledError:
                self.logger.info("Geração cancelada pelo usuário.")
                raise
            except AIError as error:
                cause = error.__cause__
                self.logger.error(
                    "Falha na IA: causa=%s request_id=%s",
                    type(cause).__name__,
                    getattr(cause, "request_id", None),
                )
                raise

            reply = CONTROL_CHARS.sub("", _valid_utf8(reply))
            if evidence_items:
                cit_result = associate_and_cite(reply, evidence_items)
                reply = cit_result.answer
                cit_report = cit_result.validation
                self.last_citation_report = {
                    "status": cit_report.status,
                    "precision": cit_report.citation_precision,
                    "coverage": cit_report.citation_coverage,
                    "valid_ids": list(cit_report.valid_ids),
                    "broken_ids": list(cit_report.broken_ids),
                    "unsupported_claims": len(cit_result.unsupported_claims),
                }
            else:
                self.last_citation_report = None

            # Primeiro o banco, depois a RAM: assim os dois nunca divergem.
            try:
                self.memory.save_exchange(
                    self.conversation.session_id,
                    user_text,
                    reply,
                )
            except sqlite3.Error:
                self.logger.exception("Não foi possível salvar o histórico")
                return reply + "\n\n(aviso: esta troca não foi salva no histórico)"

            self.conversation.add_exchange(user_text, reply)

            # O aviso de sugestão é só para a tela; não entra no histórico.
            return reply + self._suggest_memory(user_text)

    def _history_budget(self, system: str) -> int | None:
        if self._settings.provider != "ollama":
            return None
        tokens = (
            self._settings.ollama_num_ctx
            - self._settings.ollama_num_predict
            - PROMPT_OVERHEAD_TOKENS
        )
        return max(tokens * CHARS_PER_TOKEN - len(system), 0)

    def _suggest_memory(self, user_text: str) -> str:
        """Propõe (sem salvar) uma memória e devolve o aviso para o usuário."""
        suggestion = self.memory_analyzer.analyze(user_text)

        if suggestion is None:
            return ""

        category, content = suggestion

        if _contains_sensitive_data(content):
            return ""

        if not self.memory_suggestions.suggest(content, category):
            return ""

        return (
            "\n\nPosso guardar esta informação na memória?\n"
            "Use /confirmar para salvar ou /cancelar para descartar."
        )

    def is_command(self, text: str) -> bool:
        return text.startswith("/") or text.lower() in {"sair", "exit"}

    def run_command(self, text: str) -> str:
        parts = _valid_utf8(text).split(maxsplit=1) or [""]

        argument = parts[1].strip() if len(parts) > 1 else ""

        # Aceita comandos com ou sem acentos.
        name = _normalize_ascii(parts[0])

        if name in {"sair", "exit"}:
            name = "/sair"

        if name not in self._commands:
            return "Comando desconhecido. Digite /ajuda."

        try:
            with self._lock:
                return self._commands[name][0](argument)
        except sqlite3.Error:
            self.logger.exception("Erro no banco de dados")
            return "Não consegui acessar o banco de dados. Veja data/jarvis.log."

    def _help(self, _: str) -> str:
        return "Comandos:\n" + "\n".join(
            f"  {name} - {info}"
            for name, (_, info) in self._commands.items()
        )

    def system_status(self) -> dict:
        """Coleta apenas fatos verificados do estado atual do sistema."""
        db_health = self.memory.health()
        hw_state = None
        if self.hardware is not None and hasattr(self.hardware, "status"):
            hw_state = self.hardware.status()
        ollama_status = None
        if self._model_manager is not None:
            ollama_status = self._model_manager.check_readiness(
                self._settings.ollama_model
            )
        return {
            "provider": self.provider.name,
            "provider_mode": self._settings.provider,
            "ollama": ollama_status,
            "database": db_health,
            "hardware_mode": self._settings.hardware,
            "hardware": hw_state,
            "context_messages": len(self.conversation),
            "streaming_enabled": bool(
                self._settings.ollama_stream
                and self.provider.capabilities.streaming
            ),
        }

    def _status(self, _: str) -> str:
        snap = self.system_status()
        lines = [
            "JARVIS — ESTADO DO SISTEMA",
            f"Aplicação: Operacional (sessão com {snap['context_messages']} mensagens em RAM)",
            f"Provedor de IA: {snap['provider']}",
        ]
        ollama = snap["ollama"]
        if ollama is not None:
            if not ollama.available:
                lines.append(f"Ollama: Indisponível ({ollama.error})")
            elif ollama.model_installed is False:
                lines.append(
                    f"Ollama: Online (v{ollama.version or '?'}), "
                    f"mas modelo '{ollama.active_model}' não encontrado"
                )
            else:
                lines.append(
                    f"Ollama: Online (v{ollama.version or '?'}, {ollama.latency_ms} ms) — "
                    f"modelo pronto"
                )
        db = snap["database"]
        db_label = "Íntegro" if db["ok"] else f"Alerta ({db['integrity']})"
        lines.append(
            f"Banco de dados: {db_label} "
            f"(esquema v{db['schema_version']}, {db['memories_count']} memórias, "
            f"{db['messages_count']} mensagens)"
        )
        hw = snap["hardware"]
        if hw is None:
            lines.append(f"Hardware Bridge: Desativado (modo {snap['hardware_mode']})")
            lines.append("ESP32: Não conectada")
        else:
            lines.append(f"Hardware Bridge: Ativo ({hw.transport})")
            lines.append(
                f"ESP32: {'Conectada' if hw.connected else 'Não conectada'} ({hw.state})"
            )
            lines.append(f"Firmware: {hw.firmware or 'Desconhecido'}")
            lines.append(
                f"Módulos detectados: {', '.join(hw.declared_modules) or 'Nenhum'}"
            )
        return "\n".join(lines)

    def _models(self, _: str) -> str:
        if self._model_manager is None:
            return (
                f"Provedor ativo: {self.provider.name}. "
                "A listagem de modelos locais está disponível apenas com JARVIS_PROVIDER=ollama."
            )
        status = self._model_manager.check_readiness(self._settings.ollama_model)
        if not status.available:
            return f"Ollama indisponível em {status.base_url}: {status.error}"
        lines = [
            f"Ollama v{status.version or '?'} ({status.base_url}, {status.latency_ms} ms)",
            f"Modelo configurado: {self._settings.ollama_model} "
            f"({'instalado' if status.model_installed else 'NÃO instalado'})",
        ]
        if status.installed_models:
            lines.append("Modelos instalados:")
            for model in status.installed_models:
                size_gb = model.size_bytes / (1024 ** 3) if model.size_bytes else 0.0
                extra = " ".join(
                    part for part in (model.parameter_size, model.quantization) if part
                )
                suffix = f" ({extra}, {size_gb:.2f} GB)" if size_gb else ""
                lines.append(f"  - {model.name}{suffix}")
        else:
            lines.append("Nenhum modelo instalado no Ollama.")
        if status.error:
            lines.append(f"Aviso: {status.error}")
        return "\n".join(lines)

    def _diagnostics(self, _: str) -> str:
        caps = self.provider.capabilities
        db = self.memory.health()
        ctx = self.conversation.last_context_report
        lines = [
            "DIAGNÓSTICO TÉCNICO",
            f"Provedor: {self.provider.name}",
            f"Capacidades do provedor: streaming={caps.streaming}, "
            f"structured_output={caps.structured_output}, "
            f"tool_calling={caps.tool_calling}, "
            f"context_window={caps.context_window}",
            f"Contexto Ollama: num_ctx={self._settings.ollama_num_ctx}, "
            f"num_predict={self._settings.ollama_num_predict}, "
            f"stream_ativo={self._settings.ollama_stream}",
            f"Timeout IA: {self._settings.timeout} s | Limite histórico: {self._settings.history_limit}",
        ]
        if ctx is not None:
            lines.append(
                f"Última montagem de contexto: {ctx.messages_included} msgs, "
                f"{ctx.chars_used} chars (descartadas: {ctx.messages_dropped})"
            )
        lines.append(
            f"SQLite: ok={db['ok']}, v{db['schema_version']}, "
            f"memórias={db['memories_count']}, mensagens={db['messages_count']}, "
            f"sessões={db['sessions_count']}, tamanho={db['size_bytes']} B"
        )
        lines.append(
            f"Hardware: modo={self._settings.hardware}, timeout={self._settings.hardware_timeout} s"
        )
        if self.hardware is not None and hasattr(self.hardware, "status"):
            hw = self.hardware.status()
            lines.append(
                f"ESP32: connected={hw.connected}, state={hw.state}, "
                f"firmware={hw.firmware or '?'}, reconexões={hw.reconnect_attempts}"
            )
        audit = self._hardware_commands.registry.audit_log(5)
        lines.append(f"Últimos registros de ações: {len(audit)}")
        return "\n".join(lines)

    def _tools(self, _: str) -> str:
        actions = self._hardware_commands.registry.list_actions()
        lines = [
            "Ferramentas registradas (execução pela IA permanece bloqueada sem confirmação):"
        ]
        for action in actions:
            params = ", ".join(f"{k}:{t.__name__}" for k, t in action.params.items()) or "nenhum"
            lines.append(
                f"  - {action.name} [{action.permission.value}] ({params})"
                + (f" — {action.description}" if action.description else "")
            )
        return "\n".join(lines)

    def _memory_command(self, argument: str) -> str:
        parts = argument.split(maxsplit=1)
        if not parts:
            return "Uso: /memoria buscar <termo> | exportar | backup"
        sub = _normalize_ascii(parts[0])
        rest = parts[1].strip() if len(parts) > 1 else ""
        if sub == "buscar":
            if not rest:
                return "Uso: /memoria buscar <termo>"
            matches = self.memory.search(rest)
            if not matches:
                return "Nenhuma memória correspondente encontrada."
            return "Resultados:\n" + "\n".join(
                f"  {mid}. [{cat}] {content}" for mid, cat, content in matches
            )
        if sub == "exportar":
            records = self.memory.export_records()
            if not records:
                return "Nenhuma memória para exportar."
            export_path = self._settings.data_dir / f"memorias_{datetime.now():%Y%m%d_%H%M%S}.json"
            export_path.parent.mkdir(parents=True, exist_ok=True)
            export_path.write_text(
                json.dumps(records, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            return f"{len(records)} memória(s) exportada(s) para {export_path}."
        if sub == "backup":
            backup_path = self._settings.data_dir / f"jarvis_backup_{datetime.now():%Y%m%d_%H%M%S}.db"
            self.memory.backup(backup_path)
            return f"Backup do banco salvo em {backup_path}."
        return "Uso: /memoria buscar <termo> | exportar | backup"

    def inference_summary(self) -> dict:
        """Resume métricas reais de inferência do provedor (sem inventar números)."""
        history = list(getattr(self.provider, "metrics_history", ()))
        last = getattr(self.provider, "last_metrics", None)
        if not history:
            return {
                "samples": 0,
                "last_total_s": None,
                "median_s": None,
                "p95_s": None,
                "last_ttft_s": None,
                "last_tps": None,
            }
        totals = sorted(m.total_s for m in history)
        k = (len(totals) - 1) * 0.95
        lo, hi = math.floor(k), math.ceil(k)
        p95 = totals[int(k)] if lo == hi else totals[lo] + (totals[hi] - totals[lo]) * (k - lo)
        return {
            "samples": len(totals),
            "last_total_s": last.total_s if last else totals[-1],
            "median_s": round(statistics.median(totals), 3),
            "p95_s": round(p95, 3),
            "last_ttft_s": last.ttft_s if last else None,
            "last_tps": last.tokens_per_sec if last else None,
        }

    def _research_command(self, argument: str) -> str:
        sub = _normalize_ascii(argument.split(maxsplit=1)[0]) if argument else "status"
        if sub == "historico":
            items = self.research.history()
            if not items:
                return "Nenhuma pesquisa web realizada nesta sessão."
            return "Histórico de pesquisas:\n" + "\n".join(
                f"  - [{r.status}] {r.query} ({r.provider}, {r.extracted_count} pág., {r.latency_s}s)"
                for r in items[:10]
            )
        st = self.research.status()
        cache = st["cache"]
        return (
            "Web Intelligence (Project A.R.I.A.)\n"
            f"  Modo online: {'ativo' if st['enabled'] else 'desativado (local-first)'}\n"
            f"  Provedor: {st['provider']}\n"
            f"  Cache: {cache['entries']} entradas (hits={cache['hits']}, misses={cache['misses']})\n"
            f"  Pesquisas nesta sessão: {st['history_count']}\n"
            f"  Último status: {st['last_status']}"
        )

    def _knowledge_command(self, argument: str) -> str:
        parts = argument.split(maxsplit=1)
        sub = _normalize_ascii(parts[0]) if parts else "status"
        rest = parts[1].strip() if len(parts) > 1 else ""
        if sub == "status":
            st = self.knowledge.status()
            return (
                f"Base de Conhecimento (Knowledge Engine)\n"
                f"  Documentos indexados: {st['documents']} (erros: {st['error_documents']})\n"
                f"  Trechos (chunks): {st['chunks']}\n"
                f"  Categorias: {', '.join(st['categories']) or 'nenhuma'}\n"
                f"  Busca FTS5/BM25: {'ativa' if st['fts5_enabled'] else 'fallback lexical'}\n"
                f"  Embeddings: {'ativos' if st['embeddings_enabled'] else 'desativados'}\n"
                f"  Última indexação: {st['last_indexed_at'] or 'nunca'}"
            )
        if sub == "categorias":
            return "Categorias disponíveis: " + ", ".join(self.knowledge.categories())
        if sub == "listar":
            docs = self.knowledge.list_documents()
            if not docs:
                return "Nenhum documento indexado."
            return "Documentos indexados:\n" + "\n".join(
                f"  - {d['source']} [{d['category']}] v{d['version']} ({d['chunks']} trechos, {d['status']})"
                for d in docs
            )
        if sub == "buscar":
            if not rest:
                return "Uso: /conhecimento buscar <termo>"
            hits = self.knowledge.search_hits(rest)
            if not hits:
                return "Nenhuma evidência suficiente encontrada na base."
            return "Trechos encontrados:\n" + "\n".join(
                f"  - ({h.score}) {h.format_for_prompt()}" for h in hits
            )
        if sub == "reindexar":
            stats = self.knowledge.reindex()
            return (
                f"Reindexação incremental concluída: +{stats.added} novos, "
                f"~{stats.updated} atualizados, ={stats.unchanged} inalterados, "
                f"-{stats.removed} removidos, {stats.duplicates_skipped} duplicados, "
                f"{stats.errors} erros."
            )
        if sub == "remover":
            tokens = rest.rsplit(maxsplit=1)
            if len(tokens) != 2 or _normalize_ascii(tokens[1]) != "confirmar":
                return "Remoção exige confirmação: /conhecimento remover <arquivo> confirmar"
            ok = self.knowledge.remove_document(tokens[0])
            return "Documento removido da base." if ok else "Documento não encontrado."
        return "Uso: /conhecimento status | listar | buscar <termo> | categorias | reindexar | remover <nome> confirmar"

    def _remember(self, text: str) -> str:
        if not text:
            return "Uso: /lembrar <informação>"

        if len(text) > MAX_MEMORY_CHARS:
            return (
                f"Texto longo demais "
                f"(máximo de {MAX_MEMORY_CHARS} caracteres)."
            )

        if _contains_obvious_credential(text):
            return (
                "Recusado: o texto parece conter uma chave de API, token ou chave privada. "
                "Não salve credenciais na memória."
            )

        existing = self.memory.find(text)

        if existing is not None:
            return f"Isso já está na memória número {existing}."

        return f"Guardado na memória número {self.memory.remember(text)}."

    def _list_memories(self, _: str) -> str:
        items = self.memory.list_memories()

        if not items:
            return "Nenhuma memória guardada."

        result = "Memórias:\n" + "\n".join(
            f"  {i}. {content}"
            for i, content in items
        )

        if len(items) > self.memory.prompt_limit:
            result += (
                f"\nAtenção: só as {self.memory.prompt_limit} "
                "mais recentes vão para a IA."
            )

        return result

    def _pending(self, _: str) -> str:
        suggestion = self.memory_suggestions.pending()

        if suggestion is None:
            return "Não existe nenhuma sugestão pendente."

        return (
            "Sugestão aguardando confirmação:\n"
            f"Categoria: {suggestion.category}\n"
            f"Informação: {suggestion.content}\n\n"
            "Use /confirmar ou /cancelar."
        )

    def _confirm(self, _: str) -> str:
        memory_id = self.memory_suggestions.confirm()

        if memory_id is None:
            return "Não existe nenhuma sugestão para confirmar."

        return f"Informação guardada na memória número {memory_id}."

    def _cancel(self, _: str) -> str:
        if not self.memory_suggestions.cancel():
            return "Não existe nenhuma sugestão para cancelar."

        return "Sugestão descartada. Nenhuma memória foi salva."

    def _forget(self, argument: str) -> str:
        if not argument.isdecimal() or len(argument) > 18:
            return "Uso: /esquecer <número>"

        memory_id = int(argument)
        new_session_id = uuid.uuid4().hex

        if not self.memory.forget_and_activate_session(memory_id, new_session_id):
            return "Não encontrei essa memória."

        self.conversation.clear(new_session_id)

        return (
            "Memória apagada e contexto reiniciado. "
            "Menções em conversas antigas continuam no histórico salvo."
        )

    def _clear(self, _: str) -> str:
        self._new_session()

        return "Contexto reiniciado. O histórico salvo no banco não foi apagado."

    def _new_session(self) -> None:
        session_id = uuid.uuid4().hex
        self.memory.activate_session(session_id)
        self.conversation.clear(session_id)

    def _exit(self, _: str) -> str:
        self.should_exit = True
        return "Desligando a sessão."
