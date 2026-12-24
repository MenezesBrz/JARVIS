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
from core.system_prompt import build_system_prompt
from memory.memory_manager import MemoryManager


MAX_MEMORY_CHARS = 1000
# Caracteres de controle (inclui ESC), exceto tab e quebra de linha.
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def _valid_utf8(text: str) -> str:
    return text.encode("utf-8", "replace").decode("utf-8")


class Assistant:
    def __init__(self, settings: Settings, provider: AIProvider,
                 memory: MemoryManager, logger: logging.Logger):
        self.provider = provider
        self.memory = memory
        self.logger = logger
        self.conversation = Conversation(settings.history_limit)
        self.should_exit = False
        self._lock = threading.RLock()  # voz e sensores poderão chamar de outras threads
        # Comando novo = um método e uma linha aqui.
        self._commands: dict[str, tuple[Callable[[str], str], str]] = {
            "/ajuda": (self._help, "lista os comandos"),
            "/lembrar": (self._remember, "<texto> guarda uma informação"),
            "/memorias": (self._list_memories, "mostra o que está guardado"),
            "/esquecer": (self._forget, "<número> apaga uma memória"),
            "/limpar": (self._clear, "reinicia o contexto da conversa"),
            "/sair": (self._exit, "encerra (ou apenas: sair)"),
        }

    def ask(self, user_text: str) -> str:
        user_text = _valid_utf8(user_text)
        with self._lock:
            messages = self.conversation.context_with(user_text)
            system = build_system_prompt(self.memory.facts_for_prompt())
            try:
                reply = self.provider.generate(system, messages)
            except AIError as error:
                cause = error.__cause__
                # Registra o tipo e o ID da requisição, sem o conteúdo da conversa.
                self.logger.error("Falha na IA: causa=%s request_id=%s",
                                  type(cause).__name__, getattr(cause, "request_id", None))
                raise
            reply = CONTROL_CHARS.sub("", _valid_utf8(reply))
            self.conversation.add_exchange(user_text, reply)
            try:
                self.memory.save_exchange(self.conversation.session_id, user_text, reply)
            except sqlite3.Error:
                self.logger.exception("Não foi possível salvar o histórico")
                return reply + "\n\n*(aviso: esta troca não foi salva no histórico)*"
            return reply

    def is_command(self, text: str) -> bool:
        return text.startswith("/") or text.lower() in {"sair", "exit"}

    def run_command(self, text: str) -> str:
        parts = _valid_utf8(text).split(maxsplit=1) or [""]
        argument = parts[1].strip() if len(parts) > 1 else ""
        # Aceita "/memórias" e "/memorias".
        name = unicodedata.normalize("NFKD", parts[0].lower())
        name = "".join(c for c in name if not unicodedata.combining(c))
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
            f"  {name} - {info}" for name, (_, info) in self._commands.items())

    def _remember(self, text: str) -> str:
        if not text:
            return "Uso: /lembrar <informação>"
        if len(text) > MAX_MEMORY_CHARS:
            return f"Texto longo demais (máximo de {MAX_MEMORY_CHARS} caracteres)."
        for memory_id, content in self.memory.list_memories():
            if content == text:
                return f"Isso já está na memória número {memory_id}."
        return f"Guardado na memória número {self.memory.remember(text)}."

    def _list_memories(self, _: str) -> str:
        items = self.memory.list_memories()
        if not items:
            return "Nenhuma memória guardada."
        result = "Memórias:\n" + "\n".join(f"  {i}. {content}" for i, content in items)
        if len(items) > self.memory.prompt_limit:
            result += f"\nAtenção: só as {self.memory.prompt_limit} mais recentes vão para a IA."
        return result

    def _forget(self, argument: str) -> str:
        if not argument.isdecimal() or len(argument) > 18:  # limite do SQLite
            return "Uso: /esquecer <número>"
        if not self.memory.forget(int(argument)):
            return "Não encontrei essa memória."
        # Também limpa o contexto, para o dado não continuar na sessão.
        self.conversation.clear()
        return ("Memória apagada e contexto reiniciado. Menções em conversas antigas "
                "continuam no histórico salvo.")

    def _clear(self, _: str) -> str:
        self.conversation.clear()
        return "Contexto reiniciado. O histórico salvo no banco não foi apagado."

    def _exit(self, _: str) -> str:
        self.should_exit = True
        return "Desligando a sessão."
