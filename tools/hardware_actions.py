"""Comandos de hardware digitados pelo usuário. A IA não chama nada daqui."""
from hardware.communication.connection_manager import HardwareError
from tools.registry import Action, ActionError, ActionParam, ActionRegistry, PermissionLevel


class HardwareCommands:
    def __init__(self, hardware):
        self._hw = hardware
        self.registry = ActionRegistry()
        self.registry.register(
            Action(
                "temperature.read",
                self._temperature,
                {},
                permission=PermissionLevel.READ,
                description="Lê a temperatura atual do sensor conectado à ESP32.",
            )
        )
        self.registry.register(
            Action(
                "presence.read",
                self._presence,
                {},
                permission=PermissionLevel.READ,
                description="Lê o estado do sensor de presença HLK-LD2410C.",
            )
        )
        self.registry.register(
            Action(
                "display.show",
                self._display,
                {"text": str},
                permission=PermissionLevel.CONTROL,
                description="Mostra texto curto no display OLED conectado à ESP32.",
                param_specs={
                    "text": ActionParam(
                        str,
                        description="Texto de 1 a 64 caracteres imprimíveis.",
                        max_length=64,
                    )
                },
            )
        )
        self.registry.register(
            Action(
                "buzzer.beep",
                self._beep,
                {"duration_ms": int},
                permission=PermissionLevel.CONTROL,
                description="Toca o buzzer ativo conectado à ESP32.",
                param_specs={
                    "duration_ms": ActionParam(
                        int,
                        description="Duração em milissegundos (10 a 2000).",
                        min_value=10,
                        max_value=2000,
                    )
                },
            )
        )

    def commands(self) -> dict:
        return {
            "/dispositivos": (self._status, "estado da ESP32"),
            "/hardware": (self._detailed_status, "diagnóstico detalhado da ESP32"),
            "/temperatura": (lambda _: self._run("temperature.read"), "lê a temperatura"),
            "/presenca": (lambda _: self._run("presence.read"), "lê o sensor de presença"),
            "/display": (lambda text: self._run("display.show", text=text), "<texto> mostra no display"),
            "/buzzer": (self._buzzer_command, "[ms] toca o buzzer"),
        }

    def _run(self, action: str, **params) -> str:
        if self._hw is None:
            return "Hardware desativado. Configure JARVIS_HARDWARE no .env."
        try:
            return self.registry.execute(action, params)
        except (ActionError, HardwareError, ValueError) as error:
            return str(error)

    def _buzzer_command(self, argument: str) -> str:
        if not argument:
            return self._run("buzzer.beep", duration_ms=200)
        if not argument.isdecimal() or len(argument) > 5:
            return "Uso: /buzzer [milissegundos]"
        return self._run("buzzer.beep", duration_ms=int(argument))

    def _status(self, _: str) -> str:
        if self._hw is None:
            return "Hardware desativado. Configure JARVIS_HARDWARE no .env."
        link = self._hw.link
        if not link.connected:
            return f"ESP32 desconectada. {link.last_error}".strip()
        found = ", ".join(self._hw.available()) or "nenhum módulo"
        return f"ESP32 conectada por {link.transport.name}. Módulos: {found}."

    def _detailed_status(self, _: str) -> str:
        if self._hw is None:
            return "Hardware desativado (JARVIS_HARDWARE=off)."
        if hasattr(self._hw, "status"):
            state = self._hw.status()
            lines = [
                f"Estado: {state.state} ({'conectada' if state.connected else 'desconectada'})",
                f"Transporte: {state.transport}",
                f"Dispositivo: {state.device_id or 'desconhecido'}",
                f"Firmware: {state.firmware or 'desconhecido'}",
                f"Módulos declarados: {', '.join(state.declared_modules) or 'nenhum'}",
                f"Módulos ausentes: {', '.join(state.unavailable_modules) or 'nenhum'}",
                f"Reconexões: {state.reconnect_attempts}",
            ]
            if state.last_rtt_ms is not None:
                lines.append(f"Latência (ping): {state.last_rtt_ms:.1f} ms")
            if state.last_rx_age_s is not None:
                lines.append(f"Última mensagem: há {state.last_rx_age_s:.1f} s")
            if state.last_error:
                lines.append(f"Último erro: {state.last_error}")
            return "\n".join(lines)
        return self._status("")

    def _temperature(self) -> str:
        return f"Temperatura: {self._hw.temperature.read().celsius:.1f} °C"

    def _presence(self) -> str:
        reading = self._hw.presence.read()
        if not reading.present:
            return "Nenhuma presença detectada."
        kind = "em movimento" if reading.moving else "parada"
        return f"Presença {kind} a cerca de {reading.distance_cm} cm."

    def _display(self, text: str) -> str:
        self._hw.display.show(text)
        return "A ESP32 confirmou o texto no display."

    def _beep(self, duration_ms: int) -> str:
        self._hw.buzzer.beep(duration_ms)
        return "A ESP32 confirmou o toque do buzzer."
