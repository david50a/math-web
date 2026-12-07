import React from "react";
import { HelpCircle, Layers, Play } from "lucide-react";
import { KatexMath } from "../Whiteboard";
import type { VideoSceneSummary } from "./types";

interface SceneNavigationProps {
  scenes: VideoSceneSummary[];
  activeSceneId?: string | null;
  language: "en" | "he";
  onSelectScene: (scene: VideoSceneSummary) => void;
  onAskAboutScene: (scene: VideoSceneSummary) => void;
  isLight?: boolean;
}

function fmtSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export const SceneNavigation: React.FC<SceneNavigationProps> = ({
  scenes,
  activeSceneId,
  language,
  onSelectScene,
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
          <Layers className="w-3.5 h-3.5 text-sky-400" />
          Scene Chapters ({scenes.length})
        </h4>
        <span className="text-[10px] opacity-55">Click equation to ask why</span>
      </div>

      <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
        {scenes.map((sc) => {
          const isActive = sc.scene_id === activeSceneId;
          return (
            <div
              key={sc.scene_id}
              dir={isRtl ? "rtl" : "ltr"}
              className={`rounded-xl border p-3 transition-all ${
                isActive
                  ? isLight
                    ? "bg-blue-50 border-blue-400 shadow-xs"
                    : "bg-sky-500/15 border-sky-400/60"
                  : isLight
                    ? "bg-slate-50 border-slate-200 hover:border-slate-300"
                    : "bg-white/[0.02] border-white/10 hover:bg-white/[0.06]"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onSelectScene(sc)}
                  className="flex-1 text-left cursor-pointer group"
                >
                  <div className="flex items-center gap-2">
                    <span className="px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-300 font-mono text-[10px] font-bold">
                      {sc.order}
                    </span>
                    <span className="text-xs font-bold group-hover:text-sky-300 transition-colors">
                      {sc.title}
                    </span>
                  </div>
                  <div className="text-[10px] font-mono opacity-60 mt-1 flex items-center gap-2">
                    <span className="flex items-center gap-1">
                      <Play className="w-2.5 h-2.5" />
                      {fmtSec(sc.start_time_sec)}
                    </span>
                    <span>•</span>
                    <span>{sc.duration_sec.toFixed(1)}s</span>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => onAskAboutScene(sc)}
                  title="Ask: Why did we do this?"
                  className="px-2 py-1 rounded-lg border border-amber-400/40 bg-amber-500/10 hover:bg-amber-500/25 text-amber-300 text-[10px] font-semibold flex items-center gap-1 shrink-0 cursor-pointer transition-colors"
                >
                  <HelpCircle className="w-3 h-3" />
                  Why?
                </button>
              </div>

              {sc.formula_latex && (
                <button
                  type="button"
                  onClick={() => onAskAboutScene(sc)}
                  dir="ltr"
                  title="Click this equation to ask why we performed this step"
                  className={`mt-2 w-full rounded-lg px-2.5 py-1.5 text-center overflow-x-auto border transition-colors cursor-pointer ${
                    isLight
                      ? "bg-white border-slate-200 hover:border-blue-400"
                      : "bg-black/40 border-white/10 hover:border-sky-400/50"
                  }`}
                >
                  <KatexMath math={sc.formula_latex} />
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default SceneNavigation;
