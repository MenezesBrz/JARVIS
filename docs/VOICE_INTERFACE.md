# Interface de Voz (Fase 7)

O subsistema `voice/` é **totalmente modular, local-first e opcional**. O JARVIS funciona normalmente em modo texto sem nenhuma biblioteca de áudio instalada.

## Arquitetura

```text
Microfone -> SpeechRecognizer (STT) -> JARVIS Core -> Ollama -> SpeechSynthesizer (TTS) -> Alto-falante
```

Implementado em [voice/pipeline.py](file:///c:/Users/Pichau/Desktop/JARVIS/voice/pipeline.py):
- `VoiceState`: `disabled`, `idle`, `listening`, `transcribing`, `thinking`, `speaking`, `error`.
- `VoicePipeline`: controlador **push-to-talk** com `run_push_to_talk_once()`, `stop()`, `cancel_event`, `available_devices()` e `on_state` callback.
- `detect_voice_backends()`: verifica presença de `faster_whisper`, `whisper`, `piper`, `sounddevice` e `pyaudio` sem importá-los.

## Avaliação de tecnologias locais

| Função | Opção avaliada | Prós | Contras / Bloqueio |
|---|---|---|---|
| **STT** | `faster-whisper` (CTranslate2) | Rápido em CPU, 100% offline, boa acurácia em PT-BR | Exige download de modelo Whisper e wheels compatíveis (preferir Python 3.12/3.13) |
| **STT** | `openai-whisper` | Referência oficial | Mais lento em CPU e depende de PyTorch pesado |
| **TTS** | `piper` | Muito leve, baixa latência, vozes neurais locais | Requer binário/modelo de voz `.onnx` PT-BR |
| **Áudio** | `sounddevice` | API limpa com PortAudio | Opcional; não instalado no `.venv` atual |

## Privacidade
- **Sem escuta contínua (always-on)** por padrão — apenas **push-to-talk** explícito.
- `VoicePipeline.persist_audio` é `False` por padrão: nenhum áudio é salvo em disco.
- Nenhum backend de voz externo/nuvem é usado.

## Status atual
- Interfaces, máquina de estados, cancelamento, detecção de backends e testes unitários com mocks: **implementados e testados** (`tests/test_voice.py`).
- Captura real de microfone e reprodução real de TTS: **pendentes** (bibliotecas opcionais não instaladas nesta máquina).
