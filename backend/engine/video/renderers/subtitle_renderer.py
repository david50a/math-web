"""
Subtitle Renderer (SRT, WebVTT, ASS) with English LTR & Hebrew RTL Support
==========================================================================

Generates clean, synchronized subtitle files directly from audio-aligned
`SubtitleEntry` items. Applies Unicode directional control characters for
Hebrew right-to-left playback in browsers, players, and FFmpeg ASS burn-in.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List

from ..models.scene_schema import SceneScript, SubtitleEntry

_HEBREW_RE = re.compile(r"[\u0590-\u05FF]")
_RLE = "\u202b"  # Right-to-Left Embedding
_PDF = "\u202c"  # Pop Directional Formatting
_RLM = "\u200f"  # Right-to-Left Mark


def _is_rtl_text(text: str, explicit_rtl: bool = False) -> bool:
    return explicit_rtl or bool(_HEBREW_RE.search(text or ""))


def format_rtl_caption(text: str, rtl: bool = False) -> str:
    """Wraps Hebrew/RTL lines with Unicode RLE/PDF markers so punctuation stays aligned."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return ""
    if _is_rtl_text(clean, rtl):
        return f"{_RLE}{clean}{_RLM}{_PDF}"
    return clean


def _fmt_srt_ts(seconds: float) -> str:
    sec = max(0.0, float(seconds))
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    secs = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        secs += 1
        ms = 0
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _fmt_vtt_ts(seconds: float) -> str:
    return _fmt_srt_ts(seconds).replace(",", ".")


def _fmt_ass_ts(seconds: float) -> str:
    sec = max(0.0, float(seconds))
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    secs = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        secs += 1
        cs = 0
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


class SubtitleRenderer:
    """Exports synchronized SRT, WebVTT, and styled ASS subtitle files."""

    def collect_entries(self, script: SceneScript) -> List[SubtitleEntry]:
        entries: List[SubtitleEntry] = []
        for scene in script.scenes:
            entries.extend(scene.subtitles)
        entries.sort(key=lambda e: (e.start_sec, e.end_sec))
        return entries

    def write_srt(self, entries: List[SubtitleEntry], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines: List[str] = []
        for idx, item in enumerate(entries, start=1):
            caption = format_rtl_caption(item.text, rtl=item.rtl)
            if not caption:
                continue
            lines.append(f"{idx}\n{_fmt_srt_ts(item.start_sec)} --> {_fmt_srt_ts(item.end_sec)}\n{caption}\n")
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def write_vtt(self, entries: List[SubtitleEntry], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines: List[str] = ["WEBVTT", ""]
        for idx, item in enumerate(entries, start=1):
            caption = format_rtl_caption(item.text, rtl=item.rtl)
            if not caption:
                continue
            lines.append(f"{idx}\n{_fmt_vtt_ts(item.start_sec)} --> {_fmt_vtt_ts(item.end_sec)}\n{caption}\n")
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def write_ass(
        self,
        entries: List[SubtitleEntry],
        output_path: Path,
        width: int = 1920,
        height: int = 1080,
        language: str = "en",
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        is_vertical = height > width
        font_size = max(24, int(height * (0.026 if is_vertical else 0.038)))
        margin_v = int(height * (0.08 if is_vertical else 0.055))
        margin_h = int(width * 0.06)
        encoding = 177 if language == "he" else 1  # 177 = Hebrew codepage hint for libass

        header = (
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            f"PlayResX: {width}\n"
            f"PlayResY: {height}\n"
            "ScaledBorderAndShadow: yes\n"
            "\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Default,Arial,{font_size},&H00F8FAFC,&H0038BDF8,&H000B0F17,&HA00B0F17,"
            f"0,0,0,0,100,100,0,0,3,2,0,2,{margin_h},{margin_h},{margin_v},{encoding}\n"
            "\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )

        event_lines: List[str] = []
        for item in entries:
            caption = format_rtl_caption(item.text, rtl=(item.rtl or language == "he"))
            if not caption:
                continue
            escaped = caption.replace("\\", r"\\").replace("{", "(").replace("}", ")")
            event_lines.append(
                f"Dialogue: 0,{_fmt_ass_ts(item.start_sec)},{_fmt_ass_ts(item.end_sec)},Default,,0,0,0,,{escaped}"
            )

        output_path.write_text(header + "\n".join(event_lines) + "\n", encoding="utf-8")
        return output_path

    def render_all(self, script: SceneScript, output_dir: Path) -> Dict[str, str]:
        entries = self.collect_entries(script)
        srt_p = self.write_srt(entries, output_dir / "subtitles.srt")
        vtt_p = self.write_vtt(entries, output_dir / "subtitles.vtt")
        ass_p = self.write_ass(
            entries,
            output_dir / "subtitles.ass",
            width=script.width,
            height=script.height,
            language=script.language,
        )
        return {
            "srt": str(srt_p),
            "vtt": str(vtt_p),
            "ass": str(ass_p),
        }
