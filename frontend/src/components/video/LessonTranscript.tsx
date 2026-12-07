import React from "react";
import { FileText, HelpCircle } from "lucide-react";
import type { VideoSceneSummary } from "./types";

interface LessonTranscriptProps {
  scenes: VideoSceneSummary[];
  activeSceneId?: string | null;
  language: "en" | "he";
  onSeekToScene: (scene: VideoSceneSummary) => void;
  onAskAboutScene: (scene: VideoSceneSummary) => void;
  isLight?: boolean;
}

function fmtSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const LessonTranscript: React.FC<LessonTranscriptProps> = ({
  scenes,
  activeSceneId,
  language,
  onSeekToScene,
  onAskAboutScene,
  isLight = false,
}) => {
  const isRtl = language === "he";

  return (
    <div
      className={`rounded-2xl border p-4 space-y-3 backdrop-blur-md ${
        isLight ? "bg-white border-slate-200 text-slate-900" : "bg-white/[0.03] border-white/10 text-white"
      }`}
    >
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-mono uppercase tracking-widest opacity-75 flex items-center gap-2">
          <FileText className="w-3.5 h-3.5 text-purple-400" />
          Teacher Transcript
        </h4>
        <span className="text-[10px] font-mono opacity-55">
          {isRtl ? "עברית (RTL)" : "English"}
        </span>
      </div>

      <div className="space-y-2.5 max-h-[340px] overflow-y-auto pr-1" dir={isRtl ? "rtl" : "ltr"}>
        {scenes.map((sc) => {
          const isActive = sc.scene_id === activeSceneId;
          return (
            <div
              key={sc.scene_id}
              className={`rounded-xl p-3 border transition-all ${
                isActive
                  ? isLight
                    ? "bg-purple-50 border-purple-300"
                    : "bg-purple-500/15 border-purple-400/50"
                  : isLight
                    ? "bg-slate-50 border-slate-200"
                    : "bg-white/[0.02] border-white/5"
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-1">
                <button
                  type="button"
                  onClick={() => onSeekToScene(sc)}
                  className="text-[11px] font-mono text-sky-400 hover:underline cursor-pointer"
                >
                  [{fmtSec(sc.start_time_sec)}] {sc.title}
                </button>
                <button
                  type="button"
                  onClick={() => onAskAboutScene(sc)}
                  className="text-[10px] opacity-70 hover:opacity-100 hover:text-amber-300 flex items-center gap-1 cursor-pointer"
                >
                  <HelpCircle className="w-3 h-3" />
                  Ask
                </button>
              </div>
              <p className="text-xs leading-relaxed opacity-90">{sc.narration}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default LessonTranscript;
