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
    (r"_([0-9a-zA-Z])", r" sub \1"),
    (r"=", " equals "),
    (r"\+", " plus "),
    (r"(?<=\d)-(?=\d)", " minus "),
    (r"(?<=\w)-(?=\w)", " minus "),
    (r"/", " divided by "),
    (r"\*", " times "),
    (r"%", " percent"),
]


def clean_math_for_speech(text: str) -> str:
    """Translates mathematical notations and LaTeX equations into natural, spoken English."""
    if not text:
        return ""
    
    # Remove raw dollar signs
    cleaned = text.replace("$", " ")
    
    # Apply LaTeX math replacements
    for pattern, repl in MATH_SPEECH_REPLACEMENTS:
        cleaned = re.sub(pattern, repl, cleaned)
        
    # Remove remaining backslashes and brackets
    cleaned = re.sub(r"\\[a-zA-Z]+", " ", cleaned)
    cleaned = cleaned.replace("{", " ").replace("}", " ")
    cleaned = cleaned.replace("\\", " ")
    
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


def _tts_cache_paths(spoken_text: str, voice: str) -> Tuple[str, str]:
    """Returns deterministic (mp3_path, dur_path) inside TTS_CACHE_DIR."""
    key = hashlib.sha256(f"{voice}:{spoken_text}".encode("utf-8")).hexdigest()[:24]
    return (
        os.path.join(TTS_CACHE_DIR, f"{key}.mp3"),
        os.path.join(TTS_CACHE_DIR, f"{key}.dur"),
    )


async def synthesize_speech_async(text: str, output_path: str, voice: str = DEFAULT_VOICE) -> float:
    """
    Synthesizes text into speech audio file using edge-tts (with disk cache).
    Returns the duration of the audio in seconds.
    """
    spoken_text = clean_math_for_speech(text)
    if not spoken_text.strip():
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

    try:
        import edge_tts
        communicate = edge_tts.Communicate(spoken_text, voice=voice)
        await communicate.save(output_path)
        dur = get_audio_duration(output_path)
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
    except Exception as e:
        print(f"[voice] edge-tts error (will fallback): {e}", file=sys.stderr)

    # Fallback: estimate reading time and generate silence
    words = len(spoken_text.split())
    dur = max(2.0, words * 0.45)
    generate_fallback_silence_wav(output_path, dur)
    return dur


async def _synthesize_scenes_parallel(
    items: List[Tuple[str, str]],
    voice: str = DEFAULT_VOICE,
    max_concurrency: int = 6,
) -> List[float]:
    """Synthesizes (text, output_path) items concurrently using bounded semaphore."""
    sem = asyncio.Semaphore(max(1, max_concurrency))

    async def _run_one(text: str, out_path: str) -> float:
        async with sem:
            return await synthesize_speech_async(text, out_path, voice=voice)

    return list(await asyncio.gather(*(_run_one(t, p) for t, p in items)))


def _run_coro_sync(coro):
    """Runs an async coroutine cleanly whether or not an event loop is already running."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coro).result()
        return loop.run_until_complete(coro)
    except Exception:
        return asyncio.run(coro)


def synthesize_speech(text: str, output_path: str, voice: str = DEFAULT_VOICE) -> float:
    """Synchronous wrapper for synthesize_speech_async."""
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
    intro_delay: float = 2.8,
    transition_dur: float = 1.0,
    outro_dur: float = 3.8
) -> Tuple[str, str, List[float]]:
    """
    Generates neural voiceovers for each scene, concatenates them with exact Manim
    timing offsets, and produces a synchronized SRT subtitle file.
    
    Returns:
        (master_audio_path, srt_path, scene_durations)
    """
    from pydub import AudioSegment

    os.makedirs(temp_dir, exist_ok=True)
    master_audio = AudioSegment.silent(duration=int(intro_delay * 1000))
    srt_items: List[Dict[str, Any]] = []

    # Title subtitle during intro
    if title:
        srt_items.append({
            "start": 0.3,
            "end": intro_delay - 0.2,
            "text": title
        })

    current_timeline_sec = intro_delay
    scene_durations: List[float] = []

    scene_tasks: List[Tuple[str, str]] = []
    for idx, sc in enumerate(scenes):
        narr = sc.get("narration") or sc.get("title") or ""
        audio_file = os.path.join(temp_dir, f"scene_{idx}.mp3")
        scene_tasks.append((narr, audio_file))

    if scene_tasks:
        synthesized_durs = _run_coro_sync(_synthesize_scenes_parallel(scene_tasks))
    else:
        synthesized_durs = []

    for idx, sc in enumerate(scenes):
        narr = scene_tasks[idx][0]
        audio_file = scene_tasks[idx][1]
        dur = synthesized_durs[idx]
        scene_durations.append(dur)
        
        # In Manim, transition animation takes transition_dur (1.0s).
        # We start speech 0.4s into transition so speech begins as elements appear.
        lead_in_delay = 0.4
        master_audio += AudioSegment.silent(duration=int(lead_in_delay * 1000))
        speech_start_sec = current_timeline_sec + lead_in_delay

        # Load scene speech audio
        try:
            scene_seg = AudioSegment.from_file(audio_file)
            actual_dur_ms = len(scene_seg)
            master_audio += scene_seg
            speech_dur_sec = actual_dur_ms / 1000.0
        except Exception as e:
            print(f"[voice] Failed to load audio segment for scene {idx}: {e}", file=sys.stderr)
            master_audio += AudioSegment.silent(duration=int(dur * 1000))
            speech_dur_sec = dur

        speech_end_sec = speech_start_sec + speech_dur_sec

        # Subtitle entry for this scene
        clean_text = clean_math_for_speech(narr)
        if clean_text:
            srt_items.append({
                "start": round(speech_start_sec, 2),
                "end": round(speech_end_sec + 0.3, 2),
                "text": clean_text
            })

        # Scene total time in Manim = transition_dur (1.0) + wait_time (max(dur - 0.5, 2.0))
        wait_time = max(dur - 0.5, 2.0)
        total_scene_time = transition_dur + wait_time
        
        # Pad remaining time in scene so timeline matches exactly
        elapsed_in_scene = lead_in_delay + speech_dur_sec
        remaining_pad = max(0.0, total_scene_time - elapsed_in_scene)
        master_audio += AudioSegment.silent(duration=int(remaining_pad * 1000))
        
        current_timeline_sec += total_scene_time

    # Outro padding
    master_audio += AudioSegment.silent(duration=int(outro_dur * 1000))
    if title:
        srt_items.append({
            "start": current_timeline_sec + 0.3,
            "end": current_timeline_sec + outro_dur - 0.5,
            "text": "Solution Verified."
        })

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
