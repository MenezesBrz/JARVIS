"""Pipeline modular de voz push-to-talk com privacidade local por padrão.

Arquitetura:
  Microfone -> SpeechRecognizer (STT) -> JARVIS Core -> SpeechSynthesizer (TTS) -> Alto-falante

Nenhum áudio é gravado de forma invisível nem salvo em disco por padrão.
"""
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
import importlib.util
import threading


class VoiceState(str, Enum):
    DISABLED = "disabled"
    IDLE = "idle"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"


@dataclass(frozen=True)
class AudioDevice:
    index: int
    name: str
    is_input: bool
    is_output: bool


@dataclass(frozen=True)
class VoiceAvailability:
    stt_faster_whisper: bool
    stt_whisper: bool
    tts_piper: bool
    audio_sounddevice: bool
    audio_pyaudio: bool

    @property
    def ready_for_live_audio(self) -> bool:
        has_stt = self.stt_faster_whisper or self.stt_whisper
        has_audio = self.audio_sounddevice or self.audio_pyaudio
        return has_stt and has_audio


def detect_voice_backends() -> VoiceAvailability:
    """Detecta backends opcionais sem importá-los nem travar o sistema."""
    def _has(module: str) -> bool:
        return importlib.util.find_spec(module) is not None

    return VoiceAvailability(
        stt_faster_whisper=_has("faster_whisper"),
        stt_whisper=_has("whisper"),
        tts_piper=_has("piper"),
        audio_sounddevice=_has("sounddevice"),
        audio_pyaudio=_has("pyaudio"),
    )


class SpeechRecognizer(ABC):
    """Interface de reconhecimento de fala local (STT)."""

    name: str

    @abstractmethod
    def listen_once(self, cancel_event: threading.Event, timeout_s: float = 15.0) -> str:
        """Captura uma fala (push-to-talk) e retorna o texto transcrito."""


class SpeechSynthesizer(ABC):
    """Interface de síntese de fala local (TTS)."""

    name: str

    @abstractmethod
    def speak(self, text: str, cancel_event: threading.Event) -> None:
        """Reproduz o texto em áudio respeitando cancel_event."""

    @abstractmethod
    def stop(self) -> None:
        """Interrompe imediatamente qualquer reprodução."""


class VoicePipeline:
    """Controlador push-to-talk desacoplado do Core e da GUI."""

    def __init__(
        self,
        ask_fn: Callable[[str], str],
        recognizer: SpeechRecognizer | None = None,
        synthesizer: SpeechSynthesizer | None = None,
        on_state: Callable[[VoiceState, str], None] | None = None,
    ) -> None:
        self._ask_fn = ask_fn
        self._recognizer = recognizer
        self._synthesizer = synthesizer
        self._on_state = on_state
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._state = VoiceState.IDLE if (recognizer or synthesizer) else VoiceState.DISABLED
        self.last_error = ""
        self.persist_audio = False  # privacidade: nunca grava áudio em disco por padrão

    @property
    def state(self) -> VoiceState:
        with self._lock:
            return self._state

    def _set_state(self, state: VoiceState, detail: str = "") -> None:
        with self._lock:
            self._state = state
            if state == VoiceState.ERROR:
                self.last_error = detail
        if self._on_state is not None:
            self._on_state(state, detail)

    def available_devices(self) -> list[AudioDevice]:
        """Retorna dispositivos de áudio quando sounddevice está instalado."""
        if importlib.util.find_spec("sounddevice") is None:
            return []
        try:
            import sounddevice as sd
            devices = sd.query_devices()
        except Exception:
            return []
        result: list[AudioDevice] = []
        for idx, dev in enumerate(devices):
            result.append(AudioDevice(
                index=idx,
                name=str(dev.get("name", f"Device {idx}")),
                is_input=int(dev.get("max_input_channels", 0)) > 0,
                is_output=int(dev.get("max_output_channels", 0)) > 0,
            ))
        return result

    def run_push_to_talk_once(self, timeout_s: float = 15.0) -> tuple[str, str]:
        """Executa um ciclo completo push-to-talk. Retorna (transcricao, resposta)."""
        if self._recognizer is None:
            msg = "Backend STT não configurado (instale faster-whisper e sounddevice)."
            self._set_state(VoiceState.ERROR, msg)
            raise RuntimeError(msg)

        self._cancel.clear()
        try:
            self._set_state(VoiceState.LISTENING, "Ouvindo (push-to-talk)...")
            transcript = self._recognizer.listen_once(self._cancel, timeout_s=timeout_s).strip()
            if self._cancel.is_set() or not transcript:
                self._set_state(VoiceState.IDLE, "Cancelado ou nenhuma fala detectada.")
                return "", ""

            self._set_state(VoiceState.THINKING, f"Processando: {transcript}")
            reply = self._ask_fn(transcript)
            if self._cancel.is_set():
                self._set_state(VoiceState.IDLE, "Cancelado antes da fala.")
                return transcript, ""

            if self._synthesizer is not None and reply:
                self._set_state(VoiceState.SPEAKING, "Respondendo em voz...")
                self._synthesizer.speak(reply, self._cancel)

            self._set_state(VoiceState.IDLE, "Pronto.")
            return transcript, reply
        except Exception as error:
            self._set_state(VoiceState.ERROR, str(error))
            raise

    def stop(self) -> None:
        """Cancela imediatamente gravação, transcrição ou fala ativa."""
        self._cancel.set()
        if self._synthesizer is not None:
            try:
                self._synthesizer.stop()
            except Exception:
                pass
        if self.state != VoiceState.DISABLED:
            self._set_state(VoiceState.IDLE, "Interrompido.")
