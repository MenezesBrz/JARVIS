"""Testes da Fase 7: subsistema modular de voz (push-to-talk, cancelamento, erros)."""
import threading

import pytest

from voice.pipeline import (
    SpeechRecognizer,
    SpeechSynthesizer,
    VoicePipeline,
    VoiceState,
    detect_voice_backends,
)


class _FakeSTT(SpeechRecognizer):
    name = "fake-stt"

    def __init__(self, text: str = "Olá JARVIS"):
        self._text = text

    def listen_once(self, cancel_event: threading.Event, timeout_s: float = 15.0) -> str:
        return self._text


class _FakeTTS(SpeechSynthesizer):
    name = "fake-tts"

    def __init__(self):
        self.spoken: list[str] = []
        self.stopped = False

    def speak(self, text: str, cancel_event: threading.Event) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        self.stopped = True


def test_detect_voice_backends():
    avail = detect_voice_backends()
    assert isinstance(avail.ready_for_live_audio, bool)


def test_voice_pipeline_sem_backend_falha_seguro():
    pipe = VoicePipeline(lambda text: text)
    assert pipe.state == VoiceState.DISABLED
    assert pipe.persist_audio is False
    with pytest.raises(RuntimeError, match="STT"):
        pipe.run_push_to_talk_once()
    assert pipe.state == VoiceState.ERROR


def test_voice_pipeline_push_to_talk_e_stop():
    states = []
    tts = _FakeTTS()
    pipe = VoicePipeline(
        lambda text: f"Echo: {text}",
        recognizer=_FakeSTT("teste"),
        synthesizer=tts,
        on_state=lambda s, _: states.append(s),
    )
    transcript, reply = pipe.run_push_to_talk_once()
    assert transcript == "teste"
    assert reply == "Echo: teste"
    assert tts.spoken == ["Echo: teste"]
    assert VoiceState.LISTENING in states
    assert VoiceState.SPEAKING in states
    assert pipe.state == VoiceState.IDLE

    pipe.stop()
    assert tts.stopped is True
