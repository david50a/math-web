import React, { useState, useRef, useEffect } from "react";
import {
  MessageSquare,
  X,
  Sparkles,
  ChevronDown,
  ChevronUp,
  Trash2,
  ArrowUpRight,
  Key,
  Check,
  RefreshCw,
  AlertCircle,
  ImagePlus,
} from "lucide-react";
import { KatexMath } from "./Whiteboard";
import { ThemeType } from "../types";
import MorphOrb from "@/components/ui/ai-thiking-orb-and-input";
import DottedOrbCanvas from "./DottedOrbCanvas";

interface Message {
  role: "user" | "assistant";
  content: string;
  image?: string;
  reasoning?: string;
  source?: "engine" | "ai";
  engineDomain?: string;
  engineMethod?: string;
  verified?: boolean;
}

const THINKING_LABELS = ["Thinking", "Searching", "Analyzing", "Composing"];

const STARTER_PROMPTS = [
  { label: "Right Triangle / Pythagoras", query: "Find hypotenuse of right triangle with legs a = 3, b = 4" },
  { label: "Trig Equation", query: "Solve 2\\sin(x) - 1 = 0 on [0, 2\\pi]" },
  { label: "Circle Properties", query: "Find area and circumference of circle with radius r = 5" },
  { label: "Unit Circle Coordinates", query: "Unit circle coordinates for \\theta = \\frac{\\pi}{3}" },
  { label: "Triangle Heron's Area", query: "Find area of triangle with sides a = 5, b = 12, c = 13" },
  { label: "Trig Identity Proof", query: "Simplify \\sin^2(x) + \\cos^2(x)" },
];

function ThinkingAccordion({ reasoning }: { reasoning?: string }) {
  const [expanded, setExpanded] = useState(false);
  if (!reasoning) return null;

  return (
    <div className="mb-3 rounded-[14px] border border-white/[0.10] bg-white/[0.03] backdrop-blur-md overflow-hidden text-xs">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-3 py-2 text-slate-300 hover:text-white hover:bg-white/[0.04] transition-colors text-[11px] font-mono cursor-pointer select-none"
      >
        <span className="flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shadow-[0_0_8px_#60a5fa]" />
          <span className="font-semibold tracking-wide text-slate-200">Thought Process</span>
        </span>
        <span className="flex items-center gap-1 text-slate-400">
          <span className="text-[10px]">{expanded ? "Hide" : "Inspect"}</span>
          {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </span>
      </button>

      {expanded && (
        <div className="p-3 bg-black/50 border-t border-white/[0.08] max-h-56 overflow-y-auto font-mono text-[11px] text-slate-300/90 whitespace-pre-wrap leading-relaxed select-text scrollbar-thin scrollbar-thumb-white/15">
          {reasoning}
        </div>
      )}
    </div>
  );
}

const FormattedInlineText: React.FC<{ text: string }> = ({ text }) => {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return (
    <>
      {tokens.map((tok, i) => {
        if (!tok) return null;
        if (tok.startsWith("**") && tok.endsWith("**") && tok.length > 4) {
          return (
            <strong key={i} className="font-semibold text-white">
              {tok.slice(2, -2)}
            </strong>
          );
        }
        if (tok.startsWith("`") && tok.endsWith("`") && tok.length > 2) {
          return (
            <code
              key={i}
              className="px-1.5 py-0.5 rounded-md bg-white/[0.08] border border-white/10 font-mono text-[12px] text-cyan-200"
            >
              {tok.slice(1, -1)}
            </code>
          );
        }
        return <span key={i}>{tok}</span>;
      })}
    </>
  );
};

function FormattedChatMessage({ content }: { content?: string }) {
  if (!content) return null;
  const codeSegments = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="space-y-2 leading-relaxed">
      {codeSegments.map((segment, sIdx) => {
        if (!segment) return null;
        if (segment.startsWith("```") && segment.endsWith("```")) {
          const inner = segment.slice(3, -3).replace(/^[a-zA-Z]+\n/, "").trim();
          return (
            <pre
              key={sIdx}
              className="p-3 rounded-xl bg-black/60 border border-white/[0.12] font-mono text-[12px] text-sky-100 overflow-x-auto leading-relaxed"
            >
              <code>{inner}</code>
            </pre>
          );
        }

        const regex = /(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|\\\(.*?\\\)|(?:\$[^$\n]+\$))/g;
        const parts = segment.split(regex);
        return (
          <div key={sIdx} className="whitespace-pre-wrap">
            {parts.map((part, index) => {
              if (!part) return null;
              if (
                part.startsWith("$$") ||
                part.startsWith("\\[") ||
                part.startsWith("\\(") ||
                part.startsWith("$")
              ) {
                const isBlock = part.startsWith("$$") || part.startsWith("\\[");
                return <KatexMath key={index} math={part} block={isBlock} />;
              }
              return <FormattedInlineText key={index} text={part} />;
            })}
          </div>
        );
      })}
    </div>
  );
}

interface AIChatProps {
  solution?: any;
  currentSence?: any;
  theme?: ThemeType;
  onSolveEquation?: (equation: string) => void;
  standalone?: boolean;
  onClose?: () => void;
}

export default function AIChat({
  solution,
  currentSence,
  theme = "chalkboard",
  onSolveEquation,
  standalone = false,
  onClose,
}: AIChatProps) {
  const [isOpen, setIsOpen] = useState(standalone);
  const [mode, setMode] = useState<"chat" | "orb">("orb");
  const [message, setMessage] = useState("");
  const [attachedImage, setAttachedImage] = useState<string | null>(null);
  const [attachedImageName, setAttachedImageName] = useState<string>("");
  const [isDraggingImage, setIsDraggingImage] = useState(false);
  const [history, setHistory] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [thinkLabelIdx, setThinkLabelIdx] = useState(0);
  const [customApiKey, setCustomApiKey] = useState<string>(() => localStorage.getItem("math_api_key") || "");
  const [isKeyModalOpen, setIsKeyModalOpen] = useState(false);
  const [tempApiKey, setTempApiKey] = useState("");
  const [apiStatus, setApiStatus] = useState<{ connected: boolean; engine: string; model: string; hasKey: boolean } | null>(null);
  const [testingKey, setTestingKey] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string; latency?: number } | null>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  const loadImageFile = (file: File | null | undefined) => {
    if (!file || !file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setAttachedImage(reader.result);
        setAttachedImageName(file.name || "Uploaded image");
      }
    };
    reader.readAsDataURL(file);
  };

  // Cycle MorphOrb-style status labels while Chat Tutor is thinking
  useEffect(() => {
    if (!loading) {
      setThinkLabelIdx(0);
      return;
    }
    const id = window.setInterval(() => {
      setThinkLabelIdx((prev) => (prev + 1) % THINKING_LABELS.length);
    }, 1150);
    return () => window.clearInterval(id);
  }, [loading]);

  // Fetch API status on mount
  useEffect(() => {
    fetch("/api/chat/status")
      .then((res) => res.json())
      .then((data) => setApiStatus(data))
      .catch((err) => console.warn("Failed to fetch chat status:", err));
  }, [customApiKey]);

  // Auto-scroll to bottom of chat
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history, isOpen, mode, loading]);

  const handleTestKey = async () => {
    setTestingKey(true);
    setTestResult(null);
    const t0 = performance.now();
    try {
      const activeKey = tempApiKey.trim() || customApiKey || undefined;
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (activeKey) headers["X-API-Key"] = activeKey;

      const res = await fetch("/api/chat", {
        method: "POST",
        headers,
        body: JSON.stringify({
          messages: [{ role: "user", content: "What is 2+2?" }],
          apiKey: activeKey,
          use_engine: false,
        }),
      });

      const latency = Math.round(performance.now() - t0);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data && data.reply) {
        setTestResult({
          success: true,
          message: `Connected successfully! Latency: ${latency}ms`,
          latency,
        });
      } else {
        throw new Error("No response received");
      }
    } catch (e: any) {
      setTestResult({
        success: false,
        message: `Connection failed: ${e.message}`,
      });
    } finally {
      setTestingKey(false);
    }
  };

  const handleSaveKey = () => {
    const trimmed = tempApiKey.trim();
    if (trimmed) {
      localStorage.setItem("math_api_key", trimmed);
      setCustomApiKey(trimmed);
    } else {
      localStorage.removeItem("math_api_key");
      setCustomApiKey("");
    }
    setIsKeyModalOpen(false);
    setTestResult(null);
  };

  const handleClearKey = () => {
    localStorage.removeItem("math_api_key");
    setCustomApiKey("");
    setTempApiKey("");
    setTestResult(null);
  };

  const handleSend = async (textToSend?: string) => {
    const imgToSend = textToSend ? null : attachedImage;
    const rawText = (textToSend || message).trim();
    const text = rawText || (imgToSend ? "Solve this image" : "");
    if ((!text && !imgToSend) || loading) return;

    const userMessage: Message = {
      role: "user",
      content: text,
      image: imgToSend || undefined,
    };

    const nextHistory = [...history, userMessage];
    setHistory(nextHistory);
    if (!textToSend) {
      setMessage("");
      setAttachedImage(null);
      setAttachedImageName("");
    }
    setLoading(true);

    try {
      const contextStr = solution
        ? `The user is currently solving: ${solution.equation}. They are looking at this specific step: "${currentSence?.title} - ${currentSence?.explanation}".`
        : "";

      const activeKey = customApiKey || localStorage.getItem("math_api_key") || "";
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (activeKey) {
        headers["X-API-Key"] = activeKey;
      }

      const response = await fetch("/api/chat", {
        method: "POST",
        headers,
        body: JSON.stringify({
          messages: nextHistory.map((m) => ({ role: m.role, content: m.content })),
          context: contextStr,
          apiKey: activeKey || undefined,
          imageBase64: imgToSend || undefined,
        }),
      });

      if (!response.ok) {
        throw new Error("Chat request failed.");
      }

      const data = await response.json();
      const replyText =
        data.reply || data.response || data.message || "I'm here to help! Feel free to ask about any step or formula.";
      const reasoningText = data.reasoning;
      const modelMessage: Message = {
        role: "assistant",
        content: replyText,
        reasoning: reasoningText,
        source: data.source === "engine" ? "engine" : "ai",
        engineDomain: data.engine_domain || undefined,
        engineMethod: data.engine_method || undefined,
        verified: typeof data.verified === "boolean" ? data.verified : undefined,
      };

      setHistory((prev) => [...prev, modelMessage]);
    } catch (error: any) {
      console.error(error);
      const errorMessage: Message = {
        role: "assistant",
        content: "I'm having trouble connecting right now. Please ensure the backend is running.",
      };
      setHistory((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const handleOrbSolve = async (text: string): Promise<string> => {
    try {
      // 1. Try verified Core Engine + AI fallback through /api/chat (handles Math, Physics, Coding, Logic, & AI)
      const activeKey = customApiKey || localStorage.getItem("math_api_key") || "";
      const chatHeaders: Record<string, string> = { "Content-Type": "application/json" };
      if (activeKey) chatHeaders["X-API-Key"] = activeKey;

      const chatRes = await fetch("/api/chat", {
        method: "POST",
        headers: chatHeaders,
        body: JSON.stringify({
          messages: [...history, { role: "user", content: text }],
          apiKey: activeKey || undefined,
          use_engine: true,
        }),
      });

      if (chatRes.ok) {
        const data = await chatRes.json();
        const isEngine = data.source === "engine";
        if (isEngine && onSolveEquation && data.engine_domain === "math") {
          onSolveEquation(text);
        }

        const replyStr = String(data.reply || "Solved").trim();
        setHistory((prev) => [
          ...prev,
          { role: "user", content: text },
          {
            role: "assistant",
            content: replyStr,
            reasoning: data.reasoning || undefined,
            source: isEngine ? "engine" : "ai",
            engineDomain: data.engine_domain || undefined,
            engineMethod: data.engine_method || undefined,
            verified: typeof data.verified === "boolean" ? data.verified : undefined,
          },
        ]);

        // Concise first-line summary for the compact MorphOrb answer card
        const firstLine = replyStr
          .split("\n")[0]
          .replace(/\*\*/g, "")
          .replace(/\$/g, "")
          .trim();
        return firstLine || replyStr.slice(0, 140);
      }

      // 2. Secondary fallback to /api/solve if /api/chat was unavailable
      const token = localStorage.getItem("math_token");
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;

      const res = await fetch("/api/solve", {
        method: "POST",
        headers,
        body: JSON.stringify({ equation: text }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        return err.detail || `Unable to answer "${text}" right now.`;
      }

      const data = await res.json();
      if (onSolveEquation) onSolveEquation(text);
      const ans = data.finalAnswer ? `Ans: ${data.finalAnswer}` : "Solved";
      const summary = data.summary ? ` • ${data.summary}` : "";
      const resultString = `${ans}${summary}`;

      setHistory((prev) => [
        ...prev,
        { role: "user", content: text },
        { role: "assistant", content: resultString, source: "engine", engineDomain: "math", verified: true },
      ]);

      return resultString;
    } catch (e: any) {
      return `Solver error: ${e.message || "Failed to reach solver"}`;
    }
  };

  const ready = (message.trim().length > 0 || Boolean(attachedImage)) && !loading;

  return (
    <>
      {/* Floating Assistant Orb Launcher Button */}
      {!standalone && (
        <button
          onClick={() => setIsOpen(!isOpen)}
          className="fixed bottom-20 right-6 z-50 group relative flex items-center justify-center w-14 h-14 rounded-full cursor-pointer shadow-2xl transition-all transform hover:scale-105 active:scale-95"
          title="Open Thinking Orb AI"
        >
          {/* Underglow matching MorphOrb */}
          <div className="absolute -inset-1.5 rounded-full bg-[radial-gradient(circle,rgba(59,130,246,0.45)_0%,rgba(168,85,247,0.28)_50%,transparent_75%)] blur-md opacity-80 group-hover:opacity-100 transition duration-500" />

          {/* Frosted Orb Surface */}
          <div className="relative w-full h-full rounded-full bg-[rgba(15,17,23,0.9)] backdrop-blur-xl border border-white/[0.16] flex items-center justify-center shadow-[0_10px_28px_-5px_rgba(0,0,0,0.7),inset_0_1px_1px_rgba(255,255,255,0.14)] overflow-hidden">
            {isOpen ? (
              <X className="w-5 h-5 text-slate-200 relative z-10 transition-transform group-hover:rotate-90 duration-300" />
            ) : (
              <DottedOrbCanvas size={48} thinking={loading} />
            )}
          </div>
        </button>
      )}

      {/* Unified Thinking Orb & Chat Tutor Window */}
      {(isOpen || standalone) && (
        <div
          className={
            standalone
              ? "w-full max-w-5xl mx-auto h-[calc(100vh-140px)] min-h-[640px] rounded-[28px] flex flex-col bg-[#090c12]/96 border border-white/[0.14] shadow-[0_25px_70px_-15px_rgba(0,0,0,0.85),inset_0_1px_0_rgba(255,255,255,0.10)] backdrop-blur-2xl overflow-hidden relative"
              : "fixed bottom-28 right-6 z-50 w-[380px] sm:w-[490px] h-[590px] sm:h-[640px] rounded-[28px] flex flex-col bg-[#090c12]/96 border border-white/[0.14] shadow-[0_25px_70px_-15px_rgba(0,0,0,0.85),inset_0_1px_0_rgba(255,255,255,0.10)] backdrop-blur-2xl overflow-hidden animate-in fade-in slide-in-from-bottom-5 duration-300 relative"
          }
        >
          {/* Exact MorphOrb Ambient Radial Halo */}
          <div
            className="absolute inset-0 pointer-events-none overflow-hidden select-none"
            aria-hidden="true"
          >
            <div
              className="absolute left-1/2 top-[44%] -translate-x-1/2 -translate-y-1/2 w-[460px] h-[460px] rounded-full transition-opacity duration-500"
              style={{
                background:
                  "radial-gradient(circle, rgba(59, 130, 246, 0.22) 0%, rgba(147, 51, 234, 0.13) 36%, transparent 70%)",
                opacity: loading ? 0.95 : 0.65,
              }}
            />
          </div>

          {/* Minimalist Frosted Header */}
          <div className="relative z-10 flex items-center justify-between px-5 py-3 bg-[rgba(15,17,23,0.72)] border-b border-white/[0.08] backdrop-blur-xl">
            <div className="flex items-center gap-2.5">
              {/* Live Mini 3D Dotted Orb */}
              <div className="relative flex items-center justify-center w-8 h-8 rounded-full bg-[rgba(15,17,23,0.9)] border border-white/[0.14] shadow-[inset_0_1px_1px_rgba(255,255,255,0.12)] overflow-hidden">
                <DottedOrbCanvas size={32} thinking={loading} />
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[13.5px] font-semibold tracking-[-0.01em] text-slate-100">
                  Thinking Orb AI
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setTempApiKey(customApiKey || localStorage.getItem("math_api_key") || "");
                    setTestResult(null);
                    setIsKeyModalOpen(true);
                  }}
                  className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono flex items-center gap-1.5 cursor-pointer transition-all border ${
                    apiStatus?.hasKey || customApiKey
                      ? "bg-emerald-500/10 text-[#4ade80] border-emerald-400/25 hover:bg-emerald-500/20"
                      : "bg-white/[0.05] text-slate-300 border-white/[0.12] hover:bg-white/[0.09]"
                  }`}
                  title="API Key & LLM Engine Settings"
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      apiStatus?.hasKey || customApiKey
                        ? "bg-[#22c55e] shadow-[0_0_8px_#22c55e]"
                        : "bg-blue-400"
                    }`}
                  />
                  <Key className="w-2.5 h-2.5" />
                  <span>
                    {customApiKey
                      ? "Custom Key"
                      : apiStatus?.engine
                        ? apiStatus.engine.replace("NVIDIA ", "")
                        : "Nemotron 3.5"}
                  </span>
                </button>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              {history.length > 0 && mode === "chat" && (
                <button
                  type="button"
                  onClick={() => setHistory([])}
                  className="px-2.5 py-1 rounded-full text-[11px] font-medium text-slate-400 hover:text-slate-100 bg-white/[0.05] hover:bg-white/[0.10] border border-white/[0.10] flex items-center gap-1 transition-all cursor-pointer"
                  title="Start a new conversation"
                >
                  <Trash2 className="w-3 h-3" />
                  <span className="hidden sm:inline">New question</span>
                </button>
              )}
              {(onClose || !standalone) && (
                <button
                  type="button"
                  onClick={() => {
                    if (standalone && onClose) onClose();
                    else setIsOpen(false);
                  }}
                  className="p-1.5 rounded-full text-slate-400 hover:text-white hover:bg-white/[0.08] transition-colors cursor-pointer"
                  title="Close chat"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>

          {/* Unified Pill Mode Switcher */}
          <div className="relative z-10 flex justify-center px-4 pt-3 pb-1">
            <div className="relative flex items-center gap-1 p-1 w-full max-w-[360px] rounded-full bg-[rgba(15,17,23,0.85)] border border-white/[0.14] shadow-[0_8px_24px_-6px_rgba(0,0,0,0.6),inset_0_1px_0_rgba(255,255,255,0.10)] backdrop-blur-xl">
              <button
                type="button"
                onClick={() => setMode("orb")}
                className={`flex-1 py-1.5 px-3 rounded-full flex items-center justify-center gap-2 text-xs font-medium tracking-[-0.01em] transition-all cursor-pointer ${
                  mode === "orb"
                    ? "bg-[#3b82f6] text-white shadow-[0_0_14px_rgba(59,130,246,0.5)] border border-blue-400/50"
                    : "text-slate-400 hover:text-slate-100 border border-transparent"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Thinking Orb</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("chat");
                  window.setTimeout(() => chatInputRef.current?.focus(), 60);
                }}
                className={`flex-1 py-1.5 px-3 rounded-full flex items-center justify-center gap-2 text-xs font-medium tracking-[-0.01em] transition-all cursor-pointer ${
                  mode === "chat"
                    ? "bg-[#3b82f6] text-white shadow-[0_0_14px_rgba(59,130,246,0.5)] border border-blue-400/50"
                    : "text-slate-400 hover:text-slate-100 border border-transparent"
                }`}
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Chat Tutor</span>
              </button>
            </div>
          </div>

          {/* Mode Content */}
          {mode === "orb" ? (
            <div className="flex-1 relative flex flex-col items-center justify-center overflow-hidden">
              <div className="w-full h-full relative">
                <MorphOrb
                  onSubmit={handleOrbSolve}
                  minThinkMs={2200}
                  className="w-full h-full"
                />
              </div>
            </div>
          ) : (
            <div
              className={`flex-1 flex flex-col min-h-0 relative z-10 transition-colors ${isDraggingImage ? "ring-2 ring-inset ring-blue-400/60 bg-blue-500/5" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setIsDraggingImage(true);
              }}
              onDragLeave={() => setIsDraggingImage(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDraggingImage(false);
                const dropped = e.dataTransfer.files?.[0];
                loadImageFile(dropped);
              }}
            >
              {/* Chat Stream Area */}
              <div className="flex-1 overflow-y-auto px-5 sm:px-8 py-4 space-y-4 scrollbar-thin scrollbar-thumb-white/10 scrollbar-track-transparent">
                {history.length === 0 && !loading ? (
                  /* Empty State: Exact Thinking Orb Centered Experience */
                  <div className="h-full flex flex-col items-center justify-center text-center px-3 py-4">
                    {/* Living 3D Dotted Particle Orb */}
                    <div className="relative flex items-center justify-center mb-3">
                      <div
                        className="absolute w-44 h-44 rounded-full pointer-events-none"
                        style={{
                          background:
                            "radial-gradient(circle, rgba(59, 130, 246, 0.24) 0%, rgba(168, 85, 247, 0.14) 42%, transparent 72%)",
                        }}
                      />
                      <DottedOrbCanvas size={156} thinking={false} />
                    </div>

                    <h3 className="text-[15px] font-semibold tracking-[-0.01em] text-[#f8fafc]">
                      Ask QED Solve Tutor
                    </h3>
                    <p className="text-[12.5px] text-[#94a3b8] mt-1 max-w-sm leading-relaxed">
                      Solved deterministically by the verified <span className="text-[#4ade80] font-medium">Core Engine</span> whenever possible — with automatic <span className="text-[#60a5fa] font-medium">AI Tutor</span> fallback for open questions.
                    </p>

                    {/* Frosted MorphOrb-Styled Suggestion Chips */}
                    <div className="mt-6 w-full max-w-lg grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {STARTER_PROMPTS.map((prompt, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => handleSend(prompt.query)}
                          className="group relative overflow-hidden px-4 py-3 rounded-[16px] bg-[rgba(15,20,30,0.88)] hover:bg-[rgba(22,29,44,0.95)] border border-white/[0.12] hover:border-blue-400/45 shadow-[0_10px_24px_-8px_rgba(0,0,0,0.65),inset_0_1px_0_rgba(255,255,255,0.08)] text-left transition-all duration-200 cursor-pointer"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[12px] font-medium text-[#f1f5f9] group-hover:text-white transition-colors truncate">
                              {prompt.label}
                            </span>
                            <ArrowUpRight className="w-3.5 h-3.5 text-[#64748b] group-hover:text-[#60a5fa] shrink-0 transition-colors" />
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="max-w-2xl mx-auto w-full space-y-4 pb-2">
                    {history.map((msg, idx) => (
                      <div
                        key={idx}
                        className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"} animate-in fade-in slide-in-from-bottom-2 duration-300`}
                      >
                        {msg.role === "user" ? (
                          /* User Pill Card — mirrors MorphOrb input pill surface & aurora */
                          <div className="relative max-w-[82%] rounded-[22px] overflow-hidden px-4 py-2.5 text-[13.5px] font-medium tracking-[-0.01em] text-[#f8fafc] bg-[rgba(15,17,23,0.9)] border border-white/[0.16] shadow-[0_10px_26px_-6px_rgba(0,0,0,0.65),inset_0_1px_0_rgba(255,255,255,0.12)] backdrop-blur-xl">
                            <div
                              className="absolute inset-0 pointer-events-none opacity-45"
                              style={{
                                background:
                                  "radial-gradient(circle at 20% 50%, rgba(59,130,246,0.35), transparent 55%), radial-gradient(circle at 85% 50%, rgba(168,85,247,0.28), transparent 55%)",
                              }}
                            />
                            <div className="relative z-10 space-y-2">
                              {msg.image && (
                                <img
                                  src={msg.image}
                                  alt="Uploaded math problem"
                                  className="max-h-44 rounded-xl border border-white/15 object-contain bg-black/40"
                                />
                              )}
                              <FormattedChatMessage content={msg.content} />
                            </div>
                          </div>
                        ) : (
                          /* Assistant Answer Card — mirrors MorphOrb `.mo-card` + `.mo-a-head` + `.mo-a-dot` */
                          <div className="relative max-w-[92%] w-full sm:w-auto">
                            {/* Subtle emerald (Engine) or blue (AI) halo bloom */}
                            <div
                              className="absolute -inset-2 rounded-[26px] pointer-events-none opacity-25 blur-md"
                              style={{
                                background:
                                  msg.source === "engine"
                                    ? "radial-gradient(circle at 14% 10%, rgba(34, 197, 94, 0.38) 0%, transparent 55%)"
                                    : "radial-gradient(circle at 14% 10%, rgba(59, 130, 246, 0.32) 0%, transparent 55%)",
                              }}
                            />
                            <div className="relative rounded-[20px] px-5 py-4 bg-[rgba(15,20,30,0.94)] border border-white/[0.14] shadow-[0_16px_36px_-8px_rgba(0,0,0,0.7),inset_0_1px_0_rgba(255,255,255,0.10)] backdrop-blur-2xl text-[#f1f5f9]">
                              {/* Exact `.mo-a-head` + `.mo-a-dot` header with Engine vs AI source badge */}
                              <div className="flex items-center justify-between gap-3 mb-2.5">
                                <div
                                  className={`flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.1em] ${
                                    msg.source === "engine" ? "text-[#4ade80]" : "text-[#60a5fa]"
                                  }`}
                                >
                                  <span
                                    className={`w-[6px] h-[6px] rounded-full ${
                                      msg.source === "engine"
                                        ? "bg-[#22c55e] shadow-[0_0_8px_#22c55e]"
                                        : "bg-[#3b82f6] shadow-[0_0_8px_#3b82f6]"
                                    }`}
                                  />
                                  <span>{msg.source === "engine" ? "Verified Engine" : "AI Tutor"}</span>
                                </div>
                                <span className="text-[10px] font-mono text-[#64748b] tracking-wider uppercase truncate max-w-[180px]">
                                  {msg.source === "engine"
                                    ? `CORE • ${msg.engineDomain || "SOLVER"}`
                                    : "AI FALLBACK"}
                                </span>
                              </div>

                              {msg.reasoning && <ThinkingAccordion reasoning={msg.reasoning} />}

                              <div className="text-[13.5px] leading-[1.55] font-medium text-[#f1f5f9]">
                                <FormattedChatMessage content={msg.content} />
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    ))}

                    {/* Live Thinking State — Exact 3D Dotted Orb + MorphOrb Cycling Status Labels */}
                    {loading && (
                      <div className="flex flex-col items-center justify-center py-4 animate-in fade-in duration-300">
                        <div className="relative flex items-center justify-center">
                          <div
                            className="absolute w-32 h-32 rounded-full pointer-events-none"
                            style={{
                              background:
                                "radial-gradient(circle, rgba(59, 130, 246, 0.30) 0%, rgba(147, 51, 234, 0.16) 45%, transparent 72%)",
                            }}
                          />
                          <DottedOrbCanvas size={108} thinking={true} />
                        </div>
                        <div className="mt-1 flex items-center gap-1.5 text-[13px] font-medium tracking-[-0.01em] text-[#94a3b8]">
                          <span>{THINKING_LABELS[thinkLabelIdx]}</span>
                          <span className="mo-dots" aria-hidden="true">
                            <i />
                            <i />
                            <i />
                          </span>
                        </div>
                      </div>
                    )}
                    <div ref={chatEndRef} />
                  </div>
                )}
              </div>

              {/* Exact MorphOrb Floating Aurora Glass Input Pill */}
              <div className="relative z-20 px-4 sm:px-6 pb-5 pt-2 flex flex-col items-center gap-2">
                {/* Hidden File Input */}
                <input
                  ref={imageInputRef}
                  type="file"
                  accept="image/*"
                  className="hidden"
                  onChange={(e) => {
                    loadImageFile(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />

                {/* Uploaded Image Preview Chip */}
                {attachedImage && (
                  <div className="w-full max-w-[520px] flex items-center justify-between gap-3 px-3 py-2 rounded-2xl bg-[rgba(15,20,30,0.92)] border border-white/[0.15] shadow-lg backdrop-blur-xl animate-in fade-in slide-in-from-bottom-1 duration-200">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <img
                        src={attachedImage}
                        alt="Attached preview"
                        className="w-10 h-10 rounded-lg object-cover border border-white/15 shrink-0 bg-black/40"
                      />
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-slate-100 truncate">
                          {attachedImageName || "Image attached"}
                        </div>
                        <div className="text-[10px] text-emerald-400 font-mono">
                          Ready for Vision OCR &amp; Engine Solve
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setAttachedImage(null);
                        setAttachedImageName("");
                      }}
                      className="p-1.5 rounded-full text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer shrink-0"
                      title="Remove image"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}

                <div className="relative w-full max-w-[520px] h-[60px] rounded-full group">
                  {/* `.mo-underglow` */}
                  <div
                    className="absolute -inset-[6px] rounded-full pointer-events-none blur-[14px] transition-opacity duration-300"
                    style={{
                      background:
                        "radial-gradient(ellipse at 50% 120%, rgba(99, 102, 241, 0.35), rgba(168, 85, 247, 0.25), transparent 70%)",
                      opacity: loading ? 0.35 : 1,
                    }}
                  />

                  {/* `.mo-surface` + drifting `.mo-aurora` inside the pill */}
                  <div className="mo-surface" aria-hidden="true">
                    <div className="mo-aurora">
                      <i />
                      <i />
                      <i />
                      <i />
                    </div>
                  </div>

                  {/* `.mo-ring` crisp specular ring */}
                  <div
                    className="mo-ring group-focus-within:border-white/30"
                    aria-hidden="true"
                  />

                  {/* `.mo-input` form with exact `.mo-spark`, `.mo-field`, Image Upload button, and `.mo-send` */}
                  <form
                    className="mo-input"
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleSend();
                    }}
                    autoComplete="off"
                  >
                    <svg
                      className="mo-spark group-focus-within:text-[#60a5fa]"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M10 3.5l1.7 4.8 4.8 1.7-4.8 1.7L10 16.5l-1.7-4.8L3.5 10l4.8-1.7L10 3.5z" />
                      <path d="M18 14.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8z" />
                    </svg>
                    <input
                      ref={chatInputRef}
                      type="text"
                      value={message}
                      onChange={(e) => setMessage(e.target.value)}
                      onPaste={(e) => {
                        const items = e.clipboardData?.items;
                        if (!items) return;
                        for (let i = 0; i < items.length; i++) {
                          if (items[i].type.startsWith("image/")) {
                            loadImageFile(items[i].getAsFile());
                            break;
                          }
                        }
                      }}
                      disabled={loading}
                      placeholder={attachedImage ? "Add a question about this image…" : "Ask anything or paste/upload an image…"}
                      aria-label="Ask anything"
                      spellCheck={false}
                      className="mo-field"
                    />
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => imageInputRef.current?.click()}
                      className={`w-9 h-9 rounded-full flex items-center justify-center shrink-0 transition-all cursor-pointer border ${
                        attachedImage
                          ? "bg-emerald-500/20 text-emerald-300 border-emerald-400/40"
                          : "bg-white/[0.06] hover:bg-white/[0.14] text-slate-300 hover:text-white border-white/10"
                      }`}
                      title="Upload image (or drag & drop / paste)"
                      aria-label="Upload image"
                    >
                      <ImagePlus className="w-4 h-4" />
                    </button>
                    <button
                      type="submit"
                      disabled={!ready}
                      className="mo-send"
                      data-ready={ready ? "" : undefined}
                      aria-label="Send"
                      title="Send"
                    >
                      <svg
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.5"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        aria-hidden="true"
                      >
                        <path d="M12 19V5" />
                        <path d="M5.5 11.5L12 5l6.5 6.5" />
                      </svg>
                    </button>
                  </form>
                </div>
              </div>
            </div>
          )}

          {/* API Key Configuration Modal Overlay */}
          {isKeyModalOpen && (
            <div className="absolute inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
              <div className="w-full max-w-sm rounded-[20px] bg-[rgba(15,20,30,0.96)] border border-white/[0.15] p-5 shadow-[0_20px_50px_-10px_rgba(0,0,0,0.85),inset_0_1px_0_rgba(255,255,255,0.1)] text-left relative flex flex-col gap-4">
                {/* Modal Header */}
                <div className="flex items-center justify-between border-b border-white/10 pb-3">
                  <div className="flex items-center gap-2">
                    <div className="p-2 rounded-xl bg-blue-500/15 text-blue-400 border border-blue-400/30">
                      <Key className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-sm font-semibold text-white">AI Engine &amp; API Key</h4>
                      <p className="text-[11px] text-slate-400">Tutor &amp; Voice Intelligence</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setIsKeyModalOpen(false);
                      setTestResult(null);
                    }}
                    className="p-1 rounded-full text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                {/* Backend Engine Status */}
                <div className="p-3 rounded-xl bg-white/[0.03] border border-white/10 flex flex-col gap-1.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400 text-[11px]">Active Provider</span>
                    <span className="flex items-center gap-1.5 font-mono text-[11px] text-[#4ade80] font-medium">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#22c55e] shadow-[0_0_6px_#22c55e]" />
                      {customApiKey ? "Custom Override" : apiStatus?.engine || "NVIDIA Nemotron 3.5"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400 text-[11px]">Model</span>
                    <span className="font-mono text-[10px] text-slate-300">
                      {apiStatus?.model || "nvidia/nemotron-3.5-lightning-30b-a3b"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-400 text-[11px]">Server Key Status</span>
                    <span className={`text-[10px] font-mono ${apiStatus?.hasKey ? "text-[#4ade80]" : "text-amber-400"}`}>
                      {apiStatus?.hasKey ? "Configured in .env" : "Not configured"}
                    </span>
                  </div>
                </div>

                {/* Key Input */}
                <div className="flex flex-col gap-1.5">
                  <label className="text-[11px] font-medium text-slate-300 flex items-center justify-between">
                    <span>Custom API Key (Optional)</span>
                    {customApiKey && (
                      <button
                        type="button"
                        onClick={handleClearKey}
                        className="text-[10px] text-rose-400 hover:underline cursor-pointer"
                      >
                        Reset to Server Default
                      </button>
                    )}
                  </label>
                  <input
                    type="password"
                    value={tempApiKey}
                    onChange={(e) => setTempApiKey(e.target.value)}
                    placeholder="Paste nvapi-..., AIzaSy..., or sk-..."
                    className="w-full px-3 py-2 rounded-xl bg-black/50 border border-white/15 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-blue-400 transition-colors font-mono"
                  />
                  <p className="text-[10px] text-slate-400 leading-relaxed">
                    Leave blank to use the server's default NVIDIA Nemotron key from <code className="text-blue-300">.env</code>.
                  </p>
                </div>

                {/* Test feedback */}
                {testResult && (
                  <div
                    className={`p-2.5 rounded-xl border text-xs flex items-center gap-2 ${
                      testResult.success
                        ? "bg-emerald-500/10 border-emerald-400/30 text-emerald-300"
                        : "bg-rose-500/10 border-rose-400/30 text-rose-300"
                    }`}
                  >
                    {testResult.success ? <Check className="w-3.5 h-3.5 shrink-0" /> : <AlertCircle className="w-3.5 h-3.5 shrink-0" />}
                    <span className="text-[11px] leading-tight">{testResult.message}</span>
                  </div>
                )}

                {/* Action Buttons */}
                <div className="flex items-center gap-2 pt-1">
                  <button
                    type="button"
                    onClick={handleTestKey}
                    disabled={testingKey}
                    className="flex-1 py-2 px-3 rounded-full bg-white/[0.06] hover:bg-white/[0.12] border border-white/15 text-xs font-medium text-slate-200 flex items-center justify-center gap-1.5 transition-colors cursor-pointer disabled:opacity-50"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${testingKey ? "animate-spin" : ""}`} />
                    <span>{testingKey ? "Testing..." : "Test Connection"}</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleSaveKey}
                    className="flex-1 py-2 px-3 rounded-full bg-[#3b82f6] hover:bg-[#2563eb] text-xs font-medium text-white shadow-[0_0_14px_rgba(59,130,246,0.5)] transition-all cursor-pointer"
                  >
                    Save Changes
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}
