"""
voice.py - Neural Voice Synthesis and Audio-Video Muxing for Math Explainer Videos.

Features:
- Edge-TTS neural text-to-speech (human-like voiceover).
- Mathematical notation cleaner for natural English speech (translates LaTeX/math symbols to spoken English).
- Subtitle (.srt) generation from scene narration and timestamps.
- Audio-video synchronization and muxing using FFmpeg.
- Resilient fallback to offline audio if network is unavailable.
"""

import os
import sys
import re
import hashlib
import shutil
import asyncio
import subprocess
import tempfile
from typing import List, Dict, Any, Optional, Tuple

TTS_CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media", "tts_cache")
_TTS_NET_STATE = {"checked_at": 0.0, "online": True}


def _is_tts_network_available() -> bool:
    import socket
    import threading
    import time
    now = time.monotonic()
    ttl = 180.0 if _TTS_NET_STATE["online"] else 15.0
    if _TTS_NET_STATE["checked_at"] > 0.0 and (now - _TTS_NET_STATE["checked_at"] < ttl):
        return bool(_TTS_NET_STATE["online"])

    result = [False]

    def _probe():
        try:
            with socket.create_connection(("speech.platform.bing.com", 443), timeout=1.5):
                result[0] = True
        except Exception:
            result[0] = False

    t = threading.Thread(target=_probe, daemon=True)
    t.start()
    t.join(timeout=3.0)
    ok = bool(result[0])
    _TTS_NET_STATE["checked_at"] = now
    _TTS_NET_STATE["online"] = ok
    return ok

# Available high-quality voices
DEFAULT_VOICE = "en-US-ChristopherNeural"  # Professional, articulate male teacher
SECONDARY_VOICE = "en-US-AriaNeural"       # Clear, warm female educator

# Math-to-speech translation dictionary
MATH_SPEECH_REPLACEMENTS = [
    (r"\\implies", " which implies that "),
    (r"\\iff", " if and only if "),
    (r"\\rightarrow", " approaches "),
    (r"\\to", " approaches "),
    (r"\\approx", " approximately equals "),
    (r"\\neq", " is not equal to "),
    (r"\\leq", " is less than or equal to "),
    (r"\\geq", " is greater than or equal to "),
    (r"\\pm", " plus or minus "),
    (r"\\mp", " minus or plus "),
    (r"\\cdot", " times "),
    (r"\\times", " times "),
    (r"\\div", " divided by "),
    (r"\\circ", " degrees "),
    (r"\\infty", " infinity "),
    (r"\\pi", " pi "),
    (r"\\theta", " theta "),
    (r"\\alpha", " alpha "),
    (r"\\beta", " beta "),
    (r"\\gamma", " gamma "),
    (r"\\lambda", " lambda "),
    (r"\\sigma", " sigma "),
    (r"\\mu", " mu "),
    (r"\\Delta", " delta "),
    (r"\\int", " the integral of "),
    (r"\\sum", " the sum of "),
    (r"\\frac\{([^}]+)\}\{([^}]+)\}", r" \1 divided by \2 "),
    (r"\\dfrac\{([^}]+)\}\{([^}]+)\}", r" \1 divided by \2 "),
    (r"\\sqrt\{([^}]+)\}", r" square root of \1 "),
    (r"\\text\{([^}]+)\}", r" \1 "),
    (r"\\textbf\{([^}]+)\}", r" \1 "),
    (r"\\mathrm\{([^}]+)\}", r" \1 "),
    (r"\\quad", " "),
    (r"\\qquad", " "),
    (r"\\,", " "),
    (r"\^2\b", " squared"),
    (r"\^3\b", " cubed"),
    (r"\^([0-9]+)", r" to the power of \1"),
    (r"_([0-9])", r" sub \1"),
    (r"(?<=\b[a-zA-Z])_([a-zA-Z])\b", r" sub \1"),
    (r"_", " "),
    (r"=", " equals "),
    (r"\+", " plus "),
    (r"(?<=\d)-(?=\d)", " minus "),
    (r"(?<=\b[a-zA-Z])-(?=[a-zA-Z]\b)", " minus "),
    (r"(?<=[a-zA-Z])-(?=[a-zA-Z])", " "),
    (r"/", " divided by "),
    (r"\*", " times "),
    (r"%", " percent"),
]

# Pre-replacements applied before MATH_SPEECH_REPLACEMENTS for multi-char operators & Unicode logic symbols
_UNICODE_AND_LOGIC_SPEECH = [
    (r"->", " gives "),
    (r"!=", " is not equal to "),
    (r"<=", " is less than or equal to "),
    (r">=", " is greater than or equal to "),
    (r"==", " equals "),
    (r"∀", " for all "),
    (r"∃", " there exists "),
    (r"∉", " is not in "),
    (r"∈", " is in "),
    (r"≠", " is not equal to "),
    (r"≤", " is less than or equal to "),
    (r"≥", " is greater than or equal to "),
    (r"≈", " approximately equals "),
    (r"≡", " is equivalent to "),
    (r"⇒", " implies "),
    (r"⇔", " if and only if "),
    (r"→", " gives "),
    (r"⊢", " proves "),
    (r"∧", " and "),
    (r"∨", " or "),
    (r"¬", " not "),
    (r"×", " times "),
    (r"·", " times "),
    (r"±", " plus or minus "),
    (r"∞", " infinity "),
    (r"π", " pi "),
    (r"θ", " theta "),
    (r"Δ", " delta "),
    (r"λ", " lambda "),
    (r"√", " square root of "),
    (r"²", " squared "),
    (r"³", " cubed "),
    (r"•", " "),
    (r"…", "."),
    (r"&", " and "),
    (r"(?<=\d)!(?![=])", " factorial"),
]


def clean_math_for_speech(text: str) -> str:
    """Translates mathematical notations and LaTeX equations into natural, spoken English."""
    if not text:
        return ""
    
    # Remove raw dollar signs
    cleaned = text.replace("$", " ")

    # Translate multi-char ASCII operators & Unicode math/logic symbols before '=' substitution
    for pattern, repl in _UNICODE_AND_LOGIC_SPEECH:
        cleaned = re.sub(pattern, repl, cleaned)
    
    # Apply LaTeX math replacements
    for pattern, repl in MATH_SPEECH_REPLACEMENTS:
        cleaned = re.sub(pattern, repl, cleaned)
        
    # Remove remaining backslashes and brackets
    cleaned = re.sub(r"\\[a-zA-Z]+", " ", cleaned)
    cleaned = cleaned.replace("{", " ").replace("}", " ")
    cleaned = cleaned.replace("\\", " ")
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    
    # Clean up whitespace and punctuation
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def get_audio_duration(audio_path: str) -> float:
    """Determines exact audio duration in seconds using ffprobe."""
    if not os.path.exists(audio_path):
        return 0.0
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", audio_path
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=10)
        return float(res.stdout.strip())
    except Exception as e:
        print(f"[voice] ffprobe duration error for {audio_path}: {e}", file=sys.stderr)
        # Approximate by word count (150 words per minute -> 2.5 words/sec)
        return 2.5


def generate_fallback_silence_wav(output_path: str, duration_sec: float):
    """Generates a clean silent or soft tone WAV file as fallback when offline."""
    try:
        import numpy as np
        from scipy.io import wavfile
        sample_rate = 24000
        n_samples = int(sample_rate * duration_sec)
        # Generate silence with tiny dither to avoid zero-packet issues
        audio_data = np.zeros(n_samples, dtype=np.int16)
        wavfile.write(output_path, sample_rate, audio_data)
    except Exception as e:
        # Fallback to ffmpeg silence generation
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono",
            "-t", str(max(0.5, duration_sec)), "-q:a", "9", output_path
        ], capture_output=True)


def _synthesize_local_sapi(spoken_text: str, output_path: str) -> float:
    """
    Offline Windows SAPI spoken-voice fallback so narration never drops to silence
    if Edge-TTS is unreachable or rate-limited. Returns audio duration > 0 on success, else 0.0.
    """
    if os.name != "nt" or not spoken_text.strip():
        return 0.0

    tmp_dir = tempfile.mkdtemp(prefix="sapi_tts_")
    txt_path = os.path.join(tmp_dir, "speak.txt")
    wav_path = os.path.join(tmp_dir, "speak.wav")
    ps1_path = os.path.join(tmp_dir, "speak.ps1")
    try:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(spoken_text)

        ps_script = f"""
$ErrorActionPreference = 'Stop'
$text = [System.IO.File]::ReadAllText('{txt_path.replace("'", "''")}', [System.Text.Encoding]::UTF8)
$done = $false
try {{
    Add-Type -AssemblyName System.Speech
    $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $voices = $s.GetInstalledVoices()
    if ($voices.Count -gt 0) {{
        $en = $voices | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en*' }} | Select-Object -First 1
        if ($en) {{ $s.SelectVoice($en.VoiceInfo.Name) }}
        $s.Rate = 0
        $s.SetOutputToWaveFile('{wav_path.replace("'", "''")}')
        $s.Speak($text)
        $s.Dispose()
        $done = $true
    }}
}} catch {{
    $done = $false
}}
if (-not $done) {{
    $sp = New-Object -ComObject SAPI.SpVoice
    if ($sp.GetVoices().Count -gt 0) {{
        $fs = New-Object -ComObject SAPI.SpFileStream
        $fs.Open('{wav_path.replace("'", "''")}', 3, $false)
        $sp.AudioOutputStream = $fs
        $sp.Speak($text, 0) | Out-Null
        $fs.Close()
        $done = $true
    }}
}}
if (-not $done) {{ exit 2 }}
"""
        with open(ps1_path, "w", encoding="utf-8") as f:
            f.write(ps_script)

        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            capture_output=True, text=True, timeout=45, check=True,
        )
        if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 512:
            return 0.0

        dur = get_audio_duration(wav_path)
        if dur <= 0.1:
            return 0.0

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        if output_path.lower().endswith(".wav"):
            shutil.copy2(wav_path, output_path)
        else:
            conv = subprocess.run(
                ["ffmpeg", "-y", "-i", wav_path, "-codec:a", "libmp3lame", "-q:a", "4", output_path],
                capture_output=True, timeout=30,
            )
            if conv.returncode != 0 or not os.path.exists(output_path) or os.path.getsize(output_path) < 128:
                shutil.copy2(wav_path, output_path)
        final_dur = get_audio_duration(output_path)
        return final_dur if final_dur > 0.1 else dur
    except Exception as e:
        print(f"[voice] Local SAPI fallback unavailable: {e}", file=sys.stderr)
        return 0.0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _split_long_speech(spoken_text: str, max_chars: int = 240) -> List[str]:
    """Splits long narration cleanly at sentence boundaries so TTS never times out or rejects long SSML."""
    if len(spoken_text) <= max_chars:
        return [spoken_text]
    parts = re.split(r"(?<=[.!?])\s+", spoken_text)
    chunks: List[str] = []
    cur = ""
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if not cur:
            cur = p
        elif len(cur) + 1 + len(p) <= max_chars:
            cur = f"{cur} {p}"
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks or [spoken_text]


def _tts_cache_paths(spoken_text: str, voice: str) -> Tuple[str, str]:
    """Returns deterministic (mp3_path, dur_path) inside TTS_CACHE_DIR."""
    key = hashlib.sha256(f"{voice}:{spoken_text}".encode("utf-8")).hexdigest()[:24]
    return (
        os.path.join(TTS_CACHE_DIR, f"{key}.mp3"),
        os.path.join(TTS_CACHE_DIR, f"{key}.dur"),
    )


async def _save_edge_tts_with_retry(spoken_text: str, output_path: str, voice: str) -> float:
    """Attempts edge-tts synthesis with retries and sentence-chunk fallback for long text."""
    import edge_tts

    for attempt in range(2):
        try:
            communicate = edge_tts.Communicate(spoken_text, voice=voice)
            await asyncio.wait_for(communicate.save(output_path), timeout=25.0)
            dur = get_audio_duration(output_path)
            if dur > 0.1:
                return dur
        except Exception as e:
            if attempt == 1:
                print(f"[voice] edge-tts attempt failed: {e}", file=sys.stderr)
            else:
                await asyncio.sleep(0.5)

    # If a long narration failed as one shot, synthesize sentence-by-sentence and stitch
    chunks = _split_long_speech(spoken_text, max_chars=220)
    if len(chunks) > 1:
        from pydub import AudioSegment
        chunk_dir = tempfile.mkdtemp(prefix="tts_chunks_")
        try:
            combined = AudioSegment.empty()
            for idx, chunk in enumerate(chunks):
                c_path = os.path.join(chunk_dir, f"c_{idx}.mp3")
                communicate = edge_tts.Communicate(chunk, voice=voice)
                await asyncio.wait_for(communicate.save(c_path), timeout=20.0)
                if get_audio_duration(c_path) <= 0.1:
                    return 0.0
                combined += AudioSegment.from_file(c_path)
                if idx < len(chunks) - 1:
                    combined += AudioSegment.silent(duration=120)
            combined.export(output_path, format="mp3", bitrate="192k")
            dur = get_audio_duration(output_path)
            if dur > 0.1:
                return dur
        except Exception as e:
            print(f"[voice] edge-tts chunked fallback failed: {e}", file=sys.stderr)
        finally:
            shutil.rmtree(chunk_dir, ignore_errors=True)
    return 0.0


async def synthesize_speech_async(
    text: str,
    output_path: str,
    voice: str = DEFAULT_VOICE,
    allow_local_fallback: bool = True,
) -> float:
    """
    Synthesizes text into speech audio file using edge-tts (with disk cache),
    falling back to local Windows SAPI spoken audio before silence.
    Returns the duration of the audio in seconds (or 0.0 when allow_local_fallback=False and TTS failed).
    """
    spoken_text = clean_math_for_speech(text)
    if not spoken_text.strip():
        if not allow_local_fallback:
            return 0.0
        generate_fallback_silence_wav(output_path, 1.0)
        return 1.0

    cache_mp3, cache_dur = _tts_cache_paths(spoken_text, voice)
    try:
        if os.path.exists(cache_mp3) and os.path.getsize(cache_mp3) > 0:
            if os.path.abspath(output_path) != os.path.abspath(cache_mp3):
                shutil.copy2(cache_mp3, output_path)
            if os.path.exists(cache_dur):
                with open(cache_dur, "r", encoding="utf-8") as f:
                    dur = float(f.read().strip())
                if dur > 0.1:
                    return dur
            dur = get_audio_duration(output_path)
            if dur > 0.1:
                try:
                    os.makedirs(TTS_CACHE_DIR, exist_ok=True)
                    with open(cache_dur, "w", encoding="utf-8") as f:
                        f.write(f"{dur:.4f}")
                except Exception:
                    pass
                return dur
    except Exception:
        pass

    if _is_tts_network_available():
        dur = await _save_edge_tts_with_retry(spoken_text, output_path, voice)
        if dur > 0.1:
            try:
                os.makedirs(TTS_CACHE_DIR, exist_ok=True)
                tmp_mp3 = f"{cache_mp3}.{os.getpid()}.tmp"
                shutil.copy2(output_path, tmp_mp3)
                os.replace(tmp_mp3, cache_mp3)
                tmp_dur = f"{cache_dur}.{os.getpid()}.tmp"
                with open(tmp_dur, "w", encoding="utf-8") as f:
                    f.write(f"{dur:.4f}")
                os.replace(tmp_dur, cache_dur)
            except Exception:
                pass
            return dur

    if not allow_local_fallback:
        return 0.0

    # Real offline spoken fallback (Windows SAPI) before silence
    sapi_dur = _synthesize_local_sapi(spoken_text, output_path)
    if sapi_dur > 0.1:
        return sapi_dur

    # Final fallback: estimate reading time and generate silence
    words = len(spoken_text.split())
    dur = max(2.0, words * 0.45)
    generate_fallback_silence_wav(output_path, dur)
    return dur


async def _synthesize_scenes_parallel(
    items: List[Tuple[str, str]],
    voice: str = DEFAULT_VOICE,
    max_concurrency: int = 2,
) -> List[float]:
    """Synthesizes (text, output_path) items gently with sequential retry + spoken fallback on failures."""
    sem = asyncio.Semaphore(max(1, max_concurrency))

    async def _run_one(idx: int, text: str, out_path: str) -> float:
        async with sem:
            if idx > 0:
                await asyncio.sleep(0.12)
            return await synthesize_speech_async(text, out_path, voice=voice, allow_local_fallback=False)

    durs = list(await asyncio.gather(*(_run_one(i, t, p) for i, (t, p) in enumerate(items))))

    # Sequential recovery pass (avoids Bing WebSocket concurrency throttling) with SAPI fallback
    for i, (t, p) in enumerate(items):
        if durs[i] <= 0.1 or not os.path.exists(p) or os.path.getsize(p) < 128:
            await asyncio.sleep(0.25)
            durs[i] = await synthesize_speech_async(t, p, voice=voice, allow_local_fallback=True)
    return durs


def _run_coro_sync(coro):
    """Runs an async coroutine cleanly whether or not an event loop is already running."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is not None and loop.is_running():
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    return asyncio.run(coro)


def synthesize_speech(text: str, output_path: str, voice: str = DEFAULT_VOICE) -> float:
    """Synchronous wrapper for synthesize_speech_async (skips asyncio entirely when offline)."""
    spoken_text = clean_math_for_speech(text)
    if not spoken_text.strip():
        generate_fallback_silence_wav(output_path, 1.0)
        return 1.0

    cache_mp3, cache_dur = _tts_cache_paths(spoken_text, voice)
    if os.path.exists(cache_mp3) and os.path.getsize(cache_mp3) > 0:
        if os.path.abspath(output_path) != os.path.abspath(cache_mp3):
            shutil.copy2(cache_mp3, output_path)
        if os.path.exists(cache_dur):
            try:
                with open(cache_dur, "r", encoding="utf-8") as f:
                    d = float(f.read().strip())
                if d > 0.1:
                    return d
            except Exception:
                pass
        d = get_audio_duration(output_path)
        if d > 0.1:
            return d

    if not _is_tts_network_available():
        sapi_dur = _synthesize_local_sapi(spoken_text, output_path)
        if sapi_dur > 0.1:
            return sapi_dur
        dur = max(2.0, len(spoken_text.split()) * 0.45)
        generate_fallback_silence_wav(output_path, dur)
        return dur

    return _run_coro_sync(synthesize_speech_async(text, output_path, voice))


def format_srt_timestamp(seconds: float) -> str:
    """Converts seconds float to SubRip SRT format HH:MM:SS,mmm."""
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        secs += 1
        millis = 0
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def create_srt_file(subtitles: List[Dict[str, Any]], srt_path: str):
    """
    Writes an SRT subtitle file from a list of subtitle chunks:
    Each dict has: {'start': float, 'end': float, 'text': str}
    """
    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, sub in enumerate(subtitles, 1):
            start_str = format_srt_timestamp(sub["start"])
            end_str = format_srt_timestamp(sub["end"])
            text = sub["text"].strip()
            if text:
                f.write(f"{idx}\n{start_str} --> {end_str}\n{text}\n\n")


def build_manim_voiceover_and_srt(
    scenes: List[Dict[str, Any]],
    title: str,
    temp_dir: str,
    intro_delay: float = 2.9,
    transition_dur: float = 1.0,
    outro_dur: float = 3.85,
    bookend_out: Optional[Dict[str, float]] = None,
) -> Tuple[str, str, List[float]]:
    """
    Generates neural voiceovers for intro, each scene, and outro, concatenates them
    with exact Manim timing offsets, and produces a synchronized SRT subtitle file.
    """
    from pydub import AudioSegment

    os.makedirs(temp_dir, exist_ok=True)
    srt_items: List[Dict[str, Any]] = []

    scene_tasks: List[Tuple[str, str]] = []
    for idx, sc in enumerate(scenes):
        narr = sc.get("narration") or sc.get("title") or ""
        audio_file = os.path.join(temp_dir, f"scene_{idx}.mp3")
        scene_tasks.append((narr, audio_file))

    intro_text = f"Visual guide: {title}." if (title and intro_delay >= 2.0) else ""
    outro_text = "Solution complete and verified." if outro_dur >= 2.0 else ""
    intro_file = os.path.join(temp_dir, "intro_voice.mp3")
    outro_file = os.path.join(temp_dir, "outro_voice.mp3")

    all_tasks = list(scene_tasks)
    if intro_text:
        all_tasks.append((intro_text, intro_file))
    if outro_text:
        all_tasks.append((outro_text, outro_file))

    if all_tasks:
        if _is_tts_network_available():
            all_durs = _run_coro_sync(_synthesize_scenes_parallel(all_tasks))
        else:
            all_durs = [synthesize_speech(t, p) for t, p in all_tasks]
    else:
        all_durs = []

    synthesized_durs = all_durs[: len(scene_tasks)]

    # Build intro audio (spoken during Chrome.play_intro)
    actual_intro_delay = intro_delay
    if intro_text:
        try:
            intro_seg = AudioSegment.from_file(intro_file)
            intro_speech_sec = len(intro_seg) / 1000.0
            actual_intro_delay = max(intro_delay, intro_speech_sec + 0.45)
            lead = 0.25
            tail = max(0.0, actual_intro_delay - lead - intro_speech_sec)
            master_audio = (
                AudioSegment.silent(duration=int(round(lead * 1000)))
                + intro_seg
                + AudioSegment.silent(duration=int(round(tail * 1000)))
            )
            clean_intro = clean_math_for_speech(intro_text)
            if clean_intro:
                srt_items.append({
                    "start": round(lead, 2),
                    "end": round(lead + intro_speech_sec, 2),
                    "text": clean_intro,
                })
        except Exception:
            master_audio = AudioSegment.silent(duration=int(round(intro_delay * 1000)))
    else:
        master_audio = AudioSegment.silent(duration=int(round(intro_delay * 1000)))
        if title:
            srt_items.append({
                "start": 0.3,
                "end": max(0.5, intro_delay - 0.2),
                "text": title,
            })

    current_timeline_sec = len(master_audio) / 1000.0
    scene_durations: List[float] = []

    for idx, sc in enumerate(scenes):
        narr = scene_tasks[idx][0]
        audio_file = scene_tasks[idx][1]
        dur = synthesized_durs[idx]

        # In Manim, transition animation takes transition_dur (1.0s).
        # Start speech 0.4s into transition so speech begins as elements appear.
        lead_in_delay = 0.4
        master_audio += AudioSegment.silent(duration=int(round(lead_in_delay * 1000)))
        speech_start_sec = len(master_audio) / 1000.0

        try:
            scene_seg = AudioSegment.from_file(audio_file)
            actual_dur_ms = len(scene_seg)
            master_audio += scene_seg
            speech_dur_sec = actual_dur_ms / 1000.0
        except Exception as e:
            print(f"[voice] Failed to load audio segment for scene {idx}: {e}", file=sys.stderr)
            master_audio += AudioSegment.silent(duration=int(round(dur * 1000)))
            speech_dur_sec = dur

        effective_dur = max(dur, speech_dur_sec)
        scene_durations.append(effective_dur)
        speech_end_sec = speech_start_sec + speech_dur_sec

        clean_text = clean_math_for_speech(narr)
        if clean_text:
            srt_items.append({
                "start": round(speech_start_sec, 2),
                "end": round(speech_end_sec + 0.25, 2),
                "text": clean_text,
            })

        # Scene total time in Manim = transition_dur (1.0) + wait_time (max(effective_dur - 0.5, 2.0))
        wait_time = max(effective_dur - 0.5, 2.0)
        total_scene_time = transition_dur + wait_time

        elapsed_in_scene = lead_in_delay + speech_dur_sec
        remaining_pad = max(0.0, total_scene_time - elapsed_in_scene)
        master_audio += AudioSegment.silent(duration=int(round(remaining_pad * 1000)))
        current_timeline_sec += total_scene_time

    # Spoken outro during Chrome.outro
    actual_outro_dur = outro_dur
    if outro_text:
        try:
            outro_seg = AudioSegment.from_file(outro_file)
            outro_speech_sec = len(outro_seg) / 1000.0
            actual_outro_dur = max(outro_dur, outro_speech_sec + 1.0)
            lead_o = 0.45
            tail_o = max(0.0, actual_outro_dur - lead_o - outro_speech_sec)
            outro_start = len(master_audio) / 1000.0 + lead_o
            master_audio += (
                AudioSegment.silent(duration=int(round(lead_o * 1000)))
                + outro_seg
                + AudioSegment.silent(duration=int(round(tail_o * 1000)))
            )
            srt_items.append({
                "start": round(outro_start, 2),
                "end": round(outro_start + outro_speech_sec, 2),
                "text": outro_text,
            })
        except Exception:
            master_audio += AudioSegment.silent(duration=int(round(outro_dur * 1000)))
    else:
        master_audio += AudioSegment.silent(duration=int(round(outro_dur * 1000)))

    if isinstance(bookend_out, dict):
        bookend_out["intro_delay"] = actual_intro_delay
        bookend_out["outro_dur"] = actual_outro_dur

    master_audio_path = os.path.join(temp_dir, "master_voiceover.mp3")
    master_audio.export(master_audio_path, format="mp3", bitrate="192k")

    srt_path = os.path.join(temp_dir, "captions.srt")
    create_srt_file(srt_items, srt_path)

    return master_audio_path, srt_path, scene_durations


def build_solver_intro_narration(expr: str, op: str = "", method_name: str = "") -> str:
    """Builds the spoken intro text for a solver video."""
    clean_expr = clean_math_for_speech(expr)
    narr_intro = f"Step by step mathematical animation for {clean_expr}."
    if method_name:
        narr_intro += f" Solved using {clean_math_for_speech(method_name)}."
    elif op:
        narr_intro += f" Operation: {op}."
    return narr_intro


async def synthesize_solver_intro_async(
    expr: str, op: str = "", method_name: str = "", temp_dir: Optional[str] = None
) -> Tuple[str, float, str, str]:
    """
    Pre-synthesizes solver intro speech asynchronously so it can run concurrently
    with Manim rendering. Returns (audio_clip_path, dur, narr_intro, temp_dir).
    """
    work_dir = temp_dir or tempfile.mkdtemp(prefix="voice_solver_")
    os.makedirs(work_dir, exist_ok=True)
    narr_intro = build_solver_intro_narration(expr, op, method_name)
    audio_clip = os.path.join(work_dir, "speech.mp3")
    dur = await synthesize_speech_async(narr_intro, audio_clip)
    return audio_clip, dur, narr_intro, work_dir


def add_voice_to_video_file(
    video_path: str,
    expr: str,
    op: str = "",
    method_name: str = "",
    pre_synthesized: Optional[Tuple[str, float, str, str]] = None,
) -> bool:
    """Adds a clear neural narration intro and explanation to any rendered math video file."""
    if not os.path.exists(video_path):
        return False
    from pydub import AudioSegment

    owns_temp = pre_synthesized is None
    if pre_synthesized is not None:
        audio_clip, dur, narr_intro, temp_dir = pre_synthesized
    else:
        narr_intro = build_solver_intro_narration(expr, op, method_name)
        temp_dir = tempfile.mkdtemp(prefix="voice_solver_")
        audio_clip = os.path.join(temp_dir, "speech.mp3")
        dur = synthesize_speech(narr_intro, audio_clip)

    try:
        # Determine video duration using ffprobe
        video_dur = get_audio_duration(video_path)
        if video_dur <= 0:
            video_dur = 15.0

        # Build full audio segment: 2.0s intro delay, then speech, then pad up to video_dur
        full_audio = AudioSegment.silent(duration=2000)
        try:
            speech_seg = AudioSegment.from_file(audio_clip)
            full_audio += speech_seg
        except Exception:
            full_audio += AudioSegment.silent(duration=int(dur * 1000))

        remaining = max(500, int((video_dur * 1000) - len(full_audio)))
        full_audio += AudioSegment.silent(duration=remaining)

        master_path = os.path.join(temp_dir, "master.mp3")
        full_audio.export(master_path, format="mp3", bitrate="192k")

        # Subtitle file for intro
        srt_path = os.path.join(temp_dir, "captions.srt")
        create_srt_file([{
            "start": 2.0,
            "end": min(video_dur - 0.5, 2.0 + dur),
            "text": narr_intro
        }], srt_path)

        success = mux_video_and_audio(video_path, master_path, video_path, srt_path=srt_path)
        return success
    except Exception as e:
        print(f"[voice] add_voice_to_video_file error: {e}", file=sys.stderr)
        return False
    finally:
        if owns_temp or temp_dir:
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass



def mux_video_and_audio(
    video_path: str,
    audio_path: str,
    output_path: str,
    srt_path: Optional[str] = None
) -> bool:
    """
    Combines video and audio into a single MP4 using FFmpeg.
    Optionally burns in or embeds subtitles.
    """
    if not os.path.exists(video_path):
        print(f"[voice] Video file {video_path} does not exist.", file=sys.stderr)
        return False
    if not os.path.exists(audio_path):
        print(f"[voice] Audio file {audio_path} does not exist.", file=sys.stderr)
        return False

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    temp_out = output_path + ".muxing.mp4"

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
    ]

    has_srt = bool(srt_path and os.path.exists(srt_path))
    if has_srt:
        cmd.extend(["-i", srt_path])

    cmd.extend([
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
    ])

    if has_srt:
        cmd.extend([
            "-c:s", "mov_text",
            "-metadata:s:s:0", "language=eng",
            "-metadata:s:s:0", "title=English Captions",
        ])

    cmd.extend([
        "-movflags", "+faststart",
        temp_out
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=180)
        if os.path.exists(temp_out) and os.path.getsize(temp_out) > 0:
            if os.path.exists(output_path):
                os.remove(output_path)
            os.rename(temp_out, output_path)
            print(f"[voice] Successfully muxed video and audio into {output_path}")
            return True
        return False
    except subprocess.CalledProcessError as e:
        print(f"[voice] FFmpeg mux error: {e.stderr}", file=sys.stderr)
        if os.path.exists(temp_out):
            os.remove(temp_out)
        return False


def synthesize_cached_clip(text: str, voice: str = DEFAULT_VOICE) -> Tuple[str, float]:
    """
    Synthesizes (or retrieves from TTS_CACHE_DIR) an audio clip for `text`
    and returns (audio_path, duration_sec). Never raises; falls back cleanly
    without caching silent placeholders into TTS_CACHE_DIR.
    """
    spoken_text = clean_math_for_speech(text)
    if not spoken_text.strip():
        return "", 0.0

    cache_mp3, cache_dur = _tts_cache_paths(spoken_text, voice)
    if os.path.exists(cache_mp3) and os.path.getsize(cache_mp3) > 0:
        dur = 0.0
        if os.path.exists(cache_dur):
            try:
                with open(cache_dur, "r", encoding="utf-8") as f:
                    dur = float(f.read().strip())
            except Exception:
                dur = 0.0
        if dur <= 0.1:
            dur = get_audio_duration(cache_mp3)
        return cache_mp3, max(0.5, float(dur))

    key_base = os.path.splitext(cache_mp3)[0]
    sapi_mp3 = f"{key_base}_sapi.mp3"
    sapi_dur = f"{key_base}_sapi.dur"

    os.makedirs(TTS_CACHE_DIR, exist_ok=True)
    if _is_tts_network_available():
        tmp_out = os.path.join(tempfile.gettempdir(), f"tts_tmp_{os.getpid()}.mp3")
        dur = synthesize_speech(text, tmp_out, voice=voice)
        if os.path.exists(cache_mp3) and os.path.getsize(cache_mp3) > 0:
            if os.path.exists(tmp_out):
                try:
                    os.remove(tmp_out)
                except Exception:
                    pass
            return cache_mp3, max(0.5, float(dur))
        if os.path.exists(tmp_out):
            try:
                os.remove(tmp_out)
            except Exception:
                pass

    if os.path.exists(sapi_mp3) and os.path.getsize(sapi_mp3) > 0:
        d = 0.0
        if os.path.exists(sapi_dur):
            try:
                with open(sapi_dur, "r", encoding="utf-8") as f:
                    d = float(f.read().strip())
            except Exception:
                d = 0.0
        if d <= 0.1:
            d = get_audio_duration(sapi_mp3)
        if d > 0.1:
            return sapi_mp3, max(0.5, float(d))

    tmp_sapi = os.path.join(tempfile.gettempdir(), f"sapi_tmp_{os.getpid()}.mp3")
    sd = _synthesize_local_sapi(spoken_text, tmp_sapi)
    if sd > 0.1 and os.path.exists(tmp_sapi) and os.path.getsize(tmp_sapi) > 0:
        try:
            shutil.copy2(tmp_sapi, sapi_mp3)
            with open(sapi_dur, "w", encoding="utf-8") as f:
                f.write(f"{sd:.4f}")
            os.remove(tmp_sapi)
            return sapi_mp3, max(0.5, float(sd))
        except Exception:
            if os.path.exists(tmp_sapi):
                return tmp_sapi, max(0.5, float(sd))

    words = len(spoken_text.split())
    return "", max(1.6, words * 0.42)


def apply_timeline_voiceover(video_path: str, timeline_path: str, voice: str = DEFAULT_VOICE) -> bool:
    """
    Mixes per-step narration clips from `timeline_path` (JSON list of
    {'start': float, 'end': float, 'text': str, 'audio_path': str}) onto `video_path`
    with synchronized SRT subtitles.
    """
    import json
    from pydub import AudioSegment

    if not os.path.exists(video_path) or not os.path.exists(timeline_path):
        return False

    try:
        with open(timeline_path, "r", encoding="utf-8") as f:
            events = json.load(f)
    except Exception as e:
        print(f"[voice] Failed to read timeline {timeline_path}: {e}", file=sys.stderr)
        return False

    if not isinstance(events, list) or not events:
        return False

    temp_dir = tempfile.mkdtemp(prefix="voice_timeline_")
    try:
        video_dur = get_audio_duration(video_path)
        if video_dur <= 0:
            last_end = max(float(ev.get("end", 0.0)) for ev in events)
            video_dur = max(last_end + 1.0, 8.0)

        total_ms = int(round(video_dur * 1000)) + 250
        master_audio = AudioSegment.silent(duration=total_ms)
        srt_items: List[Dict[str, Any]] = []

        # Synthesize any missing clips (Edge-TTS with local Windows SAPI spoken fallback)
        missing: List[Tuple[int, str, str]] = []
        for idx, ev in enumerate(events):
            ap = str(ev.get("audio_path") or "")
            txt = str(ev.get("text") or "").strip()
            if txt and (not ap or not os.path.exists(ap)):
                out_clip = os.path.join(temp_dir, f"seg_{idx}.mp3")
                missing.append((idx, txt, out_clip))
        if missing:
            if _is_tts_network_available():
                _run_coro_sync(_synthesize_scenes_parallel([(t, p) for _, t, p in missing], voice=voice))
            else:
                for _, t, p in missing:
                    synthesize_speech(t, p, voice=voice)
            for idx, _, out_clip in missing:
                if os.path.exists(out_clip):
                    events[idx]["audio_path"] = out_clip

        cursor_ms = 0
        for ev in events:
            txt = str(ev.get("text") or "").strip()
            ap = str(ev.get("audio_path") or "")
            start_sec = max(0.0, float(ev.get("start", 0.0)))
            pos_ms = max(cursor_ms, int(round(start_sec * 1000)))

            seg_dur_sec = 0.0
            if ap and os.path.exists(ap):
                try:
                    seg = AudioSegment.from_file(ap)
                    seg_dur_sec = len(seg) / 1000.0
                    # Extend master_audio if clip slightly exceeds tail
                    if pos_ms + len(seg) > len(master_audio):
                        master_audio += AudioSegment.silent(duration=(pos_ms + len(seg) - len(master_audio) + 150))
                    master_audio = master_audio.overlay(seg, position=pos_ms)
                    cursor_ms = pos_ms + len(seg) + 120
                except Exception as e:
                    print(f"[voice] Segment load error ({ap}): {e}", file=sys.stderr)

            clean_txt = clean_math_for_speech(txt)
            if clean_txt:
                s_start = pos_ms / 1000.0
                s_end = max(s_start + seg_dur_sec, float(ev.get("end", s_start + 2.0)))
                srt_items.append({
                    "start": round(s_start, 2),
                    "end": round(s_end, 2),
                    "text": clean_txt,
                })

        master_mp3 = os.path.join(temp_dir, "timeline_master.mp3")
        master_audio.export(master_mp3, format="mp3", bitrate="192k")

        srt_path = os.path.join(temp_dir, "captions.srt")
        create_srt_file(srt_items, srt_path)

        return mux_video_and_audio(video_path, master_mp3, video_path, srt_path=srt_path)
    except Exception as e:
        print(f"[voice] apply_timeline_voiceover error: {e}", file=sys.stderr)
        return False
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
