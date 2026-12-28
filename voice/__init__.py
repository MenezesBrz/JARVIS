"""Subsistema modular de voz (local-first, opcional).

Nenhuma dependência de áudio é obrigatória para o modo texto do JARVIS.
"""
from voice.pipeline import (
    AudioDevice,
    SpeechRecognizer,
    SpeechSynthesizer,
    VoiceAvailability,
    VoicePipeline,
    VoiceState,
    detect_voice_backends,
)

__all__ = [
    "AudioDevice",
    "SpeechRecognizer",
    "SpeechSynthesizer",
    "VoiceAvailability",
    "VoicePipeline",
    "VoiceState",
    "detect_voice_backends",
]
