"""
Provider-independent Text-to-Speech Engine
==========================================

Supports:
1. Local Piper TTS (`PiperTTSProvider`) — primary offline neural option.
2. Edge-TTS (`EdgeTTSProvider`) — cloud neural voices with word-level timestamps (EN & HE).
3. Offline Windows SAPI (`WindowsSAPITTSProvider`) — zero-network local speech fallback.
4. Deterministic silence fallback (`SyntheticFallbackTTSProvider`) for headless/CI environments.

Always probes actual audio duration via `ffprobe` rather than assuming duration from word count.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import hashlib
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import wave
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from pydantic import BaseModel, Field

from ..config import VideoEngineConfig, get_video_config

try:
    import edge_tts
except ImportError:
    edge_tts = None  # type: ignore[assignment]


class WordTimestamp(BaseModel):
    word: str
    start_sec: float = Field(..., ge=0.0)
    end_sec: float = Field(..., ge=0.0)


class TTSResult(BaseModel):
    audio_path: str
    duration_sec: float = Field(..., ge=0.0)
    provider: str
    language: str = "en"
    voice_id: str = ""
    word_timestamps: List[WordTimestamp] = Field(default_factory=list)
    cached: bool = False


def probe_audio_duration(audio_path: Path, ffprobe_bin: str = "ffprobe") -> float:
    """Measures exact audio duration in seconds via ffprobe (falls back to wave header)."""
    if not audio_path.is_file():
        return 0.0
    try:
        res = subprocess.run(
            [
                ffprobe_bin,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        val = float((res.stdout or "").strip())
        if val > 0.0:
            return round(val, 3)
    except Exception:
        pass

    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return round(frames / float(rate), 3)
        except Exception:
            pass
    return 0.0


def build_proportional_word_timestamps(text: str, actual_duration_sec: float) -> List[WordTimestamp]:
    """
    Distributes word timestamps across the *actual measured audio duration*
    weighted by character length + punctuation pauses when a provider does not
    emit word-level boundary events.
    """
    words = [w for w in re.split(r"\s+", (text or "").strip()) if w]
    if not words or actual_duration_sec <= 0.0:
        return []

    weights: List[float] = []
    for w in words:
        base = max(2.0, float(len(re.sub(r"[^\w\u0590-\u05FF]", "", w))))
        if w.endswith((".", "!", "?")):
            base += 3.5
        elif w.endswith((",", ";", ":")):
            base += 1.8
        weights.append(base)

    total_w = sum(weights) or 1.0
    cursor = 0.0
    result: List[WordTimestamp] = []
    for w, wt in zip(words, weights):
        dur = (wt / total_w) * actual_duration_sec
        start = round(cursor, 3)
        end = round(min(actual_duration_sec, cursor + dur), 3)
        result.append(WordTimestamp(word=w, start_sec=start, end_sec=max(start + 0.01, end)))
        cursor += dur
    return result


def write_silence_wav(output_path: Path, duration_sec: float, sample_rate: int = 24000) -> float:
    """Writes a valid mono 16-bit PCM silent WAV file and returns its exact duration."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dur = max(0.5, float(duration_sec))
    n_samples = int(round(sample_rate * dur))
    pcm = np.zeros(n_samples, dtype=np.int16)
    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return round(n_samples / float(sample_rate), 3)


def _convert_to_wav(src_path: Path, dst_wav: Path, ffmpeg_bin: str = "ffmpeg") -> bool:
    try:
        proc = subprocess.run(
            [
                ffmpeg_bin, "-y",
                "-i", str(src_path),
                "-ar", "24000", "-ac", "1",
                "-c:a", "pcm_s16le",
                str(dst_wav),
            ],
            capture_output=True,
            timeout=25,
        )
        return proc.returncode == 0 and dst_wav.is_file() and dst_wav.stat().st_size > 100
    except Exception:
        return False


class TTSProvider(ABC):
    """Provider-independent TTS interface."""

    name: str

    @abstractmethod
    def is_available(self, language: str = "en") -> bool:
        """Returns True if this provider can synthesize speech for `language`."""

    @abstractmethod
    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> Optional[TTSResult]:
        """Synthesizes `text` into a 24kHz mono WAV file at `output_wav_path`."""


class PiperTTSProvider(TTSProvider):
    """
    Local Piper neural TTS adapter.
    Requires `piper` CLI binary on PATH (or `PIPER_BIN`) and an ONNX voice model
    (`PIPER_MODEL_EN` / `PIPER_MODEL_HE`).
    """

    name = "piper"

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()

    def _model_for_language(self, language: str) -> str:
        if language == "he":
            return self.config.piper_model_he
        return self.config.piper_model_en

    def is_available(self, language: str = "en") -> bool:
        binary = shutil.which(self.config.piper_bin)
        model_path = self._model_for_language(language)
        return bool(binary and model_path and os.path.isfile(model_path))

    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> Optional[TTSResult]:
        if not self.is_available(language):
            return None
        model_path = voice_id if (voice_id and os.path.isfile(voice_id)) else self._model_for_language(language)
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            proc = subprocess.run(
                [self.config.piper_bin, "--model", model_path, "--output_file", str(output_wav_path)],
                input=text,
                text=True,
                capture_output=True,
                timeout=45,
                check=True,
            )
            _ = proc
            dur = probe_audio_duration(output_wav_path, ffprobe_bin=self.config.ffprobe_bin)
            if dur <= 0.05:
                return None
            return TTSResult(
                audio_path=str(output_wav_path),
                duration_sec=dur,
                provider=self.name,
                language=language,
                voice_id=os.path.basename(model_path),
                word_timestamps=build_proportional_word_timestamps(text, dur),
            )
        except Exception:
            return None


class EdgeTTSProvider(TTSProvider):
    """Neural cloud TTS adapter via `edge-tts` with real word-boundary timestamps."""

    name = "edge_tts"

    DEFAULT_VOICES = {
        "en": "en-US-ChristopherNeural",
        "he": "he-IL-AvriNeural",
    }

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()
        self._online_cache: Optional[bool] = None

    def _has_network(self) -> bool:
        if self._online_cache is not None:
            return self._online_cache
        ok = [False]

        def _probe() -> None:
            try:
                with socket.create_connection(("speech.platform.bing.com", 443), timeout=1.2):
                    ok[0] = True
            except Exception:
                ok[0] = False

        t = threading.Thread(target=_probe, daemon=True)
        t.start()
        t.join(timeout=2.0)
        self._online_cache = ok[0]
        return ok[0]

    def is_available(self, language: str = "en") -> bool:
        if edge_tts is None or os.getenv("THETAWISE_OFFLINE_TTS", "").lower() in ("1", "true", "yes"):
            return False
        return self._has_network()

    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> Optional[TTSResult]:
        if not self.is_available(language):
            return None
        voice = voice_id or self.DEFAULT_VOICES.get(language, self.DEFAULT_VOICES["en"])
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_mp3 = output_wav_path.with_suffix(".edge.mp3")

        async def _run() -> List[WordTimestamp]:
            comm = edge_tts.Communicate(text, voice=voice)
            words: List[WordTimestamp] = []
            with open(tmp_mp3, "wb") as f:
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        f.write(chunk["data"])
                    elif ctype == "WordBoundary":
                        offset_s = float(chunk.get("offset", 0)) / 10_000_000.0
                        dur_s = float(chunk.get("duration", 0)) / 10_000_000.0
                        w_txt = str(chunk.get("text") or "").strip()
                        if w_txt:
                            words.append(
                                WordTimestamp(
                                    word=w_txt,
                                    start_sec=round(offset_s, 3),
                                    end_sec=round(offset_s + max(0.05, dur_s), 3),
                                )
                            )
            return words

        try:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None and loop.is_running():
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    word_ts = pool.submit(asyncio.run, _run()).result(timeout=25)
            else:
                word_ts = asyncio.run(_run())

            if not tmp_mp3.is_file() or tmp_mp3.stat().st_size < 128:
                return None

            if not _convert_to_wav(tmp_mp3, output_wav_path, ffmpeg_bin=self.config.ffmpeg_bin):
                return None

            dur = probe_audio_duration(output_wav_path, ffprobe_bin=self.config.ffprobe_bin)
            if dur <= 0.05:
                return None
            return TTSResult(
                audio_path=str(output_wav_path),
                duration_sec=dur,
                provider=self.name,
                language=language,
                voice_id=voice,
                word_timestamps=word_ts or build_proportional_word_timestamps(text, dur),
            )
        except Exception:
            return None
        finally:
            if tmp_mp3.exists():
                tmp_mp3.unlink(missing_ok=True)


class WindowsSAPITTSProvider(TTSProvider):
    """Offline Windows System.Speech spoken fallback."""

    name = "windows_sapi"

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()

    def is_available(self, language: str = "en") -> bool:
        return os.name == "nt" and language == "en"

    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> Optional[TTSResult]:
        if not self.is_available(language):
            return None
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = Path(tempfile.mkdtemp(prefix="tw_sapi_"))
        try:
            txt_file = tmp_dir / "text.txt"
            raw_wav = tmp_dir / "raw.wav"
            ps1_file = tmp_dir / "speak.ps1"
            txt_file.write_text(text, encoding="utf-8")

            t_esc = str(txt_file).replace("'", "''")
            w_esc = str(raw_wav).replace("'", "''")
            ps1_file.write_text(
                f"$ErrorActionPreference='Stop'\n"
                f"$t=[System.IO.File]::ReadAllText('{t_esc}',[System.Text.Encoding]::UTF8)\n"
                f"Add-Type -AssemblyName System.Speech\n"
                f"$s=New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
                f"$s.Rate=0\n"
                f"$s.SetOutputToWaveFile('{w_esc}')\n"
                f"$s.Speak($t)\n"
                f"$s.Dispose()\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1_file)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode != 0 or not raw_wav.is_file() or raw_wav.stat().st_size < 256:
                return None

            if not _convert_to_wav(raw_wav, output_wav_path, ffmpeg_bin=self.config.ffmpeg_bin):
                shutil.copy2(raw_wav, output_wav_path)

            dur = probe_audio_duration(output_wav_path, ffprobe_bin=self.config.ffprobe_bin)
            if dur <= 0.05:
                return None
            return TTSResult(
                audio_path=str(output_wav_path),
                duration_sec=dur,
                provider=self.name,
                language=language,
                voice_id="WindowsSAPI",
                word_timestamps=build_proportional_word_timestamps(text, dur),
            )
        except Exception:
            return None
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


class SyntheticFallbackTTSProvider(TTSProvider):
    """Guaranteed offline fallback producing valid 24kHz mono WAV silence."""

    name = "synthetic_fallback"

    def __init__(self, config: Optional[VideoEngineConfig] = None) -> None:
        self.config = config or get_video_config()

    def is_available(self, language: str = "en") -> bool:
        return True

    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> Optional[TTSResult]:
        words = max(1, len((text or "").split()))
        target_dur = max(1.5, round(words * 0.36, 2))
        write_silence_wav(output_wav_path, target_dur)
        measured = probe_audio_duration(output_wav_path, ffprobe_bin=self.config.ffprobe_bin) or target_dur
        return TTSResult(
            audio_path=str(output_wav_path),
            duration_sec=measured,
            provider=self.name,
            language=language,
            voice_id="silent_fallback",
            word_timestamps=build_proportional_word_timestamps(text, measured),
        )


class TTSEngine:
    """
    Facade managing TTS provider fallback chain and deterministic audio caching.
    """

    def __init__(
        self,
        providers: Optional[List[TTSProvider]] = None,
        config: Optional[VideoEngineConfig] = None,
        cache_dir: Optional[Path] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.cache_dir = cache_dir or (self.config.storage_root / "cache" / "tts")
        self.providers: List[TTSProvider] = (
            providers
            if providers is not None
            else [
                PiperTTSProvider(self.config),
                EdgeTTSProvider(self.config),
                WindowsSAPITTSProvider(self.config),
                SyntheticFallbackTTSProvider(self.config),
            ]
        )

    def synthesize(
        self,
        text: str,
        output_wav_path: Path,
        language: str = "en",
        voice_id: Optional[str] = None,
    ) -> TTSResult:
        clean_text = re.sub(r"\s+", " ", (text or "").strip())
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)

        if not clean_text:
            dur = write_silence_wav(output_wav_path, 1.0)
            return TTSResult(audio_path=str(output_wav_path), duration_sec=dur, provider="empty", language=language)

        cache_key = hashlib.sha256(f"{language}:{voice_id or 'default'}:{clean_text}".encode("utf-8")).hexdigest()[:24]
        cached_wav = self.cache_dir / f"{cache_key}.wav"
        cached_meta = self.cache_dir / f"{cache_key}.json"

        if self.config.cache_enabled and cached_wav.is_file() and cached_meta.is_file():
            try:
                meta = TTSResult.model_validate_json(cached_meta.read_text(encoding="utf-8"))
                if os.path.abspath(str(output_wav_path)) != os.path.abspath(str(cached_wav)):
                    shutil.copy2(cached_wav, output_wav_path)
                meta.audio_path = str(output_wav_path)
                meta.cached = True
                return meta
            except Exception:
                pass

        for provider in self.providers:
            if not provider.is_available(language):
                continue
            res = provider.synthesize(clean_text, output_wav_path, language=language, voice_id=voice_id)
            if res is not None and res.duration_sec > 0.05:
                if self.config.cache_enabled and provider.name != "synthetic_fallback":
                    try:
                        self.cache_dir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(output_wav_path, cached_wav)
                        cached_meta.write_text(res.model_dump_json(), encoding="utf-8")
                    except Exception:
                        pass
                return res

        # Guaranteed last-resort fallback
        fb = SyntheticFallbackTTSProvider(self.config).synthesize(clean_text, output_wav_path, language=language)
        assert fb is not None
        return fb
