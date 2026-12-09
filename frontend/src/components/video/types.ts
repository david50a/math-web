/**
 * Shared TypeScript models for the ThetaWise Video Engine frontend components.
 */

export type ExplanationLevel = "beginner" | "intermediate" | "advanced" | "detailed";
export type VideoLanguage = "en" | "he";
export type VideoFormat = "landscape" | "vertical";
export type VideoQuality = "low" | "medium" | "high";

export interface VideoGenerationSettings {
  explanation_level: ExplanationLevel;
  language: VideoLanguage;
  video_format: VideoFormat;
  quality: VideoQuality;
  style: "executive" | "thetawise_dark" | "chalkboard" | "blueprint" | "light_academic";
  enable_remotion: boolean;
  burn_subtitles: boolean;
}

export interface VideoSceneSummary {
  scene_id: string;
  order: number;
  title: string;
  phase_label: string;
  start_time_sec: number;
  duration_sec: number;
  narration: string;
  step_refs: string[];
  formula_latex?: string | null;
  backend: string;
}

export interface VideoSolutionStep {
  step_id: string;
  step_index: number;
  title: string;
  description: string;
  latex: string;
  rule_used?: string | null;
}

export interface VideoJobData {
  job_id: string;
  status:
    | "queued"
    | "solving"
    | "planning"
    | "rendering_math"
    | "rendering_motion"
    | "generating_audio"
    | "synchronizing"
    | "composing"
    | "completed"
    | "failed"
    | "cancelled"
    | string;
  progress: number;
  stage_message: string;
  created_at?: string | null;
  updated_at?: string | null;
  error?: string | null;
  retry_count: number;
  problem?: string | null;
  language: VideoLanguage;
  format: VideoFormat;
  explanation_level: ExplanationLevel;
  duration_sec: number;
  result_url?: string | null;
  subtitles_vtt_url?: string | null;
  subtitles_srt_url?: string | null;
  lesson_title?: string | null;
  learning_objectives: string[];
  prior_knowledge: string[];
  final_answer?: string | null;
  final_answer_latex?: string | null;
  scenes: VideoSceneSummary[];
  steps: VideoSolutionStep[];
}

export interface AskStepResponse {
  job_id: string;
  scene_id?: string | null;
  step_id?: string | null;
  question: string;
  answer: string;
  step_title?: string | null;
  step_latex?: string | null;
  provider: string;
}

export function formatDurationSec(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
