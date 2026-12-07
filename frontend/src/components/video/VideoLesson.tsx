import React, { useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  HelpCircle,
  Loader2,
  MessageSquare,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { KatexMath } from "../Whiteboard";
import LessonTranscript from "./LessonTranscript";
import SceneNavigation from "./SceneNavigation";
import VideoPlayer from "./VideoPlayer";
import type { AskStepResponse, VideoJobData, VideoSceneSummary } from "./types";

interface VideoLessonProps {
  job: VideoJobData;
  userToken: string | null;
  onRegenerate: () => void;
  onDelete: () => void;
  onOpenInAIChat?: (contextSummary: string) => void;
  isLight?: boolean;
}

function FormattedMathText({ text }: { text: string }) {
  const regex = /(\$\$[\s\S]*?\$\$|\$[^$\n]+\$)/g;
  const parts = text.split(regex);
  return (
    <div className="whitespace-pre-wrap leading-relaxed text-xs sm:text-sm">
      {parts.map((part, idx) => {
        if (!part) return null;
        if (part.startsWith("$$") || part.startsWith("$")) {
          const isBlock = part.startsWith("$$");
          return <KatexMath key={idx} math={part} block={isBlock} />;
        }
        return <span key={idx}>{part}</span>;
      })}
    </div>
  );
}

const QUICK_STEP_QUESTIONS = [
  "Why did we do this?",
  "Can you explain this step with simpler intuition?",
  "How does this step connect to the final answer?",
];

export const VideoLesson: React.FC<VideoLessonProps> = ({
  job,
  userToken,
  onRegenerate,
  onDelete,
  onOpenInAIChat,
  isLight = false,
}) => {
  const [videoBlobUrl, setVideoBlobUrl] = useState<string | null>(null);
  const [vttBlobUrl, setVttBlobUrl] = useState<string | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [seekTargetSec, setSeekTargetSec] = useState<number | null>(null);

  // "Ask About This Step" state
  const [askScene, setAskScene] = useState<VideoSceneSummary | null>(null);
  const [askQuestion, setAskQuestion] = useState("Why did we do this?");
  const [askLoading, setAskLoading] = useState(false);
  const [askHistory, setAskHistory] = useState<AskStepResponse[]>([]);
  const [askError, setAskError] = useState<string | null>(null);

  // Fetch authenticated MP4 + WebVTT blobs
  useEffect(() => {
    let cancelled = false;
    let mp4Url: string | null = null;
    let vttUrl: string | null = null;

    const loadMedia = async () => {
      if (!job.result_url) return;
      const headers: Record<string, string> = userToken ? { Authorization: `Bearer ${userToken}` } : {};
      try {
        const res = await fetch(job.result_url, { headers });
        if (res.ok && !cancelled) {
          const blob = await res.blob();
          mp4Url = URL.createObjectURL(blob);
          setVideoBlobUrl(mp4Url);
        }
      } catch (e) {
        console.error("Failed to fetch authenticated video stream:", e);
      }

      if (job.subtitles_vtt_url) {
        try {
          const sRes = await fetch(job.subtitles_vtt_url, { headers });
          if (sRes.ok && !cancelled) {
            const sBlob = await sRes.blob();
            vttUrl = URL.createObjectURL(sBlob);
            setVttBlobUrl(vttUrl);
          }
        } catch {
          // Optional subtitles track
        }
      }
    };

    loadMedia();
    return () => {
      cancelled = true;
      if (mp4Url) URL.revokeObjectURL(mp4Url);
      if (vttUrl) URL.revokeObjectURL(vttUrl);
    };
  }, [job.job_id, job.result_url, job.subtitles_vtt_url, userToken]);

  const activeScene = useMemo(() => {
    if (!job.scenes.length) return null;
    for (let i = job.scenes.length - 1; i >= 0; i--) {
      if (currentTime >= job.scenes[i].start_time_sec - 0.08) {
        return job.scenes[i];
      }
    }
    return job.scenes[0];
  }, [job.scenes, currentTime]);

  const handleSelectScene = (scene: VideoSceneSummary) => {
    setSeekTargetSec(scene.start_time_sec + 0.01);
  };

  const handleOpenAsk = (scene: VideoSceneSummary) => {
    setAskScene(scene);
    setAskQuestion(job.language === "he" ? "למה עשינו את השלב הזה?" : "Why did we do this?");
    setAskError(null);
  };

  const handleSubmitAsk = async (customQ?: string) => {
    const q = (customQ ?? askQuestion).trim();
    if (!q || !askScene) return;
    setAskLoading(true);
    setAskError(null);

    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (userToken) headers.Authorization = `Bearer ${userToken}`;

      const res = await fetch(`/api/video/${job.job_id}/ask-step`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          question: q,
          scene_id: askScene.scene_id,
          step_id: askScene.step_refs?.[0] || undefined,
          language: job.language,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Could not get explanation for this step.");
      }
      const data: AskStepResponse = await res.json();
      setAskHistory((prev) => [data, ...prev]);
    } catch (e: any) {
      setAskError(e.message || "Failed to ask teacher.");
    } finally {
      setAskLoading(false);
    }
  };

  const isRtl = job.language === "he";

  return (
    <div className="space-y-6">
      {/* Lesson Header Banner */}
      <div
        className={`rounded-2xl border p-5 flex flex-wrap items-center justify-between gap-4 backdrop-blur-md ${
          isLight ? "bg-white border-slate-200 text-slate-900" : "bg-white/[0.03] border-white/10 text-white"
        }`}
      >
        <div dir={isRtl ? "rtl" : "ltr"}>
          <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-wider text-sky-400">
            <Sparkles className="w-3.5 h-3.5" />
            <span>{job.explanation_level}</span>
            <span>•</span>
            <span>{job.language === "he" ? "עברית" : "English"}</span>
            <span>•</span>
            <span>{job.format}</span>
          </div>
          <h2 className="text-lg sm:text-xl font-bold mt-1">
            {job.lesson_title || `Video Lesson: ${job.problem}`}
          </h2>
          {job.final_answer_latex && (
            <div className="mt-2 inline-flex items-center gap-2 px-3 py-1 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs" dir="ltr">
              <span className="font-mono uppercase text-[10px]">Verified Answer:</span>
              <KatexMath math={job.final_answer_latex} />
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onRegenerate}
            className="px-3.5 py-2 rounded-xl border border-sky-400/40 bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Regenerate
          </button>
          <button
            type="button"
            onClick={onDelete}
            className="px-3 py-2 rounded-xl border border-rose-500/30 bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Delete
          </button>
        </div>
      </div>

      {/* Main Split: Player + Transcript (Left) | Scene Navigation + Ask Step (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-5">
          <VideoPlayer
            videoBlobUrl={videoBlobUrl}
            vttBlobUrl={vttBlobUrl}
            format={job.format}
            language={job.language}
            scenes={job.scenes}
            currentTime={currentTime}
            onTimeUpdate={setCurrentTime}
            seekTargetSec={seekTargetSec}
            onAskCurrentScene={handleOpenAsk}
          />

          {/* Ask About This Step Interactive Panel */}
          {askScene && (
            <div
              className={`rounded-2xl border p-5 space-y-4 shadow-xl ${
                isLight
                  ? "bg-amber-50/70 border-amber-300 text-slate-900"
                  : "bg-[#111927] border-amber-400/40 text-white"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-amber-400">
                    <HelpCircle className="w-4 h-4" />
                    Ask About This Step — Scene {askScene.order}: {askScene.title}
                  </div>
                  {askScene.formula_latex && (
                    <div className="mt-2 px-3 py-1.5 rounded-lg bg-black/30 inline-block" dir="ltr">
                      <KatexMath math={askScene.formula_latex} />
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => setAskScene(null)}
                  className="p-1 rounded-lg hover:bg-white/10 opacity-70 hover:opacity-100 cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Quick prompt chips */}
              <div className="flex flex-wrap gap-2">
                {QUICK_STEP_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => {
                      setAskQuestion(q);
                      handleSubmitAsk(q);
                    }}
                    className="px-2.5 py-1 rounded-full bg-amber-500/15 hover:bg-amber-500/30 border border-amber-400/30 text-amber-200 text-[11px] font-medium cursor-pointer"
                  >
                    {q}
                  </button>
                ))}
              </div>

              {/* Input bar */}
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={askQuestion}
                  onChange={(e) => setAskQuestion(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleSubmitAsk();
                  }}
                  placeholder="Ask why this transformation works..."
                  className={`flex-1 px-3.5 py-2.5 rounded-xl border text-xs outline-none ${
                    isLight
                      ? "bg-white border-slate-300 text-slate-900"
                      : "bg-black/40 border-white/15 text-white placeholder:text-white/40"
                  }`}
                />
                <button
                  type="button"
                  disabled={askLoading}
                  onClick={() => handleSubmitAsk()}
                  className="px-4 py-2.5 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  {askLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                  Ask
                </button>
                {onOpenInAIChat && (
                  <button
                    type="button"
                    onClick={() =>
                      onOpenInAIChat(
                        `Exercise: ${job.problem}\nSelected Scene: ${askScene.title}\nFormula: ${askScene.formula_latex || ""}\nExplanation: ${askScene.narration}`
                      )
                    }
                    className="px-3 py-2.5 rounded-xl border border-purple-400/40 bg-purple-500/15 hover:bg-purple-500/25 text-purple-200 text-xs font-semibold flex items-center gap-1 cursor-pointer"
                    title="Continue discussion in AI Chat"
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    AI Chat
                  </button>
                )}
              </div>

              {askError && (
                <div className="text-xs text-rose-400 font-mono">{askError}</div>
              )}

              {/* Teacher Answers */}
              {askHistory.length > 0 && (
                <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1" dir={isRtl ? "rtl" : "ltr"}>
                  {askHistory.map((item, idx) => (
                    <div
                      key={idx}
                      className={`p-3.5 rounded-xl border space-y-1.5 ${
                        isLight ? "bg-white border-amber-200" : "bg-black/35 border-white/10"
                      }`}
                    >
                      <div className="text-[11px] font-semibold text-amber-300">
                        Q: {item.question}
                      </div>
                      <FormattedMathText text={item.answer} />
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <LessonTranscript
            scenes={job.scenes}
            activeSceneId={activeScene?.scene_id}
            language={job.language}
            onSeekToScene={handleSelectScene}
            onAskAboutScene={handleOpenAsk}
            isLight={isLight}
          />
        </div>

        <div className="lg:col-span-4 space-y-5">
          <SceneNavigation
            scenes={job.scenes}
            activeSceneId={activeScene?.scene_id}
            language={job.language}
            onSelectScene={handleSelectScene}
            onAskAboutScene={handleOpenAsk}
            isLight={isLight}
          />

          {/* Learning Objectives & Prior Knowledge */}
          {job.learning_objectives.length > 0 && (
            <div
              dir={isRtl ? "rtl" : "ltr"}
              className={`rounded-2xl border p-4 space-y-3 backdrop-blur-md ${
                isLight ? "bg-white border-slate-200 text-slate-900" : "bg-white/[0.03] border-white/10 text-white"
              }`}
            >
              <h4 className="text-xs font-mono uppercase tracking-widest opacity-75 flex items-center gap-2">
                <BookOpen className="w-3.5 h-3.5 text-emerald-400" />
                Learning Objectives
              </h4>
              <ul className="space-y-1.5 text-xs opacity-90 list-disc list-inside">
                {job.learning_objectives.map((obj, i) => (
                  <li key={i}>{obj}</li>
                ))}
              </ul>
              {job.prior_knowledge.length > 0 && (
                <div className="pt-2 border-t border-white/10">
                  <div className="text-[10px] font-mono uppercase opacity-60 mb-1.5">Prior Knowledge</div>
                  <div className="flex flex-wrap gap-1.5">
                    {job.prior_knowledge.map((pk, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-full text-[10px] bg-white/10 border border-white/10"
                      >
                        {pk}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default VideoLesson;
