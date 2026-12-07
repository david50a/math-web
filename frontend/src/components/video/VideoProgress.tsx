import React from "react";
import { AlertCircle, CheckCircle2, Loader2, XCircle } from "lucide-react";
import type { VideoJobData } from "./types";

interface VideoProgressProps {
  job: VideoJobData;
  onCancel?: () => void;
  onRetry?: () => void;
  isLight?: boolean;
}

const STAGES: Array<{ key: string; label: string; match: string[] }> = [
  { key: "solving", label: "Solving", match: ["queued", "solving"] },
  { key: "planning", label: "Planning", match: ["planning"] },
  { key: "audio", label: "Voice & Sync", match: ["generating_audio", "synchronizing"] },
  { key: "rendering", label: "Animating", match: ["rendering_math", "rendering_motion"] },
  { key: "composing", label: "Composing", match: ["composing"] },
  { key: "completed", label: "Ready", match: ["completed"] },
];

const STAGE_ORDER: Record<string, number> = {
  queued: 0,
  solving: 0,
  planning: 1,
  generating_audio: 2,
  synchronizing: 2,
  rendering_math: 3,
  rendering_motion: 3,
  composing: 4,
  completed: 5,
};

export const VideoProgress: React.FC<VideoProgressProps> = ({
  job,
  onCancel,
  onRetry,
  isLight = false,
}) => {
  const isFailed = job.status === "failed";
  const isCancelled = job.status === "cancelled";
  const isDone = job.status === "completed";
  const activeIdx = STAGE_ORDER[job.status] ?? 0;

  return (
    <div
      className={`rounded-2xl border p-6 space-y-5 backdrop-blur-md ${
        isLight ? "bg-white border-slate-200 text-slate-900" : "bg-white/[0.03] border-white/10 text-white"
      }`}
    >
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          {isFailed ? (
            <AlertCircle className="w-6 h-6 text-rose-400 shrink-0" />
          ) : isCancelled ? (
            <XCircle className="w-6 h-6 text-amber-400 shrink-0" />
          ) : isDone ? (
            <CheckCircle2 className="w-6 h-6 text-emerald-400 shrink-0" />
          ) : (
            <Loader2 className="w-6 h-6 text-sky-400 animate-spin shrink-0" />
          )}
          <div>
            <h3 className="text-sm font-bold">
              {isFailed
                ? "Video Generation Failed"
                : isCancelled
                  ? "Video Generation Cancelled"
                  : isDone
                    ? "Lesson Ready!"
                    : "Generating Educational Video Lesson..."}
            </h3>
            <p className="text-xs opacity-70 mt-0.5">{job.stage_message || job.status}</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-sm font-mono font-bold text-sky-400">
            {Math.round(job.progress || 0)}%
          </span>
          {!isDone && !isFailed && !isCancelled && onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="px-3 py-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20 text-xs font-semibold cursor-pointer"
            >
              Cancel
            </button>
          )}
          {(isFailed || isCancelled) && onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="px-3 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold cursor-pointer"
            >
              Retry
            </button>
          )}
        </div>
      </div>

      {/* Animated progress bar */}
      <div className={`w-full h-2.5 rounded-full overflow-hidden ${isLight ? "bg-slate-200" : "bg-white/10"}`}>
        <div
          className={`h-full transition-all duration-500 rounded-full ${
            isFailed
              ? "bg-rose-500"
              : isDone
                ? "bg-emerald-400"
                : "bg-gradient-to-r from-sky-400 via-indigo-400 to-purple-400"
          }`}
          style={{ width: `${Math.max(4, Math.min(100, job.progress || 0))}%` }}
        />
      </div>

      {/* Stage Stepper */}
      <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
        {STAGES.map((stage, idx) => {
          const completed = !isFailed && !isCancelled && (isDone || idx < activeIdx);
          const current = !isFailed && !isCancelled && !isDone && idx === activeIdx;
          return (
            <div
              key={stage.key}
              className={`rounded-xl px-2.5 py-2 border text-center text-[11px] font-semibold transition-all ${
                completed
                  ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
                  : current
                    ? "bg-sky-500/20 border-sky-400/60 text-sky-200 animate-pulse"
                    : isLight
                      ? "bg-slate-50 border-slate-200 text-slate-400"
                      : "bg-white/[0.02] border-white/5 text-white/35"
              }`}
            >
              {stage.label}
            </div>
          );
        })}
      </div>

      {isFailed && job.error && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 font-mono break-words">
          {job.error}
        </div>
      )}
    </div>
  );
};

export default VideoProgress;
