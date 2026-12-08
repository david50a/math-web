import React, { useRef, useState } from "react";
import {
  Atom,
  Binary,
  Bot,
  CheckCircle2,
  Code2,
  Cpu,
  Download,
  Film,
  HelpCircle,
  ImagePlus,
  Loader2,
  Play,
  Sparkles,
  Terminal,
  XCircle,
} from "lucide-react";
import { ThemeType } from "../types";
import { KatexMath } from "./Whiteboard";

interface TutorCheckpoint {
  checkpoint_id: string;
  step_index: number;
  prompt: string;
  expected_concepts: string[];
  choices?: string[] | null;
  hint: string;
  reveal: string;
}

interface SolutionStep {
  index: number;
  title: string;
  explanation: string;
  math_or_code: string;
  kind: string;
  data?: any;
}

interface DomainResult {
  domain: string;
  problem_text: string;
  success: boolean;
  final_answer: any;
  steps: SolutionStep[];
  verification: {
    verified: boolean;
    method: string;
    summary: string;
    details?: any;
  };
  checkpoints: TutorCheckpoint[];
  difficulty: string;
  complexity?: { time: string; space: string } | null;
  code?: string | null;
  metadata?: Record<string, any>;
}

interface AxiomReasoningStudioProps {
  theme: ThemeType;
  onOpenInVideoStudio?: (problem: string, domain: string, domainResult: DomainResult) => void;
}

const PRESETS: Record<string, { label: string; domain: string; query: string }[]> = {
  programming: [
    {
      label: "Second-Largest Distinct",
      domain: "programming",
      query: "Write a Python function to find the second-largest distinct number in an array like [4, 1, 9, 9, 7].",
    },
    {
      label: "Two Sum",
      domain: "programming",
      query: "Solve Two Sum on [2, 7, 11, 15] with target = 9.",
    },
    {
      label: "Max Subarray (Kadane)",
      domain: "programming",
      query: "Find the maximum subarray sum using Kadane's algorithm.",
    },
    {
      label: "Valid Parentheses",
      domain: "programming",
      query: "Check whether a string has valid parentheses using a stack.",
    },
    {
      label: "Longest Unique Substring",
      domain: "programming",
      query: "Find the length of the longest substring without repeating characters.",
    },
    {
      label: "Merge Intervals",
      domain: "programming",
      query: "Merge overlapping intervals.",
    },
  ],
  physics: [
    {
      label: "1D Kinematics (v)",
      domain: "physics",
      query: "A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find the final velocity.",
    },
    {
      label: "Free-Fall Displacement",
      domain: "physics",
      query: "An object is dropped from rest and falls for 4 s. How far does it fall?",
    },
    {
      label: "Newton 2nd + Force",
      domain: "physics",
      query: "A 12 kg box experiences acceleration 2.5 m/s^2. Calculate the net force.",
    },
    {
      label: "Kinetic Energy",
      domain: "physics",
      query: "Calculate the kinetic energy of a 2 kg ball moving at 36 km/h.",
    },
    {
      label: "Wave Speed",
      domain: "physics",
      query: "A wave has frequency 50 Hz and wavelength 4 m. Find its speed.",
    },
  ],
  logic: [
    {
      label: "Modus Ponens",
      domain: "logic",
      query: "P -> Q, P |- Q",
    },
    {
      label: "Hypothetical Syllogism",
      domain: "logic",
      query: "P -> Q, Q -> R |- P -> R",
    },
    {
      label: "De Morgan's Law",
      domain: "logic",
      query: "~(P & Q) |- ~P | ~Q",
    },
    {
      label: "Predicate Syllogism",
      domain: "logic",
      query: "All humans are mortal. Socrates is human. Therefore Socrates is mortal.",
    },
    {
      label: "Invalid Fallacy Check",
      domain: "logic",
      query: "P -> Q, Q |- P",
    },
  ],
};

export default function AxiomReasoningStudio({ theme, onOpenInVideoStudio }: AxiomReasoningStudioProps) {
  const isLight = theme === "lightAcademic" || theme === "notebook";

  const [domain, setDomain] = useState<"auto" | "programming" | "physics" | "logic">("auto");
  const [style, setStyle] = useState<"guided" | "concise" | "deep">("guided");
  const [interactive, setInteractive] = useState<boolean>(true);
  const [query, setQuery] = useState<string>(PRESETS.programming[0].query);
  const [loading, setLoading] = useState<boolean>(false);
  const [ocrLoading, setOcrLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DomainResult | null>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  const handleImageUpload = (file: File | null | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = async () => {
      if (typeof reader.result !== "string") return;
      setOcrLoading(true);
      setError(null);
      try {
        const res = await fetch("/api/ocr", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ imageBase64: reader.result, mode: "question" }),
        });
        if (!res.ok) {
          const err = await res.json().catch(() => ({}));
          throw new Error(err.detail || err.error || "Could not extract text from image.");
        }
        const data = await res.json();
        const extracted = data.question || data.equation;
        if (extracted) {
          setQuery(String(extracted).trim());
        }
      } catch (err: any) {
        setError(err.message || "Image scan failed.");
      } finally {
        setOcrLoading(false);
      }
    };
    reader.readAsDataURL(file);
  };

  // Interactive Tutor State
  const [tutorSessionId, setTutorSessionId] = useState<string | null>(null);
  const [activeCheckpoint, setActiveCheckpoint] = useState<TutorCheckpoint | null>(null);
  const [tutorAnswer, setTutorAnswer] = useState<string>("");
  const [tutorFeedback, setTutorFeedback] = useState<string | null>(null);
  const [tutorUnlocked, setTutorUnlocked] = useState<boolean>(false);
  const [tutorLoading, setTutorLoading] = useState<boolean>(false);

  // Video Rendering State
  const [videoQuality, setVideoQuality] = useState<"low" | "medium" | "high">("medium");
  const [renderingVideo, setRenderingVideo] = useState<boolean>(false);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [videoError, setVideoError] = useState<string | null>(null);

  const handleSolve = async (overrideQuery?: string, overrideDomain?: "auto" | "programming" | "physics" | "logic") => {
    const q = (overrideQuery ?? query).trim();
    const d = overrideDomain ?? domain;
    if (!q) return;

    setLoading(true);
    setError(null);
    setResult(null);
    setVideoUrl(null);
    setVideoError(null);
    setTutorSessionId(null);
    setActiveCheckpoint(null);
    setTutorAnswer("");
    setTutorFeedback(null);
    setTutorUnlocked(!interactive);

    try {
      const res = await fetch("/api/axiom/solve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          domain: d,
          explanation_style: style,
          interactive,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Axiom reasoning request failed.");
      }
      const data: DomainResult = await res.json();
      setResult(data);
      const sid = data.metadata?.tutor_session_id || null;
      setTutorSessionId(sid);
      if (interactive && sid && data.checkpoints && data.checkpoints.length > 0) {
        setActiveCheckpoint(data.checkpoints[0]);
        setTutorUnlocked(false);
      } else {
        setTutorUnlocked(true);
      }
    } catch (err: any) {
      setError(err.message || "Unexpected error.");
    } finally {
      setLoading(false);
    }
  };

  const handleTutorSubmit = async (answerText: string, reveal: boolean = false) => {
    if (!tutorSessionId) {
      setTutorUnlocked(true);
      return;
    }
    setTutorLoading(true);
    try {
      const res = await fetch("/api/tutor/respond", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: tutorSessionId,
          answer: answerText,
          reveal,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Tutor response failed.");
      }
      const data = await res.json();
      setTutorFeedback(data.feedback);
      if (data.completed || !data.next_checkpoint) {
        setActiveCheckpoint(null);
        setTutorUnlocked(true);
      } else {
        setActiveCheckpoint(data.next_checkpoint);
      }
    } catch (err: any) {
      setTutorFeedback(err.message || "Tutor error.");
    } finally {
      setTutorLoading(false);
    }
  };

  const handleRenderVideo = async () => {
    if (!result) return;
    setRenderingVideo(true);
    setVideoError(null);
    try {
      const res = await fetch("/api/axiom/render-video", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: result.problem_text,
          domain: result.domain,
          quality: videoQuality,
          result,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Video rendering failed.");
      }
      const data = await res.json();
      const token = localStorage.getItem("math_token");
      const mediaRes = await fetch(data.video_url, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!mediaRes.ok) {
        throw new Error(`Failed to load rendered video stream (${mediaRes.status}).`);
      }
      const blob = await mediaRes.blob();
      const blobUrl = URL.createObjectURL(blob);
      setVideoUrl((prev) => {
        if (prev && prev.startsWith("blob:")) URL.revokeObjectURL(prev);
        return blobUrl;
      });
    } catch (err: any) {
      setVideoError(err.message || "Failed to render video.");
    } finally {
      setRenderingVideo(false);
    }
  };

  const cardBg = isLight
    ? "bg-white border-slate-200 text-slate-900 shadow-sm"
    : "bg-white/[0.03] border-white/10 text-white";

  return (
    <div className="flex-1 max-w-6xl w-full mx-auto p-4 sm:p-8 space-y-6">
      {/* Header + Controls */}
      <div className={`rounded-2xl border p-5 sm:p-6 space-y-4 ${cardBg}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500/20 to-cyan-500/20 border border-indigo-400/30 flex items-center justify-center">
              <Cpu className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <h2 className="text-lg font-bold tracking-tight flex items-center gap-2">
                <span>Axiom Multi-Domain Reasoning Engine</span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  CODE • PHYSICS • LOGIC
                </span>
              </h2>
              <p className="text-xs opacity-70">
                Verified step-by-step reasoning with AST-checked Python execution, SI dimensional validation, formal logic proofs, and Socratic tutoring.
              </p>
            </div>
          </div>

          {/* Interactive Tutor Toggle */}
          <button
            onClick={() => setInteractive(!interactive)}
            className={`px-3 py-1.5 rounded-xl border text-xs font-mono flex items-center gap-1.5 cursor-pointer transition-all ${interactive
                ? "bg-indigo-600/25 border-indigo-400/50 text-indigo-200"
                : "bg-white/5 border-white/15 opacity-70"
              }`}
          >
            <Bot className="w-3.5 h-3.5" />
            <span>Interactive Tutor: {interactive ? "ON" : "OFF"}</span>
          </button>
        </div>

        {/* Domain + Explanation Style Row */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                { id: "auto", label: "Auto-Detect", icon: Sparkles },
                { id: "programming", label: "Programming", icon: Code2 },
                { id: "physics", label: "Physics", icon: Atom },
                { id: "logic", label: "Logic", icon: Binary },
              ] as const
            ).map((item) => {
              const Icon = item.icon;
              const active = domain === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setDomain(item.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-mono flex items-center gap-1.5 border cursor-pointer transition-all ${active
                      ? "bg-cyan-500/20 border-cyan-400/50 text-cyan-200 font-bold"
                      : "bg-white/5 border-white/10 opacity-75 hover:opacity-100"
                    }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-1.5 text-xs font-mono">
            <span className="opacity-60">Depth:</span>
            {(["concise", "guided", "deep"] as const).map((s) => (
              <button
                key={s}
                onClick={() => setStyle(s)}
                className={`px-2.5 py-1 rounded-lg border cursor-pointer capitalize ${style === s
                    ? "bg-purple-500/20 border-purple-400/50 text-purple-200 font-bold"
                    : "bg-white/5 border-white/10 opacity-70"
                  }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {/* Prompt Input + Upload Image */}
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
        <div className="flex flex-col sm:flex-row gap-2.5">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            rows={2}
            placeholder="Ask a programming problem, physics kinematics/force question, or propositional logic proof (e.g. P -> Q, P |- Q)..."
            className={`flex-1 rounded-xl border p-3 text-sm font-mono outline-none resize-y ${isLight
                ? "bg-slate-50 border-slate-300 text-slate-900"
                : "bg-black/40 border-white/15 text-white placeholder:text-slate-500"
              }`}
          />
          <div className="flex sm:flex-col gap-2">
            <button
              type="button"
              onClick={() => imageInputRef.current?.click()}
              disabled={ocrLoading || loading}
              className={`px-4 py-2.5 rounded-xl border text-xs font-mono font-semibold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 ${isLight
                  ? "bg-slate-100 hover:bg-slate-200 border-slate-300 text-slate-700"
                  : "bg-white/[0.06] hover:bg-white/[0.12] border-white/15 text-slate-200"
                }`}
              title="Upload photo of a physics, coding, or logic problem"
            >
              {ocrLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ImagePlus className="w-3.5 h-3.5 text-cyan-400" />}
              <span>{ocrLoading ? "Scanning..." : "Upload Image"}</span>
            </button>
            <button
              onClick={() => handleSolve()}
              disabled={loading || !query.trim()}
              className="flex-1 px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white font-bold text-xs font-mono flex items-center justify-center gap-2 shadow-lg cursor-pointer disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              <span>{loading ? "Reasoning..." : "Reason & Verify"}</span>
            </button>
          </div>
        </div>

        {/* Preset Pills */}
        <div className="space-y-1.5 pt-1">
          <div className="text-[10px] font-mono uppercase tracking-wider opacity-55">Quick Presets</div>
          <div className="flex flex-wrap gap-1.5">
            {Object.values(PRESETS)
              .flat()
              .map((p) => (
                <button
                  key={p.label}
                  onClick={() => {
                    setQuery(p.query);
                    setDomain(p.domain as any);
                    handleSolve(p.query, p.domain as any);
                  }}
                  className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-[11px] font-mono cursor-pointer transition-all"
                >
                  <span className="opacity-50 mr-1">[{p.domain}]</span>
                  {p.label}
                </button>
              ))}
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-500/10 text-rose-300 text-xs font-mono">
          {error}
        </div>
      )}

      {/* Interactive Socratic Tutor Checkpoint */}
      {result && activeCheckpoint && !tutorUnlocked && (
        <div className={`rounded-2xl border border-indigo-400/40 bg-indigo-500/10 p-5 space-y-4`}>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-indigo-300 font-bold text-sm font-mono">
              <Bot className="w-4 h-4" />
              <span>Axiom Interactive Checkpoint (Think Before Revealing)</span>
            </div>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-200 border border-indigo-400/30 uppercase">
              {result.domain} • {result.difficulty}
            </span>
          </div>

          <p className="text-sm font-medium leading-relaxed">{activeCheckpoint.prompt}</p>

          {activeCheckpoint.choices && activeCheckpoint.choices.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {activeCheckpoint.choices.map((ch) => (
                <button
                  key={ch}
                  disabled={tutorLoading}
                  onClick={() => handleTutorSubmit(ch, false)}
                  className="px-3 py-2 rounded-xl bg-white/10 hover:bg-indigo-600/30 border border-white/15 hover:border-indigo-400/50 text-xs font-mono text-left cursor-pointer transition-all"
                >
                  {ch}
                </button>
              ))}
            </div>
          )}

          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={tutorAnswer}
              onChange={(e) => setTutorAnswer(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && tutorAnswer.trim()) handleTutorSubmit(tutorAnswer, false);
              }}
              placeholder="Or type your reasoning in your own words..."
              className="flex-1 rounded-xl border border-white/15 bg-black/40 px-3 py-2 text-xs font-mono outline-none"
            />
            <button
              onClick={() => handleTutorSubmit(tutorAnswer, false)}
              disabled={tutorLoading || !tutorAnswer.trim()}
              className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-mono font-bold cursor-pointer disabled:opacity-50"
            >
              Check Answer
            </button>
            <button
              onClick={() => handleTutorSubmit("", true)}
              disabled={tutorLoading}
              className="px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs font-mono cursor-pointer flex items-center gap-1"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span>Reveal Step</span>
            </button>
          </div>

          {tutorFeedback && (
            <div className="p-3 rounded-xl bg-black/40 border border-white/10 text-xs font-mono text-amber-200">
              {tutorFeedback}
            </div>
          )}
        </div>
      )}

      {/* Verified Multi-Domain Output */}
      {result && tutorUnlocked && (
        <div className="space-y-4">
          {tutorFeedback && (
            <div className="p-3.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-200 text-xs font-mono">
              {tutorFeedback}
            </div>
          )}

          {/* Verification & Final Answer Summary */}
          <div className={`rounded-2xl border p-5 flex flex-wrap items-center justify-between gap-4 ${cardBg}`}>
            <div className="flex items-center gap-3.5">
              {Array.isArray(result.metadata?.illustrations) && result.metadata.illustrations.length > 0 && (
                <div className="flex items-center gap-1.5 shrink-0">
                  {result.metadata.illustrations.slice(0, 2).map((asset: any) => (
                    <div
                      key={asset.id}
                      title={asset.name}
                      className="w-11 h-11 rounded-xl bg-black/40 border border-white/15 p-1.5 flex items-center justify-center shadow-inner"
                      style={{ borderColor: asset.accent_color ? `${asset.accent_color}55` : undefined }}
                    >
                      <img
                        src={asset.svg_url}
                        alt={asset.name}
                        className="w-full h-full object-contain"
                      />
                    </div>
                  ))}
                </div>
              )}
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-xs font-mono">
                  {result.verification.verified ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  ) : (
                    <XCircle className="w-4 h-4 text-amber-400" />
                  )}
                  <span className="uppercase font-bold text-cyan-300">{result.domain}</span>
                  <span className="opacity-50">•</span>
                  <span className="opacity-80">{result.verification.method}</span>
                </div>
                <div className="text-sm font-semibold">{result.verification.summary}</div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {result.complexity && (
                <div className="px-3 py-1.5 rounded-xl bg-purple-500/15 border border-purple-400/30 text-xs font-mono text-purple-200">
                  Time {result.complexity.time} | Space {result.complexity.space}
                </div>
              )}
              {result.final_answer !== null && result.final_answer !== undefined && (
                <div className="px-3 py-1.5 rounded-xl bg-emerald-500/15 border border-emerald-400/30 text-xs font-mono text-emerald-200 font-bold">
                  Result: {typeof result.final_answer === "object" ? JSON.stringify(result.final_answer) : String(result.final_answer)}
                </div>
              )}
              <div className="flex items-center gap-1.5">
                <select
                  value={videoQuality}
                  onChange={(e) => setVideoQuality(e.target.value as "low" | "medium" | "high")}
                  disabled={renderingVideo}
                  aria-label="Video Quality"
                  className="px-2 py-1.5 rounded-xl bg-white/10 border border-white/15 text-xs font-mono cursor-pointer outline-none"
                >
                  <option value="low" className="bg-slate-900">480p (Fast)</option>
                  <option value="medium" className="bg-slate-900">720p</option>
                  <option value="high" className="bg-slate-900">1080p</option>
                </select>
                <button
                  onClick={handleRenderVideo}
                  disabled={renderingVideo}
                  className="px-3 py-1.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white text-xs font-mono font-bold flex items-center gap-1.5 shadow cursor-pointer disabled:opacity-50"
                >
                  {renderingVideo ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Film className="w-3.5 h-3.5" />}
                  <span>{renderingVideo ? "Rendering Video..." : "Quick Video"}</span>
                </button>
                {onOpenInVideoStudio && (
                  <button
                    type="button"
                    onClick={() => onOpenInVideoStudio(result.problem_text, result.domain, result)}
                    className="px-3 py-1.5 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 hover:from-sky-400 hover:to-indigo-400 text-white text-xs font-semibold flex items-center gap-1.5 shadow cursor-pointer"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Studio Video Lesson</span>
                  </button>
                )}
              </div>
            </div>
          </div>

          {videoError && (
            <div className="p-3.5 rounded-xl border border-rose-500/40 bg-rose-500/10 text-rose-300 text-xs font-mono">
              {videoError}
            </div>
          )}

          {videoUrl && (
            <div className={`rounded-2xl border p-4 space-y-3 ${cardBg}`}>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-mono font-bold text-cyan-300">
                  <Film className="w-4 h-4" />
                  <span>Axiom Generated Explainer Video ({videoQuality})</span>
                </div>
                <a
                  href={videoUrl}
                  download={`axiom_${result.domain}_video.mp4`}
                  className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-mono font-bold flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download MP4</span>
                </a>
              </div>
              <video controls src={videoUrl} className="w-full max-h-[420px] rounded-xl bg-black border border-white/10" />
            </div>
          )}

          {/* Step-by-Step Cards */}
          <div className="space-y-3">
            {result.steps.map((step) => (
              <div key={step.index} className={`rounded-2xl border p-5 space-y-3 ${cardBg}`}>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="w-6 h-6 rounded-full bg-cyan-500/20 border border-cyan-400/40 text-cyan-300 text-xs font-mono font-bold flex items-center justify-center">
                      {step.index}
                    </span>
                    <h3 className="font-bold text-sm">{step.title}</h3>
                  </div>
                  <span className="text-[10px] font-mono uppercase opacity-50">{step.kind}</span>
                </div>

                {step.explanation && (
                  <p className="text-xs sm:text-sm opacity-85 whitespace-pre-line leading-relaxed">
                    {step.explanation}
                  </p>
                )}

                {step.kind === "code" && step.math_or_code && (
                  <div className="rounded-xl bg-black/70 border border-white/10 p-4 overflow-x-auto">
                    <div className="flex items-center gap-1.5 text-[10px] font-mono text-cyan-300 mb-2">
                      <Terminal className="w-3.5 h-3.5" />
                      <span>Generated Python</span>
                    </div>
                    <pre className="text-xs font-mono text-emerald-200 leading-relaxed">{step.math_or_code}</pre>
                  </div>
                )}

                {step.kind === "latex" && step.math_or_code && (
                  <div className="rounded-xl bg-black/40 border border-white/10 p-3 overflow-x-auto">
                    <KatexMath math={step.math_or_code} block={true} />
                  </div>
                )}

                {step.kind === "test_report" && step.data?.results && (
                  <div className="overflow-x-auto rounded-xl border border-white/10">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="bg-white/5 opacity-75">
                        <tr>
                          <th className="p-2.5">Case</th>
                          <th className="p-2.5">Inputs</th>
                          <th className="p-2.5">Expected</th>
                          <th className="p-2.5">Actual</th>
                          <th className="p-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {step.data.results.map((tc: any, idx: number) => (
                          <tr key={idx} className="border-t border-white/5">
                            <td className="p-2.5">{tc.label}</td>
                            <td className="p-2.5">{JSON.stringify(tc.inputs)}</td>
                            <td className="p-2.5">{JSON.stringify(tc.expected)}</td>
                            <td className="p-2.5">{JSON.stringify(tc.actual)}</td>
                            <td className="p-2.5">
                              {tc.passed ? (
                                <span className="text-emerald-400 font-bold">PASS</span>
                              ) : (
                                <span className="text-rose-400 font-bold">FAIL</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {step.kind === "table" && step.data?.headers && (
                  <div className="overflow-x-auto rounded-xl border border-white/10">
                    <table className="w-full text-center text-xs font-mono">
                      <thead className="bg-white/5">
                        <tr>
                          {step.data.headers.map((h: string, i: number) => (
                            <th key={i} className="p-2 border-b border-white/10">
                              {h}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {step.data.rows.slice(0, 16).map((row: string[], rIdx: number) => (
                          <tr key={rIdx} className="border-t border-white/5">
                            {row.map((cell, cIdx) => (
                              <td
                                key={cIdx}
                                className={`p-2 ${cell === "T" ? "text-emerald-300 font-bold" : "text-rose-300/80"}`}
                              >
                                {cell}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
