"""Ponto de entrada do JARVIS: monta os componentes e executa o terminal."""
import sys

if sys.version_info < (3, 10):
    sys.exit("O JARVIS precisa do Python 3.10 ou mais novo.")

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from config import ConfigError, load_settings
from core.ai_engine import AIError, create_provider
from core.assistant import Assistant
from hardware.service import HardwareService
from memory.database import Database
from memory.memory_manager import MemoryManager
from utils.logger import setup_logger

console = Console()


def say(message: str, style: str = "cyan") -> None:
    # Text() impede que colchetes no conteúdo sejam lidos como marcação do Rich.
    console.print(Text.assemble(("JARVIS: ", "bold cyan"), (message, style)))


def show_banner() -> None:
    title = Text("J.A.R.V.I.S.\nJUST A RATHER VERY INTELLIGENT SYSTEM",
                 style="bold cyan", justify="center")
    console.print(Panel(title, border_style="cyan", padding=(1, 2)))


def chat_loop(assistant: Assistant, stream: bool = False) -> None:
    while not assistant.should_exit:
        try:
            user_input = console.input("\n[bold green]USUÁRIO:[/] ").strip()
            if not user_input:
                continue
            if assistant.is_command(user_input):
                say(assistant.run_command(user_input))
                continue
            try:
                if stream and assistant.provider.capabilities.streaming:
                    console.print("\n[bold cyan]JARVIS:[/]")
                    assistant.ask(
                        user_input,
                        on_token=lambda chunk: console.print(
                            Text(chunk), end=""
                        ),
                    )
                    console.print()
                    continue
                with console.status("[cyan]Processando... (Ctrl+C cancela)[/]"):
                    reply = assistant.ask(user_input)
            except KeyboardInterrupt:
                say("Solicitação cancelada.", "yellow")
                continue
            console.print("\n[bold cyan]JARVIS:[/]")
            # hyperlinks=False mostra o endereço real de cada link.
            console.print(Markdown(reply, hyperlinks=False))
        except (KeyboardInterrupt, EOFError):
            console.print()
            break
        except AIError as error:
            say(str(error), "yellow")
        except Exception:
            assistant.logger.exception("Erro inesperado")
            say("Ocorreu um erro interno. Detalhes em data/jarvis.log.", "red")
    say("Encerrando. Até logo.")


def main() -> int:
    try:
        settings = load_settings()
        logger = setup_logger(settings.data_dir, settings.log_level)
        provider = create_provider(settings)
        database = Database(settings.data_dir / "jarvis.db")
    except (ConfigError, AIError) as error:
        say(str(error), "red")
        return 1
    except Exception as error:
        say(f"Falha na inicialização: {error}", "red")
        return 1

    hardware = None
    try:
        if settings.hardware != "off":
            hardware = HardwareService.from_settings(settings)
            hardware.start()
        assistant = Assistant(
            settings, provider, MemoryManager(database), logger, hardware
        )
    except Exception as error:
        logger.exception("Falha na inicialização")
        say(f"Falha na inicialização: {error}", "red")
        if hardware:
            hardware.stop()
        database.close()
        return 1
    show_banner()
    say("Sistemas inicializados.")
    say(f"Provedor de IA configurado: {provider.name}.")
    say(
        "Use /status para verificar os serviços e /ajuda para ver os comandos."
    )
    if hardware:
        say(f"ESP32 ({settings.hardware}): conectando em segundo plano. "
            "Use /dispositivos ou /hardware para ver o estado.")
    try:
        chat_loop(assistant, stream=settings.ollama_stream)
    finally:
        if hardware:
            hardware.stop()
        database.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
