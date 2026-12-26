
"""Orquestra IA, conversa, memória e comandos. Não depende do terminal."""

import logging
import re
import sqlite3
import threading
import unicodedata
from collections.abc import Callable

from config import Settings
from core.ai_engine import AIError, AIProvider
from core.conversation import Conversation
from core.memory_analyzer import MemoryAnalyzer
from core.system_prompt import build_system_prompt
from memory.memory_manager import MemoryManager
from memory.memory_suggestions import MemorySuggestions


MAX_MEMORY_CHARS = 1000

# Caracteres de controle (inclui ESC), exceto tab e quebra de linha.
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")

# Bloqueia possíveis dados sensíveis ou credenciais.
SENSITIVE_PATTERNS = [
    r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b",  # CPF
    r"\b(?:senha|password|api[_ -]?key|token|secret)\b",
    r"\b(?:rua|avenida|av\.|logradouro|cep)\b",
    r"\b(?:tenho|sofro de|fui diagnosticado com)\b.{0,40}\b(?:doenca|transtorno|depressao|ansiedade)\b",
]


def _valid_utf8(text: str) -> str:
    return text.encode("utf-8", "replace").decode("utf-8")


def _contains_sensitive_data(text: str) -> bool:
    normalized = unicodedata.normalize("NFKD", text.lower())
    normalized = "".join(
        char for char in normalized
        if not unicodedata.combining(char)
    )

    return any(
        re.search(pattern, normalized, re.IGNORECASE)
        for pattern in SENSITIVE_PATTERNS
    )


class Assistant:
    def __init__(
        self,
        settings: Settings,
        provider: AIProvider,
        memory: MemoryManager,
        logger: logging.Logger,
    ):
        self.provider = provider
        self.memory = memory
        self.logger = logger
        self.conversation = Conversation(settings.history_limit)

        # Recupera a conversa mais recente do banco de dados.
        session_id, messages = memory.load_latest_conversation(
            settings.history_limit
        )

        if session_id is not None and messages:
            self.conversation.restore(session_id, messages)

            self.logger.info(
                "Histórico recuperado: %s mensagens.",
                len(messages),
            )
        else:
            self.logger.info("Nenhum histórico anterior encontrado.")

        self.should_exit = False


        self._lock = threading.RLock()

        self.memory_analyzer = MemoryAnalyzer()
        self.memory_suggestions = MemorySuggestions(memory)

        self._commands: dict[str, tuple[Callable[[str], str], str]] = {
            "/ajuda": (self._help, "lista os comandos"),
            "/lembrar": (self._remember, "<texto> guarda uma informação"),
            "/memorias": (self._list_memories, "mostra o que está guardado"),
            "/esquecer": (self._forget, "<número> apaga uma memória"),
            "/pendente": (self._pending, "mostra a sugestão de memória"),
            "/confirmar": (self._confirm, "salva a sugestão pendente"),
            "/cancelar": (self._cancel, "descarta a sugestão pendente"),
            "/limpar": (self._clear, "reinicia o contexto da conversa"),
            "/sair": (self._exit, "encerra (ou apenas: sair)"),
        }

    def ask(self, user_text: str) -> str:
        user_text = _valid_utf8(user_text)

        with self._lock:
            messages = self.conversation.context_with(user_text)
            system = build_system_prompt(
                self.memory.facts_for_prompt(user_text)
            )

            try:
                reply = self.provider.generate(system, messages)
            except AIError as error:
                cause = error.__cause__
                self.logger.error(
                    "Falha na IA: causa=%s request_id=%s",
                    type(cause).__name__,
                    getattr(cause, "request_id", None),
                )
                raise

            reply = CONTROL_CHARS.sub("", _valid_utf8(reply))

            # Analisa a mensagem do usuário sem salvar automaticamente.
            suggestion = self.memory_analyzer.analyze(user_text)

            if suggestion is not None:
                category, content = suggestion

                if (
                    not _contains_sensitive_data(content)
                    and self.memory_suggestions.suggest(content, category)
                ):
                    reply += (
                        "\n\nPosso guardar esta informação na memória?\n"
                        "Use /confirmar para salvar ou /cancelar para descartar."
                    )

            self.conversation.add_exchange(user_text, reply)

            try:
                self.memory.save_exchange(
                    self.conversation.session_id,
                    user_text,
                    reply,
                )
            except sqlite3.Error:
                self.logger.exception(
                    "Não foi possível salvar o histórico"
                )
                return (
                    reply
                    + "\n\n(aviso: esta troca não foi salva no histórico)"
                )

            return reply

    def is_command(self, text: str) -> bool:
        return text.startswith("/") or text.lower() in {"sair", "exit"}

    def run_command(self, text: str) -> str:
        parts = _valid_utf8(text).split(maxsplit=1) or [""]

        argument = parts[1].strip() if len(parts) > 1 else ""

        # Aceita comandos com ou sem acentos.
        name = unicodedata.normalize("NFKD", parts[0].lower())
        name = "".join(
            char for char in name
            if not unicodedata.combining(char)
        )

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
            for name, (__, info) in self._commands.items()
        )

    def _remember(self, text: str) -> str:
        if not text:
            return "Uso: /lembrar <informação>"

        if len(text) > MAX_MEMORY_CHARS:
            return (
                f"Texto longo demais "
                f"(máximo de {MAX_MEMORY_CHARS} caracteres)."
            )

        for memory_id, content in self.memory.list_memories():
            if content == text:
                return f"Isso já está na memória número {memory_id}."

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

        if not self.memory.forget(int(argument)):
            return "Não encontrei essa memória."

        self.conversation.clear()

        return (
            "Memória apagada e contexto reiniciado. "
            "Menções em conversas antigas continuam no histórico salvo."
        )

    def _clear(self, _: str) -> str:
        self.conversation.clear()
        return "Contexto reiniciado. O histórico salvo no banco não foi apagado."

    def _exit(self, _: str) -> str:
        self.should_exit = True
        return "Desligando a sessão."
