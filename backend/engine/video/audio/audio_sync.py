"""
Audio Synchronization Subsystem
===============================

Synthesizes narration per scene, measures ACTUAL audio duration via `ffprobe`,
updates SceneScript scene durations and timeline start offsets accordingly,
produces phrase-level synchronized subtitles, and stitches a frame-accurate
master narration WAV track.
"""

from __future__ import annotations

import re
import wave
from pathlib import Path
from typing import List, Optional

import numpy as np
from pydantic import BaseModel, Field

from ..config import VideoEngineConfig, get_video_config
from ..models.scene_schema import SceneScript, SubtitleEntry
from .tts_engine import TTSEngine, WordTimestamp, probe_audio_duration, write_silence_wav


class SceneAudioTrack(BaseModel):
    scene_id: str
    audio_path: str
    provider: str
    lead_in_sec: float
    speech_duration_sec: float
    pause_after_sec: float
    total_scene_duration_sec: float
    start_time_sec: float
    word_timestamps: List[WordTimestamp] = Field(default_factory=list)


class AudioSyncReport(BaseModel):
    master_audio_path: str
    total_duration_sec: float
    tracks: List[SceneAudioTrack] = Field(default_factory=list)
    subtitles: List[SubtitleEntry] = Field(default_factory=list)


def _read_wav_pcm(wav_path: Path, target_rate: int = 24000) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got {sampwidth * 8}-bit")

    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    if framerate != target_rate and len(samples) > 1:
        new_len = int(round(len(samples) * (target_rate / float(framerate))))
        x_old = np.linspace(0.0, 1.0, len(samples))
        x_new = np.linspace(0.0, 1.0, max(1, new_len))
        samples = np.interp(x_new, x_old, samples)

    return np.clip(samples, -32768, 32767).astype(np.int16)


def _group_words_into_subtitles(
    word_ts: List[WordTimestamp],
    timeline_offset_sec: float,
    rtl: bool = False,
    max_words_per_cue: int = 10,
    max_chars_per_cue: int = 64,
) -> List[SubtitleEntry]:
    """Chunks word-level timestamps into readable, well-paced subtitle cues."""
    if not word_ts:
        return []

    cues: List[SubtitleEntry] = []
    buf: List[WordTimestamp] = []
    char_len = 0

    def _flush() -> None:
        nonlocal buf, char_len
        if not buf:
            return
        text = " ".join(w.word for w in buf).strip()
        start = round(timeline_offset_sec + buf[0].start_sec, 3)
        end = round(timeline_offset_sec + max(buf[-1].end_sec, buf[0].start_sec + 0.35), 3)
        if text and end > start:
            cues.append(SubtitleEntry(start_sec=start, end_sec=end, text=text, rtl=rtl))
        buf = []
        char_len = 0

    for wt in word_ts:
        would_exceed = (len(buf) >= max_words_per_cue) or (char_len + len(wt.word) + 1 > max_chars_per_cue)
        if buf and would_exceed:
            _flush()
        buf.append(wt)
        char_len += len(wt.word) + 1
        if wt.word.endswith((".", "!", "?", ":")):
            _flush()
    _flush()
    return cues


class AudioSynchronizer:
    """Synchronizes TTS narration audio with SceneScript timing and subtitles."""

    SAMPLE_RATE = 24000

    def __init__(
        self,
        tts_engine: Optional[TTSEngine] = None,
        config: Optional[VideoEngineConfig] = None,
    ) -> None:
        self.config = config or get_video_config()
        self.tts = tts_engine or TTSEngine(config=self.config)

    def synchronize(
        self,
        script: SceneScript,
        output_dir: Path,
    ) -> AudioSyncReport:
        """
        Synthesizes narration for each scene, adjusts `scene.duration_sec` to
        fit actual audio duration + lead-in + cognitive pause, updates subtitles,
        and exports `master_narration.wav`.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        is_rtl = script.language == "he"

        tracks: List[SceneAudioTrack] = []
        all_subtitles: List[SubtitleEntry] = []
        master_chunks: List[np.ndarray] = []
        cursor = 0.0

        for idx, scene in enumerate(script.scenes, start=1):
            scene_wav = output_dir / f"scene_{idx:02d}_{scene.scene_id}.wav"
            narr_text = (scene.narration.text or "").strip()

            tts_res = self.tts.synthesize(
                text=narr_text,
                output_wav_path=scene_wav,
                language=scene.narration.language or script.language,
                voice_id=scene.narration.voice_id,
            )

            lead_in = scene.narration.lead_in_sec
            pause_after = scene.narration.pause_after_sec
            speech_dur = tts_res.duration_sec
            total_scene_dur = round(
                max(scene.min_duration_sec, min(scene.max_duration_sec, lead_in + speech_dur + pause_after)),
                3,
            )

            # Update SceneDefinition in place so renderers use exact audio-backed durations
            scene.order = idx
            scene.start_time_sec = round(cursor, 3)
            scene.duration_sec = total_scene_dur
            scene.narration.actual_audio_duration_sec = speech_dur
            scene.narration.word_timestamps = [wt.model_dump() for wt in tts_res.word_timestamps]

            # Build synchronized subtitles for this scene
            speech_global_start = cursor + lead_in
            scene_subs = _group_words_into_subtitles(
                tts_res.word_timestamps,
                timeline_offset_sec=speech_global_start,
                rtl=is_rtl,
            )
            if not scene_subs and narr_text:
                scene_subs = [
                    SubtitleEntry(
                        start_sec=round(speech_global_start, 3),
                        end_sec=round(speech_global_start + max(0.5, speech_dur), 3),
                        text=re.sub(r"\s+", " ", narr_text),
                        rtl=is_rtl,
                    )
                ]
            scene.subtitles = scene_subs
            all_subtitles.extend(scene_subs)

            # Assemble exact PCM slice for this scene: lead_in silence + speech + tail pad
            lead_samples = int(round(lead_in * self.SAMPLE_RATE))
            speech_pcm = _read_wav_pcm(Path(tts_res.audio_path), target_rate=self.SAMPLE_RATE)
            target_total_samples = int(round(total_scene_dur * self.SAMPLE_RATE))
            used = lead_samples + len(speech_pcm)
            tail_samples = max(0, target_total_samples - used)

            scene_pcm = np.concatenate(
                [
                    np.zeros(lead_samples, dtype=np.int16),
                    speech_pcm,
                    np.zeros(tail_samples, dtype=np.int16),
                ]
            )[:target_total_samples]
            master_chunks.append(scene_pcm)

            tracks.append(
                SceneAudioTrack(
                    scene_id=scene.scene_id,
                    audio_path=tts_res.audio_path,
                    provider=tts_res.provider,
                    lead_in_sec=lead_in,
                    speech_duration_sec=speech_dur,
                    pause_after_sec=pause_after,
                    total_scene_duration_sec=total_scene_dur,
                    start_time_sec=round(cursor, 3),
                    word_timestamps=tts_res.word_timestamps,
                )
            )
            cursor += total_scene_dur

        master_wav = output_dir / "master_narration.wav"
        if master_chunks:
            full_pcm = np.concatenate(master_chunks)
            with wave.open(str(master_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.SAMPLE_RATE)
                wf.writeframes(full_pcm.tobytes())
        else:
            write_silence_wav(master_wav, 1.0, sample_rate=self.SAMPLE_RATE)

        actual_master_dur = probe_audio_duration(master_wav, ffprobe_bin=self.config.ffprobe_bin) or round(cursor, 3)

        return AudioSyncReport(
            master_audio_path=str(master_wav),
            total_duration_sec=actual_master_dur,
            tracks=tracks,
            subtitles=all_subtitles,
        )
