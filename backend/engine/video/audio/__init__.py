"""Audio subsystem: TTS providers, audio synchronization, and audio mixing."""

from .audio_mixer import AudioMixer
from .audio_sync import AudioSynchronizer, AudioSyncReport, SceneAudioTrack
from .tts_engine import (
    EdgeTTSProvider,
    PiperTTSProvider,
    SyntheticFallbackTTSProvider,
    TTSEngine,
    TTSProvider,
    TTSResult,
    WindowsSAPITTSProvider,
    WordTimestamp,
    probe_audio_duration,
    write_silence_wav,
)

__all__ = [
    "WordTimestamp",
    "TTSResult",
    "TTSProvider",
    "PiperTTSProvider",
    "EdgeTTSProvider",
    "WindowsSAPITTSProvider",
    "SyntheticFallbackTTSProvider",
    "TTSEngine",
    "probe_audio_duration",
    "write_silence_wav",
    "SceneAudioTrack",
    "AudioSyncReport",
    "AudioSynchronizer",
    "AudioMixer",
]
