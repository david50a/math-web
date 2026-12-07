import React from "react";
import {
  Globe,
  GraduationCap,
  Monitor,
  Palette,
  Smartphone,
  Sparkles,
  Subtitles,
  Crown,
} from "lucide-react";
import type {
  ExplanationLevel,
  VideoFormat,
  VideoGenerationSettings,
  VideoLanguage,
  VideoQuality,
} from "./types";

interface VideoSettingsProps {
  settings: VideoGenerationSettings;
  onChange: (next: VideoGenerationSettings) => void;
  isPremium: boolean;
  disabled?: boolean;
  isLight?: boolean;
  isChalkboard?: boolean;
}

const LEVELS: Array<{ id: ExplanationLevel; label: string; hint: string }> = [
  { id: "beginner", label: "Beginner", hint: "Gentle pace + prior concepts" },
  { id: "intermediate", label: "Intermediate", hint: "Clear step-by-step flow" },
  { id: "advanced", label: "Advanced", hint: "Concise key transformations" },
  { id: "detailed", label: "Detailed", hint: "Deep proofs & checks" },
];

const STYLES: Array<{ id: VideoGenerationSettings["style"]; label: string; swatch: string }> = [
  { id: "executive", label: "Executive Graphite", swatch: "bg-blue-500" },
  { id: "thetawise_dark", label: "QED Dark", swatch: "bg-sky-400" },
  { id: "chalkboard", label: "Chalk & Scholar", swatch: "bg-amber-400" },
  { id: "blueprint", label: "Blueprint", swatch: "bg-cyan-400" },
  { id: "light_academic", label: "Academic Slate", swatch: "bg-indigo-400" },
];

export const VideoSettings: React.FC<VideoSettingsProps> = ({
  settings,
  onChange,
  isPremium,
  disabled = false,
  isLight = false,
  isChalkboard = false,
}) => {
  const cardBg = isLight
    ? "bg-white border-slate-200 text-slate-900"
    : isChalkboard
      ? "bg-[#0d1a14]/90 border-amber-900/40 text-amber-50"
      : "bg-white/[0.03] border-white/10 text-white";

  const pillInactive = isLight
    ? "bg-slate-100 hover:bg-slate-200 text-slate-700 border-slate-200"
    : "bg-white/5 hover:bg-white/10 text-white/75 border-white/10";

  const pillActive = isChalkboard
    ? "bg-amber-500/20 text-amber-200 border-amber-400/60"
    : isLight
      ? "bg-blue-600 text-white border-blue-600"
      : "bg-sky-500/20 text-sky-200 border-sky-400/60";

  const update = <K extends keyof VideoGenerationSettings>(key: K, value: VideoGenerationSettings[K]) => {
    onChange({ ...settings, [key]: value });
  };

  return (
    <div className={`rounded-2xl border p-5 space-y-5 backdrop-blur-md ${cardBg}`}>
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-mono uppercase tracking-widest opacity-80 flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5 text-sky-400" />
          Lesson Configuration
        </h3>
        <span className="text-[11px] opacity-60">
          {settings.video_format === "landscape" ? "16:9 Landscape" : "9:16 Vertical"}
        </span>
      </div>

      {/* Explanation Level */}
      <div>
        <label className="text-[11px] font-mono uppercase tracking-wider opacity-70 flex items-center gap-1.5 mb-2">
          <GraduationCap className="w-3.5 h-3.5" />
          Explanation Level
        </label>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {LEVELS.map((lvl) => (
            <button
              key={lvl.id}
              type="button"
              disabled={disabled}
              onClick={() => update("explanation_level", lvl.id)}
              className={`p-2.5 rounded-xl border text-left transition-all cursor-pointer disabled:opacity-50 ${
                settings.explanation_level === lvl.id ? pillActive : pillInactive
              }`}
            >
              <div className="text-xs font-bold">{lvl.label}</div>
              <div className="text-[10px] opacity-70 mt-0.5 leading-snug">{lvl.hint}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Language + Video Format */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="text-[11px] font-mono uppercase tracking-wider opacity-70 flex items-center gap-1.5 mb-2">
            <Globe className="w-3.5 h-3.5" />
            Narration & Subtitles Language
          </label>
          <div className="grid grid-cols-2 gap-2">
            {(
              [
                { id: "en", label: "English" },
                { id: "he", label: "עברית (RTL)" },
              ] as Array<{ id: VideoLanguage; label: string }>
            ).map((lang) => (
              <button
                key={lang.id}
                type="button"
                disabled={disabled}
                onClick={() => update("language", lang.id)}
                className={`py-2 px-3 rounded-xl border text-xs font-semibold transition-all cursor-pointer disabled:opacity-50 ${
                  settings.language === lang.id ? pillActive : pillInactive
                }`}
              >
                {lang.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-[11px] font-mono uppercase tracking-wider opacity-70 flex items-center gap-1.5 mb-2">
            <Monitor className="w-3.5 h-3.5" />
            Video Format
          </label>
          <div className="grid grid-cols-2 gap-2">
            {(
              [
                { id: "landscape", label: "1920×1080", icon: Monitor },
                { id: "vertical", label: "1080×1920", icon: Smartphone },
              ] as Array<{ id: VideoFormat; label: string; icon: React.ComponentType<{ className?: string }> }>
            ).map((fmt) => {
              const Icon = fmt.icon;
              return (
                <button
                  key={fmt.id}
                  type="button"
                  disabled={disabled}
                  onClick={() => update("video_format", fmt.id)}
                  className={`py-2 px-3 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition-all cursor-pointer disabled:opacity-50 ${
                    settings.video_format === fmt.id ? pillActive : pillInactive
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {fmt.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Quality & Visual Theme */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="text-[11px] font-mono uppercase tracking-wider opacity-70 block mb-2">
            Export Quality
          </label>
          <div className="grid grid-cols-3 gap-2">
            {(["low", "medium", "high"] as VideoQuality[]).map((q) => {
              const locked = q === "high" && !isPremium;
              return (
                <button
                  key={q}
                  type="button"
                  disabled={disabled}
                  onClick={() => update("quality", q)}
                  className={`py-2 px-2.5 rounded-xl border text-xs font-semibold capitalize flex items-center justify-center gap-1 transition-all cursor-pointer disabled:opacity-50 ${
                    settings.quality === q ? pillActive : pillInactive
                  }`}
                >
                  {q}
                  {locked && <Crown className="w-3 h-3 text-amber-400" />}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <label className="text-[11px] font-mono uppercase tracking-wider opacity-70 flex items-center gap-1.5 mb-2">
            <Palette className="w-3.5 h-3.5" />
            Visual Style
          </label>
          <div className="grid grid-cols-2 gap-2">
            {STYLES.map((st) => (
              <button
                key={st.id}
                type="button"
                disabled={disabled}
                onClick={() => update("style", st.id)}
                className={`py-1.5 px-2.5 rounded-xl border text-[11px] font-semibold flex items-center gap-2 transition-all cursor-pointer disabled:opacity-50 ${
                  settings.style === st.id ? pillActive : pillInactive
                }`}
              >
                <span className={`w-2.5 h-2.5 rounded-full ${st.swatch}`} />
                <span className="truncate">{st.label}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Subtitles & Hybrid Renderer toggles */}
      <div className="flex flex-wrap items-center gap-4 pt-1 border-t border-white/10">
        <label className="flex items-center gap-2 text-xs cursor-pointer select-none">
          <input
            type="checkbox"
            checked={settings.burn_subtitles}
            disabled={disabled}
            onChange={(e) => update("burn_subtitles", e.target.checked)}
            className="rounded accent-sky-400"
          />
          <Subtitles className="w-3.5 h-3.5 opacity-70" />
          <span>Burn subtitles into MP4</span>
        </label>

        <label className="flex items-center gap-2 text-xs cursor-pointer select-none">
          <input
            type="checkbox"
            checked={settings.enable_remotion}
            disabled={disabled}
            onChange={(e) => update("enable_remotion", e.target.checked)}
            className="rounded accent-purple-400"
          />
          <span>Use Remotion motion-graphics intro (when available)</span>
        </label>
      </div>
    </div>
  );
};

export default VideoSettings;
