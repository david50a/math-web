import React, { useEffect, useRef, useState } from "react";
import { Film, History, ImagePlus, Loader2, Lock, Play, Sparkles, X } from "lucide-react";
import type { EquationSolution, ThemeType } from "../../types";
import VideoLesson from "./VideoLesson";
import VideoProgress from "./VideoProgress";
import VideoSettings from "./VideoSettings";
import type { VideoGenerationSettings, VideoJobData } from "./types";

interface VideoGeneratorProps {
  initialProblem?: string;
  initialDomainHint?: string;
  solvedSolution?: EquationSolution | null;
  solvedDomainResult?: Record<string, any> | null;
  theme: ThemeType;
  userToken: string | null;
  isPremium: boolean;
  onRequireAuth: () => void;
  onRequireUpgrade: () => void;
  onOpenInAIChat?: (contextSummary: string) => void;
}

const DOMAIN_MODES: { id: string; label: string; example: string }[] = [
  { id: "auto", label: "Auto-Detect", example: "x^2 - 5x + 6 = 0" },
  { id: "algebra", label: "Math", example: "x^2 - 5x + 6 = 0" },
  {
    id: "physics",
    label: "Physics",
    example: "A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find final velocity.",
  },
  {
    id: "programming",
    label: "Coding",
    example: "Solve Two Sum on [2, 7, 11, 15] with target = 9.",
  },
  {
    id: "logic",
    label: "Logic",
    example: "P -> Q, ~Q |- ~P",
  },
];

const ACTIVE_STATUSES = new Set([
  "queued",
  "solving",
  "planning",
  "rendering_math",
  "rendering_motion",
  "generating_audio",
  "synchronizing",
  "composing",
]);

export const VideoGenerator: React.FC<VideoGeneratorProps> = ({
  initialProblem = "",
  initialDomainHint = "auto",
  solvedSolution = null,
  solvedDomainResult = null,
  theme,
  userToken,
  isPremium,
  onRequireAuth,
  onRequireUpgrade,
  onOpenInAIChat,
}) => {
  const isLight = theme === "lightAcademic" || theme === "notebook";
  const isChalkboard = theme === "chalkboard";

  const [problem, setProblem] = useState(initialProblem || "x^2 - 5x + 6 = 0");
  const [domainHint, setDomainHint] = useState<string>(initialDomainHint || "auto");
  const [settings, setSettings] = useState<VideoGenerationSettings>({
    explanation_level: "intermediate",
    language: "en",
    video_format: "landscape",
    quality: isPremium ? "high" : "medium",
    style: theme === "executive" ? "executive" : isChalkboard ? "chalkboard" : theme === "blueprint" ? "blueprint" : "thetawise_dark",
    enable_remotion: false,
    burn_subtitles: true,
  });

  const [activeJob, setActiveJob] = useState<VideoJobData | null>(null);
  const [recentJobs, setRecentJobs] = useState<VideoJobData[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [ocrLoading, setOcrLoading] = useState(false);
  const [uploadedPreview, setUploadedPreview] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const sseRef = useRef<EventSource | null>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  const handleImageUpload = (file: File | null | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = async () => {
      if (typeof reader.result !== "string") return;
      const b64 = reader.result;
      setUploadedPreview(b64);
      setOcrLoading(true);
      setErrorMsg(null);
      try {
        const res = await fetch("/api/ocr", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ imageBase64: b64, mode: "question" }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || err.error || "Could not extract problem from image.");
        }
        const data = await res.json();
        const extracted = data.question || data.equation;
        if (extracted) {
          setProblem(String(extracted).trim());
        }
      } catch (e: any) {
        setErrorMsg(e.message || "Image OCR failed.");
      } finally {
        setOcrLoading(false);
      }
    };
    reader.readAsDataURL(file);
  };

  useEffect(() => {
    if (initialProblem && initialProblem.trim()) {
      setProblem(initialProblem.trim());
    }
  }, [initialProblem]);

  useEffect(() => {
    if (initialDomainHint) {
      setDomainHint(initialDomainHint);
    }
  }, [initialDomainHint]);

  // Load user's recent video lessons
  useEffect(() => {
    if (!userToken) {
      setRecentJobs([]);
      return;
    }
    fetch("/api/video/jobs?limit=8", {
      headers: { Authorization: `Bearer ${userToken}` },
    })
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => {
        if (Array.isArray(data)) setRecentJobs(data);
      })
      .catch(() => {});
  }, [userToken, activeJob?.status]);

  // Subscribe to SSE progress while a job is active
  useEffect(() => {
    if (!activeJob || !ACTIVE_STATUSES.has(activeJob.status) || !userToken) {
      return;
    }

    const jobId = activeJob.job_id;
    let closed = false;

    const refreshFullJob = async () => {
      try {
        const res = await fetch(`/api/video/${jobId}`, {
          headers: { Authorization: `Bearer ${userToken}` },
        });
        if (res.ok && !closed) {
          const full: VideoJobData = await res.json();
          setActiveJob(full);
        }
      } catch {
        // Ignore transient poll error
      }
    };

    try {
      const es = new EventSource(
        `/api/video/${jobId}/progress?token=${encodeURIComponent(userToken)}`
      );
      sseRef.current = es;

      es.onmessage = (ev) => {
        try {
          const update = JSON.parse(ev.data);
          setActiveJob((prev) =>
            prev
              ? {
                  ...prev,
                  status: update.status ?? prev.status,
                  progress: update.progress ?? prev.progress,
                  stage_message: update.stage_message ?? prev.stage_message,
                  error: update.error ?? prev.error,
                }
              : prev
          );
          if (!ACTIVE_STATUSES.has(update.status)) {
            es.close();
            refreshFullJob();
          }
        } catch {
          // Ignore malformed event
        }
      };

      es.onerror = () => {
        es.close();
      };
    } catch {
      // Fallback polling below handles environments without EventSource
    }

    const pollInterval = window.setInterval(refreshFullJob, 2500);
    return () => {
      closed = true;
      window.clearInterval(pollInterval);
      sseRef.current?.close();
      sseRef.current = null;
    };
  }, [activeJob?.job_id, activeJob?.status, userToken]);

  const handleGenerate = async () => {
    if (!problem.trim()) return;
    if (!userToken) {
      onRequireAuth();
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      const reuseDomainSolved =
        solvedDomainResult &&
        String(solvedDomainResult.problem_text || "").trim().toLowerCase() === problem.trim().toLowerCase()
          ? solvedDomainResult
          : undefined;
      const reuseMathSolved =
        !reuseDomainSolved &&
        solvedSolution &&
        solvedSolution.equation.trim().toLowerCase() === problem.trim().toLowerCase()
          ? solvedSolution
          : undefined;

      const res = await fetch("/api/video/generate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${userToken}`,
        },
        body: JSON.stringify({
          problem: problem.trim(),
          domain_hint: domainHint !== "auto" ? domainHint : undefined,
          explanation_level: settings.explanation_level,
          language: settings.language,
          video_format: settings.video_format,
          quality: settings.quality,
          style: settings.style,
          enable_remotion: settings.enable_remotion,
          burn_subtitles: settings.burn_subtitles,
          solved_payload: reuseDomainSolved ?? reuseMathSolved,
        }),
      });

      if (res.status === 401) {
        onRequireAuth();
        return;
      }
      if (res.status === 403) {
        const err = await res.json().catch(() => ({}));
        setErrorMsg(err.detail || "Upgrade to Pro to unlock 1080p HD video lessons.");
        onRequireUpgrade();
        return;
      }
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Failed to start video generation.");
      }

      const jobData: VideoJobData = await res.json();
      setActiveJob(jobData);
    } catch (e: any) {
      setErrorMsg(e.message || "Unexpected error starting video generation.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegenerate = async () => {
    if (!activeJob || !userToken) return;
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/video/${activeJob.job_id}/regenerate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${userToken}`,
        },
        body: JSON.stringify({
          explanation_level: settings.explanation_level,
          language: settings.language,
          video_format: settings.video_format,
          quality: settings.quality,
          style: settings.style,
          enable_remotion: settings.enable_remotion,
          burn_subtitles: settings.burn_subtitles,
        }),
      });
      if (res.status === 403) {
        onRequireUpgrade();
        return;
      }
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Regeneration failed.");
      }
      const updated: VideoJobData = await res.json();
      setActiveJob(updated);
    } catch (e: any) {
      setErrorMsg(e.message || "Could not regenerate lesson.");
    }
  };

  const handleDelete = async (jobId: string) => {
    if (!userToken) return;
    try {
      await fetch(`/api/video/${jobId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${userToken}` },
      });
      if (activeJob?.job_id === jobId) {
        setActiveJob(null);
      }
      setRecentJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    } catch {
      // Ignore delete error
    }
  };

  return (
    <div className="flex-1 w-full max-w-7xl mx-auto p-4 sm:p-8 space-y-6">
      {/* Top Hero / Exercise Bar */}
      <div
        className={`rounded-2xl border p-6 space-y-4 backdrop-blur-md ${
          isLight
            ? "bg-white border-slate-200 text-slate-900 shadow-xs"
            : isChalkboard
              ? "bg-[#0b1712] border-amber-900/40 text-amber-50"
              : "bg-white/[0.03] border-white/10 text-white"
        }`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-widest text-sky-400">
              <Film className="w-4 h-4" />
              QED Solve Video Engine
            </div>
            <h1 className="text-xl sm:text-2xl font-extrabold mt-1">
              AI-Powered Animated Educational Video Lessons
            </h1>
            <p className="text-xs opacity-70 mt-1">
              Verified QED Solve engine for Mathematics, Physics, Coding &amp; Formal Logic — Manim animations, graphs, code traces, deduction chains, voice narration &amp; step Q&amp;A.
            </p>
          </div>

          {!userToken && (
            <button
              type="button"
              onClick={onRequireAuth}
              className="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 text-xs font-bold flex items-center gap-1.5 cursor-pointer"
            >
              <Lock className="w-3.5 h-3.5" />
              Sign In to Generate
            </button>
          )}
        </div>

        {/* Multi-Domain Mode & Example Selector */}
        <div className="flex flex-wrap items-center gap-2">
          {DOMAIN_MODES.map((dm) => {
            const active = domainHint === dm.id;
            return (
              <button
                key={dm.id}
                type="button"
                onClick={() => {
                  setDomainHint(dm.id);
                  if (dm.id !== "auto") {
                    setProblem(dm.example);
                  }
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-all cursor-pointer ${
                  active
                    ? isLight
                      ? "bg-blue-600 text-white border-blue-600"
                      : "bg-sky-500/20 text-sky-200 border-sky-400/50"
                    : isLight
                      ? "bg-slate-50 text-slate-600 border-slate-200 hover:border-slate-300"
                      : "bg-white/[0.03] text-slate-300 border-white/10 hover:bg-white/[0.07]"
                }`}
              >
                {dm.label}
              </button>
            );
          })}
        </div>

        {/* Exercise Input + Upload Image + Generate Button */}
        <input
          ref={imageInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => {
            handleImageUpload(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={problem}
            onChange={(e) => setProblem(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleGenerate();
            }}
            placeholder="Math (x^2 - 5x + 6 = 0), Physics (3 m/s^2 for 5s), Coding (Two Sum), or Logic (P -> Q, ~Q |- ~P)..."
            className={`flex-1 px-4 py-3 rounded-xl border font-mono text-sm outline-none ${
              isLight
                ? "bg-slate-50 border-slate-300 text-slate-900"
                : "bg-black/40 border-white/15 text-white placeholder:text-white/40"
            }`}
          />
          <button
            type="button"
            disabled={ocrLoading || submitting}
            onClick={() => imageInputRef.current?.click()}
            className={`px-4 py-3 rounded-xl border text-xs font-semibold flex items-center justify-center gap-2 transition-all cursor-pointer disabled:opacity-50 ${
              isLight
                ? "bg-slate-100 hover:bg-slate-200 border-slate-300 text-slate-700"
                : "bg-white/[0.06] hover:bg-white/[0.12] border-white/15 text-slate-200"
            }`}
            title="Upload an image of an exercise"
          >
            {ocrLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ImagePlus className="w-4 h-4 text-sky-400" />}
            <span>{ocrLoading ? "Scanning..." : "Upload Image"}</span>
          </button>
          <button
            type="button"
            disabled={submitting || !problem.trim()}
            onClick={handleGenerate}
            className="px-6 py-3 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 hover:from-sky-400 hover:to-indigo-400 disabled:opacity-50 text-white font-bold text-xs uppercase tracking-wider flex items-center justify-center gap-2 cursor-pointer shadow-lg shadow-sky-500/20"
          >
            <Sparkles className="w-4 h-4" />
            {submitting ? "Starting..." : "Explain with Video"}
          </button>
        </div>

        {uploadedPreview && (
          <div className={`flex items-center justify-between gap-3 px-3 py-2 rounded-xl border ${isLight ? "bg-slate-50 border-slate-200" : "bg-black/30 border-white/10"}`}>
            <div className="flex items-center gap-2.5">
              <img src={uploadedPreview} alt="Uploaded problem" className="w-11 h-11 rounded-lg object-cover border border-white/15" />
              <span className="text-xs opacity-80">
                {ocrLoading ? "Extracting exercise from image..." : "Exercise extracted from uploaded image — ready to generate video."}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setUploadedPreview(null)}
              className="p-1 rounded-full opacity-60 hover:opacity-100 cursor-pointer"
              title="Dismiss preview"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {errorMsg && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-300">
            {errorMsg}
          </div>
        )}
      </div>

      {/* Settings Panel */}
      <VideoSettings
        settings={settings}
        onChange={setSettings}
        isPremium={isPremium}
        disabled={submitting || Boolean(activeJob && ACTIVE_STATUSES.has(activeJob.status))}
        isLight={isLight}
        isChalkboard={isChalkboard}
      />

      {/* Live Progress Bar / Completed Lesson */}
      {activeJob && activeJob.status !== "completed" && (
        <VideoProgress
          job={activeJob}
          onCancel={() => handleDelete(activeJob.job_id)}
          onRetry={handleRegenerate}
          isLight={isLight}
        />
      )}

      {activeJob && activeJob.status === "completed" && (
        <VideoLesson
          job={activeJob}
          userToken={userToken}
          onRegenerate={handleRegenerate}
          onDelete={() => handleDelete(activeJob.job_id)}
          onOpenInAIChat={onOpenInAIChat}
          isLight={isLight}
        />
      )}

      {/* Recent Video Lessons */}
      {recentJobs.length > 0 && (
        <div
          className={`rounded-2xl border p-5 space-y-3 backdrop-blur-md ${
            isLight ? "bg-white border-slate-200 text-slate-900" : "bg-white/[0.03] border-white/10 text-white"
          }`}
        >
          <h3 className="text-xs font-mono uppercase tracking-widest opacity-75 flex items-center gap-2">
            <History className="w-3.5 h-3.5 text-sky-400" />
            Your Recent Video Lessons
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {recentJobs.map((rj) => (
              <button
                key={rj.job_id}
                type="button"
                onClick={() => setActiveJob(rj)}
                className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                  activeJob?.job_id === rj.job_id
                    ? "border-sky-400 bg-sky-500/15"
                    : isLight
                      ? "border-slate-200 bg-slate-50 hover:border-blue-400"
                      : "border-white/10 bg-white/[0.02] hover:bg-white/[0.06]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold truncate">{rj.lesson_title || rj.problem}</span>
                  <Play className="w-3 h-3 text-sky-400 shrink-0" />
                </div>
                <div className="text-[10px] font-mono opacity-60 mt-1 flex items-center gap-1.5">
                  <span className="capitalize">{rj.status}</span>
                  <span>•</span>
                  <span>{rj.language.toUpperCase()}</span>
                  <span>•</span>
                  <span>{rj.format}</span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default VideoGenerator;
