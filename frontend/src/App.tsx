import React, { useState, useEffect, useRef } from "react";
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Sparkles,
  Cpu,
  Volume2,
  VolumeX,
  HelpCircle,
  RefreshCw,
  ChevronRight,
  Layers,
  AlertCircle,
  Clock,
  Sliders,
  Maximize2,
  User,
  LogOut,
  Star,
  ImagePlus,
  Camera,
  Upload,
  X,
  Check,
  Scan,
  BookOpen,
  Mic,
  MicOff,
  GraduationCap,
  Scroll,
  Shapes,
  MessageSquare,
  Palette,
  ChevronDown,
  Grid,
  Brain,
  TrendingUp,
  ShieldCheck,
  Compass,
  Boxes,
  Database,
  Film
} from "lucide-react";
import FunctionAnalyzer from "./components/FunctionAnalyzer";
import VideoGenerator from "./components/video/VideoGenerator";
import ProofEngine from "./components/ProofEngine";
import GeometrySolver from "./components/GeometrySolver";
import ComplexStudio from "./components/ComplexStudio";
import VectorStudio from "./components/VectorStudio";
import AxiomReasoningStudio from "./components/AxiomReasoningStudio";
import MathGraph from "./components/MathGraph";

import UnifiedBoardContainer from "./components/boards/UnifiedBoardContainer";
import Whiteboard, { KatexMath } from "./components/Whiteboard";
import { EquationSolution, VideoScene, ThemeType, NarratorType, PaymentInvoice } from "./types";
import AuthModal from "./components/AuthModal";
import AccountSettingsModal from "./components/AccountSettingsModal";
import DatabaseHubModal from "./components/DatabaseHubModal";
import CyberShieldModal from "./components/CyberShieldModal";
import PaymentModal from "./components/PaymentModal";
import AIChat from "./components/AIChat";
import Explanation from "./components/Explanation";
import WordProblemSolver from "./components/WordProblemSolver";
import VoiceAssistant from "./components/VoiceAssistant";
import ShapeInspectorModal from "./components/ShapeInspectorModal";
import QEDLogo from "./components/QEDLogo";
import KineticMatrix, { parseMatrixFromText } from "@/components/ui/kinetic-matrix";
import {
  createSpeechRecognition,
  parseSpokenMath,
  cleanLatexForSpeech,
  getBestHumanVoice,
  initSpeechVoices,
  getVoiceDisplayName,
  VoicePersona,
} from "./utils/speechUtils";

// Static reference presets for instant exploration
const PRESET_EQUATIONS = [
  { name: "2-Var Linear System", expr: "2x + 3y = 8, x - y = -1" },
  { name: "3-Var Linear System", expr: "x + y + z = 6, 2x - y + z = 3, x - y - z = 0" },
  { name: "Trig Equation", expr: "sin(x) = 0.5" },
  { name: "Unit Circle", expr: "unit_circle(pi/3)" },
  { name: "Distance Formula", expr: "distance([1, 2], [4, 6])" },
  { name: "Midpoint Formula", expr: "midpoint([2, -4], [6, 8])" },
  { name: "Pythagorean", expr: "pythagorean(3, 4)" },
  { name: "Dynamic Triangle", expr: "triangle(3, 4, 5)" },
  { name: "Circle Area", expr: "circle(5)" },
  { name: "Translate Circle", expr: "translate(circle, 2, -1)" },
  { name: "Rotate Square", expr: "rotate(square, 45)" },
  { name: "Derive Quadratic", expr: "x^2 - 5x + 6" },
  { name: "Integrate Quadratic", expr: "integrate(x^2 - 5x + 6)" },
  { name: "2×2 Determinant", expr: "det([[1, 2], [3, 4]])" },
  { name: "Matrix × Matrix", expr: "[[1, 2], [3, 4]] * [[5, 6], [7, 8]]" },
  { name: "Constant × Matrix", expr: "3 * [[1, 2], [3, 4]]" },
  { name: "3×3 3D Matrix", expr: "[[2, 0, 1], [0, 1, 0], [1, 0, 2]]" },
  { name: "4×4 4D Tesseract", expr: "[[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]" },
  { name: "Matrix Eigenvalue", expr: "eigen([[1, 2], [2, 1]])" },
  { name: "Statistics Mean", expr: "mean([10, 20, 30, 40, 50])" },
  { name: "5-Number Summary", expr: "summary([12, 15, 18, 20, 24, 28, 30, 45])" },
  { name: "Linear Regression", expr: "regression([(1, 2), (2, 3), (3, 5), (4, 4), (5, 7)])" },
  { name: "Normal Z-Score", expr: "z_score([10, 20, 30, 40, 50], 35)" },
  { name: "Binomial Dist", expr: "binomial(10, 3, 0.5)" },
  { name: "Complex Polar Form", expr: "polar(3 + 4i)" },
  { name: "Roots of Unity", expr: "roots(1, 5)" },
  { name: "Vector Dot Product", expr: "dot([1, 2, 3], [4, 5, 6])" },
  { name: "3D Cross Product", expr: "cross([1, 2, 3], [3, -1, 2])" },
  { name: "Vector Projection", expr: "proj([4, 3], [2, 0])" }
];

interface ThemeInfo {
  bg: string;
  border: string;
  accent: string;
  text: string;
  muted: string;
  dot: string;
  label: string;
  subtitle?: string;
  bestFor?: string;
  vibe?: string;
  isFlagship?: boolean;
  isLight?: boolean;
}

const THEME_CLASSES: Record<ThemeType, ThemeInfo> = {
  executive: {
    bg: "bg-executive-canvas bg-[#090b10]",
    border: "border-[#1f2633]",
    accent: "text-[#3b82f6]",
    text: "text-[#f4f6fa]",
    muted: "text-[#8b949e]",
    dot: "bg-[#3b82f6] ring-2 ring-[#3b82f6]/30",
    label: "Executive Graphite",
    subtitle: "Clean Research & Enterprise",
    bestFor: "Distraction-free mathematical solving, video lessons, and publication-grade presentations.",
    vibe: "Deep charcoal graphite (#090B10), razor-sharp silver hairline borders (#1F2633), crisp alabaster text, and restrained cobalt accents.",
    isFlagship: true
  },
  blueprint: {
    bg: "bg-blueprint-canvas bg-[#0b1329]",
    border: "border-cyan-500/40",
    accent: "text-cyan-400",
    text: "text-cyan-100",
    muted: "text-cyan-300/70",
    dot: "bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.7)]",
    label: "The Architect's Blueprint",
    subtitle: "Technical & Analytical",
    bestFor: "Advanced math tools, linear algebra visualizers, algorithmic demos, or engineering calculators.",
    vibe: "Technical drafting papers, isometric grid patterns, fine 1px structural lines, and monospace typography.",
    isFlagship: true
  },
  chalkboard: {
    bg: "bg-blackboard-canvas bg-[#111813]",
    border: "border-amber-900/40",
    accent: "text-amber-300",
    text: "text-[#f5f5ed]",
    muted: "text-amber-200/70",
    dot: "bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.6)]",
    label: "Chalk & Scholar",
    subtitle: "Classic Academic / Modern Blackboard",
    bestFor: "Educational platforms, lecture notes, theorem solvers, and step-by-step proofs.",
    vibe: "A clean, modern take on university blackboards and polished monograph typography (reminiscent of 3Blue1Brown or classic Springer-Verlag texts).",
    isFlagship: true
  },
  cosmos: {
    bg: "bg-cosmos-canvas bg-[#120a2a]",
    border: "border-purple-500/40",
    accent: "text-purple-300",
    text: "text-purple-100",
    muted: "text-purple-300/70",
    dot: "bg-purple-400 shadow-[0_0_10px_rgba(168,85,247,0.8)]",
    label: "Generative Cosmos / Sacred Geometry",
    subtitle: "Visual & Exploratory",
    bestFor: "Visual math sandboxes (fractals, Mandelbrot sets, cellular automata, Fourier transforms).",
    vibe: "Dark, ambient, and fluid—framing mathematics as the hidden fabric of nature and physics.",
    isFlagship: true
  },
  lightAcademic: {
    bg: "bg-light-academic-canvas bg-[#ffffff]",
    border: "border-[#CBD5E1]",
    accent: "text-[#2563EB]",
    text: "text-[#0F172A]",
    muted: "text-[#475569]",
    dot: "bg-[#2563EB] shadow-[0_0_8px_rgba(37,99,235,0.4)]",
    label: "Light Academic",
    subtitle: "Clean & Trustworthy",
    bestFor: "Clean, high-trust environment for rigorous math solving, textbook problem exploration, and paper proof verification.",
    vibe: "Pure white cards (#FFFFFF), crisp slate text (#0F172A), cobalt blue primary (#2563EB), and vivid purple accents (#7C3AED).",
    isFlagship: true,
    isLight: true
  },
  darkAI: {
    bg: "bg-dark-ai-canvas bg-[#0b1020]",
    border: "border-[#273449]",
    accent: "text-[#6366F1]",
    text: "text-[#F8FAFC]",
    muted: "text-[#94A3B8]",
    dot: "bg-[#6366F1] shadow-[0_0_8px_rgba(99,102,241,0.7)]",
    label: "Dark AI",
    subtitle: "Next-Gen AI Core",
    bestFor: "Default dark theme for deep algorithmic focus, neural tensor graphing, and modern AI math tutoring.",
    vibe: "Deep neural background (#0B1020), slate dark cards (#111827), indigo primary (#6366F1), and cyan highlights (#06B6D4).",
    isFlagship: true
  },
  notebook: {
    bg: "bg-notebook-canvas bg-[#FAF8F3]",
    border: "border-[#D1C7B7]",
    accent: "text-[#1E40AF]",
    text: "text-[#242018]",
    muted: "text-[#574E3F]",
    dot: "bg-[#1E40AF] shadow-[0_0_8px_rgba(30,64,175,0.4)]",
    label: "Notebook",
    subtitle: "Digital Math Notebook",
    bestFor: "Simulating a mathematician's authentic personal lab notebook, scratchpad algebra, and study notes.",
    vibe: "Warm ivory paper (#FAF8F3), quadrille graph lines, Parker fountain pen blue (#1E40AF), and red margin indicators.",
    isFlagship: true,
    isLight: true
  },
  glassmorphic: {
    bg: "bg-[#120826]",
    border: "border-purple-500/30",
    accent: "text-fuchsia-400",
    text: "text-purple-100",
    muted: "text-purple-300/70",
    dot: "bg-fuchsia-500",
    label: "Glass Space"
  },
  darkroom: {
    bg: "bg-[#09090b]",
    border: "border-zinc-800",
    accent: "text-red-400",
    text: "text-zinc-100",
    muted: "text-zinc-400",
    dot: "bg-red-500",
    label: "Laser Dark"
  },
  cyberpunk: {
    bg: "bg-[#0d0914]",
    border: "border-yellow-500/40",
    accent: "text-yellow-400",
    text: "text-yellow-100",
    muted: "text-yellow-300/70",
    dot: "bg-yellow-400",
    label: "Cyber Neon"
  },
  sunset: {
    bg: "bg-[#1c0f0a]",
    border: "border-amber-800/40",
    accent: "text-amber-400",
    text: "text-amber-100",
    muted: "text-amber-300/70",
    dot: "bg-amber-500",
    label: "Amber Sunset"
  },
  synthwave: {
    bg: "bg-[#14061f]",
    border: "border-pink-500/40",
    accent: "text-pink-400",
    text: "text-pink-100",
    muted: "text-pink-300/70",
    dot: "bg-pink-500",
    label: "Synthwave"
  },
  nordic: {
    bg: "bg-[#0b1219]",
    border: "border-slate-700/50",
    accent: "text-sky-300",
    text: "text-slate-100",
    muted: "text-slate-400",
    dot: "bg-sky-400",
    label: "Nordic Clean"
  },
  matrix: {
    bg: "bg-[#040d06]",
    border: "border-green-600/40",
    accent: "text-green-400",
    text: "text-green-100",
    muted: "text-green-300/70",
    dot: "bg-green-500",
    label: "Matrix Terminal"
  },
  royal: {
    bg: "bg-[#180814]",
    border: "border-amber-500/30",
    accent: "text-amber-300",
    text: "text-amber-100",
    muted: "text-amber-200/70",
    dot: "bg-amber-400",
    label: "Royal Velvet"
  }
};


export default function App() {
  const [equationInput, setEquationInput] = useState<string>("");
  const extractedMatrix = React.useMemo(() => parseMatrixFromText(equationInput), [equationInput]);
  const [loading, setLoading] = useState<boolean>(false);
  const [solution, setSolution] = useState<EquationSolution | null>(null);
  const [activeSceneIndex, setActiveSceneIndex] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speed, setSpeed] = useState<number>(1.0); // Speed multiplier: 0.5x, 1x, 1.5x, 2x
  const [theme, setTheme] = useState<ThemeType>(() => { return (localStorage.getItem("math_theme") as ThemeType || "executive"); });
  const [narrator, setNarrator] = useState<NarratorType>("natural");
  const [typingProgress, setTypingProgress] = useState<number>(0);
  const [statusMessage, setStatusMessage] = useState<string>("");
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [videoUrl, setVideoUrl] = useState<string | null>(null);
  const [renderingVideo, setRenderingVideo] = useState<boolean>(false);
  const [videoQuality, setVideoQuality] = useState<string>("medium");
  const [currentView, setCurrentView] = useState<"dashboard" | "methods" | "matrix" | "aichat" | "word_problems" | "functions" | "proofs" | "geometry" | "complex" | "vectors" | "reasoning" | "video_lesson">("dashboard");
  const [videoSeed, setVideoSeed] = useState<{ problem: string; domainHint?: string; domainResult?: Record<string, any> | null } | null>(null);
  const [showMatrixBackground, setShowMatrixBackground] = useState<boolean>(true);


  // Auth & Session States
  const [userToken, setUserToken] = useState<string | null>(localStorage.getItem("math_token"));
  const [refreshToken, setRefreshToken] = useState<string | null>(localStorage.getItem("math_refresh_token"));
  const [userEmail, setUserEmail] = useState<string | null>(localStorage.getItem("math_email"));
  const [userName, setUserName] = useState<string | null>(localStorage.getItem("math_user_name"));
  const [authProvider, setAuthProvider] = useState<string | null>(localStorage.getItem("math_provider") || "email");
  const [isPremium, setIsPremium] = useState<boolean>(localStorage.getItem("math_premium") === "true");
  const [guestSolvesCount, setGuestSolvesCount] = useState<number>(parseInt(localStorage.getItem("math_guest_solves") || "0", 10));
  const [guestLimitNotice, setGuestLimitNotice] = useState<string | null>(null);

  // Modal Control States
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState<"signin" | "signup" | "forgot">("signin");
  const [isAccountSettingsOpen, setIsAccountSettingsOpen] = useState(false);
  const [isPaymentModalOpen, setIsPaymentModalOpen] = useState(false);
  const [isCyberModalOpen, setIsCyberModalOpen] = useState(false);
  const [isDatabaseHubOpen, setIsDatabaseHubOpen] = useState(false);
  const [isThemeMenuOpen, setIsThemeMenuOpen] = useState(false);
  const [isLabsMenuOpen, setIsLabsMenuOpen] = useState(false);
  const [isToolsMenuOpen, setIsToolsMenuOpen] = useState(false);
  const [showAllPresets, setShowAllPresets] = useState(false);
  const [paymentSuccessInvoice, setPaymentSuccessInvoice] = useState<PaymentInvoice | null>(null);
  const handleTheme = (newTheme: ThemeType) => {
    setTheme(newTheme);
    localStorage.setItem('math_theme', newTheme);
  };

  // Check for Stripe Checkout success/cancel return parameters
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const paymentSuccess = params.get("payment_success");
    const sessionId = params.get("session_id");
    const paymentCancel = params.get("payment_cancel");

    if (paymentSuccess === "true" && sessionId) {
      const activeToken = localStorage.getItem("math_token");
      fetch(`/api/payment/verify-session?session_id=${encodeURIComponent(sessionId)}`, {
        headers: activeToken ? { Authorization: `Bearer ${activeToken}` } : {}
      })
        .then(res => res.json())
        .then(data => {
          if (data.success && data.invoice) {
            setIsPremium(true);
            localStorage.setItem("math_premium", "true");
            setPaymentSuccessInvoice(data.invoice);
            setIsPaymentModalOpen(true);
          }
        })
        .catch(err => {
          console.error("Failed to verify Stripe checkout session:", err);
        })
        .finally(() => {
          window.history.replaceState({}, document.title, window.location.pathname);
        });
    } else if (paymentCancel === "true") {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);

  // Initialize speech voices cache on mount
  useEffect(() => {
    initSpeechVoices();
  }, []);

  // Attempt automatic token refresh
  const tryRefreshToken = async (refreshTok: string): Promise<boolean> => {
    try {
      const res = await fetch("/api/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshTok })
      });
      if (res.ok) {
        const data = await res.json();
        setUserToken(data.session_token);
        setRefreshToken(data.refresh_token);
        setUserEmail(data.email);
        setUserName(data.display_name || data.email.split("@")[0]);
        setIsPremium(data.is_premium);
        localStorage.setItem("math_token", data.session_token);
        localStorage.setItem("math_refresh_token", data.refresh_token);
        localStorage.setItem("math_email", data.email);
        localStorage.setItem("math_user_name", data.display_name || data.email.split("@")[0]);
        localStorage.setItem("math_premium", String(data.is_premium));
        return true;
      }
    } catch {
      // Refresh failed
    }
    return false;
  };

  // Verify token on mount and fetch database history
  useEffect(() => {
    if (userToken) {
      fetch("/api/auth/me", {
        headers: { "Authorization": `Bearer ${userToken}` }
      })
        .then(async res => {
          if (res.ok) return res.json();
          const curRefresh = localStorage.getItem("math_refresh_token");
          if (curRefresh) {
            const refreshed = await tryRefreshToken(curRefresh);
            if (refreshed) return null;
          }
          throw new Error("Invalid token");
        })
        .then(data => {
          if (!data) return;
          setIsPremium(data.is_premium);
          setUserEmail(data.email);
          setUserName(data.display_name || data.email.split("@")[0]);
          setAuthProvider(data.provider || "email");
          localStorage.setItem("math_premium", String(data.is_premium));
          localStorage.setItem("math_email", data.email);
          localStorage.setItem("math_user_name", data.display_name || data.email.split("@")[0]);
          localStorage.setItem("math_provider", data.provider || "email");

          // Synchronize calculation history from database
          fetch("/api/history", {
            headers: { "Authorization": `Bearer ${userToken}` }
          })
            .then(hRes => hRes.ok ? hRes.json() : null)
            .then(hData => {
              if (hData?.items?.length) {
                setHistoryList(hData.items.slice(0, 15).map((item: any) => ({
                  equation: item.equation,
                  type: item.problem_type || "Saved Calculation",
                  completed: true,
                  date: item.created_at ? new Date(item.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "Recent"
                })));
              }
            })
            .catch(() => { });
        })
        .catch(() => {
          handleSignOut();
        });
    }
  }, [userToken]);

  const handleSignOut = () => {
    if (userToken) {
      fetch("/api/auth/signout", {
        method: "POST",
        headers: { "Authorization": `Bearer ${userToken}` }
      }).catch(() => { });
    }
    setUserToken(null);
    setRefreshToken(null);
    setUserEmail(null);
    setUserName(null);
    setAuthProvider(null);
    setIsPremium(false);
    localStorage.removeItem("math_token");
    localStorage.removeItem("math_refresh_token");
    localStorage.removeItem("math_email");
    localStorage.removeItem("math_user_name");
    localStorage.removeItem("math_provider");
    localStorage.removeItem("math_premium");
  };

  const handleAuthSuccess = (
    token: string,
    email: string,
    premium: boolean,
    extra?: { refreshToken?: string; displayName?: string; avatarUrl?: string; provider?: string }
  ) => {
    setUserToken(token);
    setUserEmail(email);
    setIsPremium(premium);
    localStorage.setItem("math_token", token);
    localStorage.setItem("math_email", email);
    localStorage.setItem("math_premium", String(premium));

    if (extra?.refreshToken) {
      setRefreshToken(extra.refreshToken);
      localStorage.setItem("math_refresh_token", extra.refreshToken);
    }
    const name = extra?.displayName || email.split("@")[0];
    setUserName(name);
    localStorage.setItem("math_user_name", name);

    if (extra?.provider) {
      setAuthProvider(extra.provider);
      localStorage.setItem("math_provider", extra.provider);
    }
    setGuestLimitNotice(null);
  };


  // Local history queue for render queue
  const [historyList, setHistoryList] = useState<Array<{ equation: string, type: string, completed: boolean, date: string }>>([
    { equation: "x^2 - 5x + 6", type: "Calculus Derivative", completed: true, date: "17:15" },
    { equation: "integrate(x^2 - 5x + 6)", type: "Calculus Integral", completed: true, date: "17:10" },
    { equation: "det([[1, 2], [3, 4]])", type: "Linear Algebra Det", completed: true, date: "17:05" }
  ]);

  const [isOcrLoading, setIsOcrLoading] = useState(false);
  const [isOcrModalOpen, setIsOcrModalOpen] = useState(false);
  const [isShapeModalOpen, setIsShapeModalOpen] = useState(false);
  const [ocrPreviewImage, setOcrPreviewImage] = useState<string | null>(null);
  const [ocrExtractedMath, setOcrExtractedMath] = useState("");
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [isRecordingMainInput, setIsRecordingMainInput] = useState(false);
  const mainRecognitionRef = useRef<any>(null);

  const formatOcrPreviewToLatex = (input: string): string => {
    if (!input) return "";
    let res = input.trim();

    // Convert determinant of matrix: det([[...], [...]])
    res = res.replace(/det\(\s*\[\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*\]\s*\)/gi, (_m, r1, r2) => {
      const c1 = r1.split(',').map((x: string) => x.trim()).join(' & ');
      const c2 = r2.split(',').map((x: string) => x.trim()).join(' & ');
      return `\\det\\begin{pmatrix}${c1} \\\\ ${c2}\\end{pmatrix}`;
    });
    res = res.replace(/det\(\s*\[\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*\]\s*\)/gi, (_m, r1, r2, r3) => {
      const c1 = r1.split(',').map((x: string) => x.trim()).join(' & ');
      const c2 = r2.split(',').map((x: string) => x.trim()).join(' & ');
      const c3 = r3.split(',').map((x: string) => x.trim()).join(' & ');
      return `\\det\\begin{pmatrix}${c1} \\\\ ${c2} \\\\ ${c3}\\end{pmatrix}`;
    });

    // Convert raw 2x2 matrix: [[a, b], [c, d]]
    res = res.replace(/\[\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*\]/g, (_m, r1, r2) => {
      const c1 = r1.split(',').map((x: string) => x.trim()).join(' & ');
      const c2 = r2.split(',').map((x: string) => x.trim()).join(' & ');
      return `\\begin{pmatrix}${c1} \\\\ ${c2}\\end{pmatrix}`;
    });

    // Convert raw 3x3 matrix: [[...], [...], [...]]
    res = res.replace(/\[\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*,\s*\[(.*?)\]\s*\]/g, (_m, r1, r2, r3) => {
      const c1 = r1.split(',').map((x: string) => x.trim()).join(' & ');
      const c2 = r2.split(',').map((x: string) => x.trim()).join(' & ');
      const c3 = r3.split(',').map((x: string) => x.trim()).join(' & ');
      return `\\begin{pmatrix}${c1} \\\\ ${c2} \\\\ ${c3}\\end{pmatrix}`;
    });

    res = res.replace(/integrate\((.*?)\)/gi, "\\int $1 dx");
    res = res.replace(/derive\((.*?)\)/gi, "\\frac{d}{dx}\\left[$1\\right]");
    res = res.replace(/sqrt\((.*?)\)/gi, "\\sqrt{$1}");
    res = res.replace(/\*/g, " \\cdot ");
    return res;
  };

  const fileInputRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);

  // Main prompt speech-to-text dictation
  const toggleMainVoice = () => {
    if (isRecordingMainInput) {
      if (mainRecognitionRef.current) {
        mainRecognitionRef.current.stop();
      }
      setIsRecordingMainInput(false);
      return;
    }

    const recognition = createSpeechRecognition();
    if (!recognition) {
      alert("Speech recognition is not supported in this browser. Please use Chrome, Edge, or Safari.");
      return;
    }

    recognition.onstart = () => {
      setIsRecordingMainInput(true);
      setStatusMessage("Listening to spoken math equation...");
    };

    recognition.onresult = (event: any) => {
      let finalTranscript = "";
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        finalTranscript += event.results[i][0].transcript;
      }
      if (finalTranscript) {
        const parsed = parseSpokenMath(finalTranscript);
        setEquationInput(parsed);
      }
    };

    recognition.onerror = (event: any) => {
      console.warn("Main voice recognition error:", event.error);
      setIsRecordingMainInput(false);
      setStatusMessage("");
    };

    recognition.onend = () => {
      setIsRecordingMainInput(false);
      setStatusMessage("");
    };

    mainRecognitionRef.current = recognition;
    try {
      recognition.start();
    } catch (e) {
      console.warn("Failed to start voice recognition:", e);
      setIsRecordingMainInput(false);
    }
  };

  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      mediaStreamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setIsCameraActive(true);
    } catch (err: any) {
      console.error("Camera access failed:", err);
      setStatusMessage("Could not access camera. Please allow camera permissions or upload an image file.");
    }
  };

  const stopCamera = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach(track => track.stop());
      mediaStreamRef.current = null;
    }
    setIsCameraActive(false);
  };

  const captureCameraSnapshot = () => {
    if (!videoRef.current) return;
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);
      const base64 = canvas.toDataURL("image/png");
      stopCamera();
      processOcrImage(base64);
    }
  };

  const processOcrImage = async (base64data: string) => {
    setOcrPreviewImage(base64data);
    setIsOcrLoading(true);
    setStatusMessage("Extracting math from image...");

    try {
      const response = await fetch("/api/ocr", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ imageBase64: base64data })
      });

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.error || "OCR failed.");
      }

      const data = await response.json();
      setOcrExtractedMath(data.equation || "");
      setStatusMessage("Math extracted successfully!");
      setTimeout(() => setStatusMessage(""), 3000);
    } catch (err: any) {
      console.error(err);
      setStatusMessage(`OCR Error: ${err.message}`);
    } finally {
      setIsOcrLoading(false);
    }
  };

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onloadend = () => {
      const base64data = reader.result as string;
      setIsOcrModalOpen(true);
      processOcrImage(base64data);
    };
    reader.readAsDataURL(file);

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const activeSceneRef = useRef<number>(0);
  const timerRef = useRef<any>(null);
  const typingTimerRef = useRef<any>(null);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  // Sync activeSceneRef for timers
  useEffect(() => {
    activeSceneRef.current = activeSceneIndex;
  }, [activeSceneIndex]);

  // Load standard preset on mount
  useEffect(() => {
    handleSolve("x^2 - 5x + 6");
  }, []);

  // Handle auto-typing subtitle animation & text-to-speech narration loop
  useEffect(() => {
    if (!solution || !solution.scenes || solution.scenes.length === 0) return;

    const activeScene = solution.scenes[activeSceneIndex];
    if (!activeScene) return;

    // Reset typing layout
    setTypingProgress(0);
    clearInterval(typingTimerRef.current);

    // Speed modifiers
    const textLength = activeScene.explanation.length;
    let baseInterval = 25; // millisecond per letter
    if (speed === 0.5) baseInterval = 45;
    if (speed === 1.5) baseInterval = 15;
    if (speed === 2.0) baseInterval = 8;

    let lettersTyped = 0;
    typingTimerRef.current = setInterval(() => {
      lettersTyped += 1;
      const progress = Math.min(lettersTyped / textLength, 1);
      setTypingProgress(progress);
      if (progress >= 1) {
        clearInterval(typingTimerRef.current);
      }
    }, baseInterval);

    // Speak Math Solution Narration using synthesis API
    if (narrator !== "mute" && !isMuted) {
      triggerAudioNarration(activeScene.explanation);
    } else {
      stopSpeech();
    }

    return () => {
      clearInterval(typingTimerRef.current);
    };
  }, [activeSceneIndex, solution, speed, narrator, isMuted]);

  // Audio trigger using human neural voices and natural mathematical speech
  const triggerAudioNarration = (text: string) => {
    try {
      if (typeof window === "undefined" || !window.speechSynthesis) return;

      // Stop ongoing voice
      window.speechSynthesis.cancel();

      // Clean LaTeX commands from narrative audio output so it speaks natural human mathematical language
      const cleanerSpeech = cleanLatexForSpeech(text);
      if (!cleanerSpeech) return;

      const utterance = new SpeechSynthesisUtterance(cleanerSpeech);

      // Select appropriate synthesized tone profile
      const persona: VoicePersona =
        narrator === "assistant" ? "scholar" : narrator === "cyborg" ? "friendly" : "natural";
      const humanVoice = getBestHumanVoice({ persona });

      if (humanVoice) {
        utterance.voice = humanVoice;
      }

      // Natural human pitch and conversational cadence
      utterance.pitch = 1.0;
      utterance.rate = Math.min(1.4, Math.max(0.75, 0.98 * speed));

      utteranceRef.current = utterance;
      window.speechSynthesis.speak(utterance);
    } catch (e) {
      console.warn("Speech Synthesis blocked or unsupported in current environment.", e);
    }
  };

  const stopSpeech = () => {
    try {
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    } catch { }
  };

  // Video timeline play interval manager
  useEffect(() => {
    if (isPlaying) {
      // Scene duration calculation based on paragraph length & current timing speed
      const determineDuration = () => {
        if (!solution || !solution.scenes[activeSceneIndex]) return 6000;
        const textLen = solution.scenes[activeSceneIndex].explanation.length;
        // Approx 150ms per letter, divided by play speed
        const calcTime = Math.max(4500, textLen * 45);
        return calcTime / speed;
      };

      const setNextStepTimer = () => {
        const ms = determineDuration();
        timerRef.current = setTimeout(() => {
          if (!solution) return;
          const nextIndex = activeSceneRef.current + 1;
          if (nextIndex < solution.scenes.length) {
            setActiveSceneIndex(nextIndex);
            setNextStepTimer();
          } else {
            // Loop back to first scene smoothly
            setActiveSceneIndex(0);
            setNextStepTimer();
          }
        }, ms);
      };

      setNextStepTimer();
    } else {
      clearTimeout(timerRef.current);
      stopSpeech();
    }

    return () => {
      clearTimeout(timerRef.current);
    };
  }, [isPlaying, activeSceneIndex, solution, speed]);

  // Query Backend solver (either mock fallback template or true Gemini parsing engine)
  const handleSolve = async (eq: string) => {
    if (!eq || eq.trim() === "") return;

    // Enforce guest limits for unauthenticated visitors
    if (!userToken) {
      const MAX_GUEST_SOLVES = 5;
      const count = parseInt(localStorage.getItem("math_guest_solves") || "0", 10);
      if (count >= MAX_GUEST_SOLVES) {
        setGuestLimitNotice(`You have completed ${MAX_GUEST_SOLVES} free guest calculations. Create a free Scholar account or sign in to unlock unlimited equations, 1080p Manim animations, and cloud notebook persistence.`);
        setAuthModalMode("signup");
        setIsAuthModalOpen(true);
        setStatusMessage("Guest limit reached (5/5). Sign in to continue.");
        return;
      }
      const newCount = count + 1;
      setGuestSolvesCount(newCount);
      localStorage.setItem("math_guest_solves", String(newCount));
    }

    setLoading(true);
    setStatusMessage("Parsing expression syntax...");
    stopSpeech();
    setIsPlaying(false);

    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json"
      };
      if (userToken) {
        headers["Authorization"] = `Bearer ${userToken}`;
      }

      const response = await fetch("/api/solve", {
        method: "POST",
        headers,
        body: JSON.stringify({ equation: eq })
      });

      if (response.status === 403) {
        const errData = await response.json().catch(() => ({}));
        setIsPaymentModalOpen(true);
        throw new Error(errData.detail || "You have reached the free solve limit. Please upgrade to Pro.");
      }

      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || "Mathematical parsing service returned an error status.");
      }

      const data: EquationSolution = await response.json();
      setSolution(data);
      setActiveSceneIndex(0);
      setStatusMessage("");

      // Prepend to interactive output render list and move to top if already exists
      const filtered = historyList.filter((h) => h.equation.toLowerCase() !== eq.toLowerCase());
      const now = new Date();
      const timeStr = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
      setHistoryList([
        { equation: eq, type: data.equationType || "Parsed Equation", completed: true, date: timeStr },
        ...filtered.slice(0, 5)
      ]);

      // Automatically persist calculation to user's database account
      if (userToken) {
        fetch("/api/history", {
          method: "POST",
          headers: {
            "Authorization": `Bearer ${userToken}`,
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            equation: eq,
            problem_type: data.equationType || "general",
            result_latex: (data.scenes?.[data.scenes.length - 1] as any)?.primaryMath || (data.scenes?.[data.scenes.length - 1] as any)?.latex || null,
            steps: data.scenes || null
          })
        }).catch((err) => console.warn("Could not auto-save to database:", err));
      }
    } catch (err: any) {
      console.error(err);
      setStatusMessage(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleExportVideo = async () => {
    if (!equationInput) return;
    setRenderingVideo(true);
    setStatusMessage(`Initializing Manim rendering engine (${videoQuality === "low" ? "480p" : videoQuality === "medium" ? "720p" : "1080p"})...`);

    try {
      const headers: Record<string, string> = {
        "Content-Type": "application/json"
      };
      if (userToken) {
        headers["Authorization"] = `Bearer ${userToken}`;
      }

      const response = await fetch("/api/render", {
        method: "POST",
        headers,
        body: JSON.stringify({
          equation: equationInput,
          quality: videoQuality
        })
      });

      if (response.status === 403) {
        const errData = await response.json().catch(() => ({}));
        setIsPaymentModalOpen(true);
        throw new Error(errData.detail || "Pro subscription required for this video quality level.");
      }

      if (!response.ok) throw new Error("Video rendering service failed.");

      const data = await response.json();

      setStatusMessage("Downloading secure stream...");
      const videoResponse = await fetch(data.video_url, {
        headers: userToken ? { "Authorization": `Bearer ${userToken}` } : {}
      });
      if (!videoResponse.ok) throw new Error("Failed to authenticate video stream.");

      const blob = await videoResponse.blob();
      const blobUrl = URL.createObjectURL(blob);

      setVideoUrl(blobUrl);
      setStatusMessage("Video compiled successfully!");
      setTimeout(() => setStatusMessage(""), 3000);
    } catch (err: any) {
      console.error(err);
      setStatusMessage(`Failed to render video: ${err.message}`);
    } finally {
      setRenderingVideo(false);
    }
  };


  const currentScene: VideoScene | undefined = solution?.scenes[activeSceneIndex];
  const isExecutive = theme === "executive";
  const isChalkboard = theme === "chalkboard";
  const isBlueprint = theme === "blueprint";
  const isCosmos = theme === "cosmos";
  const isLightAcademic = theme === "lightAcademic";
  const isDarkAI = theme === "darkAI";
  const isNotebook = theme === "notebook";
  const isLight = isLightAcademic || isNotebook;

  return (
    <div className={`w-full min-h-screen ${THEME_CLASSES[theme].bg} ${isLight ? THEME_CLASSES[theme].text : "text-white"} font-sans flex flex-col overflow-x-hidden antialiased ${isChalkboard ? "selection:bg-amber-400/30 selection:text-white" : isBlueprint ? "selection:bg-cyan-400/30 selection:text-cyan-100" : isCosmos ? "selection:bg-purple-400/30 selection:text-purple-100" : isLightAcademic ? "selection:bg-blue-600/20 selection:text-blue-900" : isNotebook ? "selection:bg-amber-200 selection:text-stone-900" : isDarkAI ? "selection:bg-indigo-500/30 selection:text-indigo-100" : "selection:bg-blue-600/30"
      }`}>

      {/* Video Modal Overlay */}
      {videoUrl && (
        <div className="fixed inset-0 z-[100] bg-black/90 backdrop-blur-xl flex items-center justify-center p-4 sm:p-10">
          <div className="relative w-full max-w-5xl bg-[#0A0A0A] border border-white/10 rounded-2xl overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between p-4 border-b border-white/10">
              <h3 className="text-sm font-black uppercase tracking-tighter">Exported Math Animation</h3>
              <button
                onClick={() => {
                  if (videoUrl && videoUrl.startsWith('blob:')) {
                    URL.revokeObjectURL(videoUrl);
                  }
                  setVideoUrl(null);
                }}
                className="text-white/40 hover:text-white transition-colors"
              >
                CLOSE [X]
              </button>
            </div>
            <div className="aspect-video bg-black">
              <video
                key={videoUrl}
                src={videoUrl}
                controls
                autoPlay
                controlsList="nodownload"
                onContextMenu={(e) => e.preventDefault()}
                className="w-full h-full"
              />
            </div>
            <div className="p-4 bg-blue-600/10 text-blue-400 text-[10px] font-bold uppercase tracking-widest text-center">
              Rendered using Manim Community Edition v0.18.0
            </div>
          </div>
        </div>
      )}

      {/* OCR Math Scanner Modal */}
      {isOcrModalOpen && (
        <div className="fixed inset-0 z-[110] bg-black/90 backdrop-blur-md flex items-center justify-center p-4">
          <div className="relative w-full max-w-2xl bg-[#0F0F12] border border-white/15 rounded-2xl p-6 shadow-2xl space-y-6">
            <div className="flex items-center justify-between border-b border-white/10 pb-4">
              <div className="flex items-center gap-2">
                <Scan className="w-5 h-5 text-blue-500" />
                <h3 className="text-lg font-black uppercase tracking-tight">Math, Geometry & Trigonometry Visual Scanner</h3>
              </div>
              <button
                onClick={() => {
                  stopCamera();
                  setIsOcrModalOpen(false);
                  setOcrPreviewImage(null);
                  setOcrExtractedMath("");
                }}
                className="text-white/40 hover:text-white transition-colors cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Mode selection or preview area */}
            <div className="space-y-4">
              {isCameraActive ? (
                <div className="relative aspect-video bg-black rounded-xl overflow-hidden border border-white/10 flex items-center justify-center">
                  <video ref={videoRef} autoPlay playsInline className="w-full h-full object-cover" />
                  <div className="absolute bottom-4 flex gap-3">
                    <button
                      onClick={captureCameraSnapshot}
                      className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs uppercase tracking-wider rounded-lg flex items-center gap-2 shadow-lg cursor-pointer"
                    >
                      <Camera className="w-4 h-4" />
                      Take Photo
                    </button>
                    <button
                      onClick={stopCamera}
                      className="px-4 py-2.5 bg-white/10 hover:bg-white/20 text-white text-xs font-bold uppercase tracking-wider rounded-lg cursor-pointer"
                    >
                      Cancel Camera
                    </button>
                  </div>
                </div>
              ) : ocrPreviewImage ? (
                <div className="space-y-4">
                  <div className="relative aspect-video max-h-[260px] bg-black/50 border border-white/10 rounded-xl overflow-hidden flex items-center justify-center p-2">
                    <img src={ocrPreviewImage} alt="OCR Target" className="max-h-full max-w-full object-contain rounded" />
                    {isOcrLoading && (
                      <div className="absolute inset-0 bg-black/70 backdrop-blur-xs flex flex-col items-center justify-center text-blue-400 gap-2">
                        <RefreshCw className="w-8 h-8 animate-spin" />
                        <span className="text-xs font-bold tracking-wider uppercase font-mono">Analyzing Math, Diagram & Symbols...</span>
                      </div>
                    )}
                  </div>

                  {/* Extracted Math Result Display & Manual Correction */}
                  <div className="space-y-2">
                    <label className="text-[10px] font-bold text-white/50 uppercase tracking-widest block mb-1">
                      Extracted Math Problem / Geometry Query (Editable)
                    </label>
                    <input
                      type="text"
                      value={ocrExtractedMath}
                      onChange={(e) => setOcrExtractedMath(e.target.value)}
                      placeholder="e.g. pythagorean(3, 4), triangle(5, 7, 8), sin(x) = 0.5, unit_circle(pi/3), [[1, 2], [3, 4]]"
                      className="w-full bg-white/5 border border-white/20 px-4 py-3 font-mono text-sm focus:outline-none focus:border-blue-500 rounded-lg text-blue-300"
                    />

                    {/* Live LaTeX / Matrix Render Preview */}
                    {ocrExtractedMath && (
                      <div className="p-3 bg-black/60 border border-blue-500/30 rounded-lg flex items-center justify-between">
                        <span className="text-[9px] font-bold uppercase tracking-widest text-blue-400/80">Live Formatted Preview:</span>
                        <div className="text-sm font-mono text-blue-200">
                          <KatexMath math={formatOcrPreviewToLatex(ocrExtractedMath)} block={false} />
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  {/* Dropzone File Upload */}
                  <div
                    onClick={() => fileInputRef.current?.click()}
                    className="h-44 border-2 border-dashed border-white/20 hover:border-blue-500/50 bg-white/5 hover:bg-white/10 rounded-xl flex flex-col items-center justify-center p-6 text-center cursor-pointer transition-all space-y-2 group"
                  >
                    <Upload className="w-8 h-8 text-white/40 group-hover:text-blue-400 transition-colors" />
                    <span className="text-xs font-bold uppercase tracking-wider text-white/80">Upload Photo / Document</span>
                    <span className="text-[10px] text-white/40 font-mono">PNG, JPG, WEBP up to 10MB</span>
                  </div>

                  {/* Camera Scanner Trigger */}
                  <div
                    onClick={startCamera}
                    className="h-44 border-2 border-dashed border-white/20 hover:border-blue-500/50 bg-white/5 hover:bg-white/10 rounded-xl flex flex-col items-center justify-center p-6 text-center cursor-pointer transition-all space-y-2 group"
                  >
                    <Camera className="w-8 h-8 text-white/40 group-hover:text-blue-400 transition-colors" />
                    <span className="text-xs font-bold uppercase tracking-wider text-white/80">Use Web Camera</span>
                    <span className="text-[10px] text-white/40 font-mono">Snap equation directly</span>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Bottom Actions */}
            <div className="flex items-center justify-between border-t border-white/10 pt-4">
              {ocrPreviewImage && (
                <button
                  onClick={() => {
                    setOcrPreviewImage(null);
                    setOcrExtractedMath("");
                  }}
                  className="text-xs text-white/50 hover:text-white font-bold uppercase tracking-wider cursor-pointer"
                >
                  Clear & Re-scan
                </button>
              )}
              <div className="flex items-center gap-3 ml-auto">
                <button
                  onClick={() => {
                    stopCamera();
                    setIsOcrModalOpen(false);
                    setOcrPreviewImage(null);
                    setOcrExtractedMath("");
                  }}
                  className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white text-xs font-bold uppercase tracking-wider rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  disabled={!ocrExtractedMath || isOcrLoading}
                  onClick={() => {
                    stopCamera();
                    setEquationInput(ocrExtractedMath);
                    handleSolve(ocrExtractedMath);
                    setIsOcrModalOpen(false);
                    setOcrPreviewImage(null);
                    setOcrExtractedMath("");
                  }}
                  className="px-6 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-900 text-white text-xs font-black uppercase tracking-wider rounded-lg shadow-lg cursor-pointer flex items-center gap-2"
                >
                  <Check className="w-4 h-4" />
                  Insert & Solve
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Shape Vision & Geometric Solver Modal */}
      <ShapeInspectorModal
        isOpen={isShapeModalOpen}
        onClose={() => setIsShapeModalOpen(false)}
        theme={theme}
        onApplyToWhiteboard={(eqCmd) => {
          setEquationInput(eqCmd);
          handleSolve(eqCmd);
        }}
      />

      {/* Executive Sticky Top Navigation Bar */}
      <header className={`sticky top-0 z-40 h-16 flex items-center justify-between px-4 sm:px-6 lg:px-8 border-b gap-4 transition-colors ${isExecutive
        ? "border-[#1f2633] bg-[#0b0e14]/92 backdrop-blur-xl"
        : isChalkboard
          ? "border-amber-900/35 bg-[#09130f]/90 backdrop-blur-xl"
          : isBlueprint
            ? "border-cyan-500/25 bg-[#041224]/90 backdrop-blur-xl"
            : isCosmos
              ? "border-purple-500/25 bg-[#060412]/90 backdrop-blur-xl"
              : isLightAcademic
                ? "border-slate-200/90 bg-white/90 backdrop-blur-xl shadow-2xs"
                : isDarkAI
                  ? "border-white/[0.08] bg-[#070b14]/85 backdrop-blur-xl"
                  : isNotebook
                    ? "border-[#E2DAC7] bg-[#FAF8F3]/95 backdrop-blur-xl"
                    : "border-white/10 bg-black/75 backdrop-blur-xl"
        }`}>
        {/* Brand Lockup */}
        <div className="flex items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={() => {
              setCurrentView("dashboard");
              setIsLabsMenuOpen(false);
              setIsToolsMenuOpen(false);
              setIsThemeMenuOpen(false);
            }}
            className="flex items-center gap-2.5 cursor-pointer select-none group"
          >
            <QEDLogo
              size={36}
              theme={theme}
              className="rounded-xl shadow-sm transition-transform duration-200 group-hover:scale-105 shrink-0"
            />
            <div className="flex items-center gap-2">
              <span className={`text-[17px] font-bold tracking-tight ${isLightAcademic ? "text-slate-900" : isNotebook ? "text-stone-900 font-academic" : "text-white"
                }`}>
                QED Solve
              </span>
              <span className={`hidden xl:inline-flex text-[10px] font-medium px-2 py-0.5 rounded-full border ${isLight
                ? "bg-slate-100 text-slate-600 border-slate-200"
                : "bg-white/[0.06] text-slate-300 border-white/10"
                }`}>
                AI Studio
              </span>
            </div>
          </button>
        </div>

        {/* Center: Clean 5-Item Primary Navigation + Math Labs Mega-Dropdown */}
        <nav className={`flex items-center p-1 rounded-xl border text-xs font-medium transition-all ${isLight
          ? "bg-slate-100/90 border-slate-200 text-slate-600"
          : "bg-white/[0.04] border-white/[0.08] text-slate-300"
          }`}>
          {[
            { id: "dashboard" as const, label: "Solver", icon: Sparkles, accent: "text-indigo-400" },
            { id: "video_lesson" as const, label: "Video Studio", icon: Film, accent: "text-sky-400" },
            { id: "aichat" as const, label: "AI Tutor", icon: MessageSquare, accent: "text-violet-400" },
            { id: "reasoning" as const, label: "Axiom Core", icon: Cpu, accent: "text-cyan-400" },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = currentView === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setCurrentView(tab.id);
                  setIsLabsMenuOpen(false);
                }}
                className={`px-3.5 py-1.5 rounded-lg transition-all cursor-pointer flex items-center gap-1.5 whitespace-nowrap ${active
                  ? (isLight ? "bg-white text-slate-900 font-semibold shadow-xs" : "bg-white/[0.12] text-white font-semibold shadow-xs")
                  : (isLight ? "hover:text-slate-900 hover:bg-white/60" : "hover:text-white hover:bg-white/[0.06]")
                  }`}
              >
                <Icon className={`w-3.5 h-3.5 ${tab.accent}`} />
                <span>{tab.label}</span>
              </button>
            );
          })}

          {/* Specialized Math Labs Dropdown */}
          <div className="relative">
            {(() => {
              const labItems: Array<{ id: typeof currentView; label: string; desc: string; icon: React.ComponentType<{ className?: string }>; color: string }> = [
                { id: "methods", label: "Methods Guide", desc: "Compare multiple solving strategies", icon: BookOpen, color: "text-blue-400" },
                { id: "word_problems", label: "Word Problems", desc: "NLP modeling & residual checks", icon: Brain, color: "text-pink-400" },
                { id: "functions", label: "Function Studio", desc: "Roots, extrema, asymptotes & integrals", icon: TrendingUp, color: "text-cyan-400" },
                { id: "matrix", label: "Matrix Lab", desc: "2D/3D linear transformations & RREF", icon: Layers, color: "text-emerald-400" },
                { id: "proofs", label: "Proof Engine", desc: "Induction, identities & formal logic", icon: GraduationCap, color: "text-amber-400" },
                { id: "geometry", label: "Geometry Lab", desc: "Interactive Euclidean diagrams & proofs", icon: Compass, color: "text-sky-400" },
                { id: "complex", label: "Complex Studio", desc: "Argand plane, polar form & roots", icon: Compass, color: "text-violet-400" },
                { id: "vectors", label: "Vector Studio", desc: "Dot, cross, projections & 3D geometry", icon: Boxes, color: "text-teal-400" },
              ];
              const activeLab = labItems.find((l) => l.id === currentView);
              return (
                <>
                  <button
                    type="button"
                    onClick={() => {
                      setIsLabsMenuOpen(!isLabsMenuOpen);
                      setIsToolsMenuOpen(false);
                      setIsThemeMenuOpen(false);
                    }}
                    className={`px-3.5 py-1.5 rounded-lg transition-all cursor-pointer flex items-center gap-1.5 whitespace-nowrap ${activeLab || isLabsMenuOpen
                      ? (isLight ? "bg-white text-slate-900 font-semibold shadow-xs" : "bg-white/[0.12] text-white font-semibold shadow-xs")
                      : (isLight ? "hover:text-slate-900 hover:bg-white/60" : "hover:text-white hover:bg-white/[0.06]")
                      }`}
                  >
                    <Grid className="w-3.5 h-3.5 text-emerald-400" />
                    <span>{activeLab ? activeLab.label : "Math Labs"}</span>
                    <ChevronDown className={`w-3 h-3 opacity-70 transition-transform ${isLabsMenuOpen ? "rotate-180" : ""}`} />
                  </button>

                  {isLabsMenuOpen && (
                    <div className={`absolute left-1/2 -translate-x-1/2 top-full mt-2.5 w-[440px] max-w-[92vw] rounded-2xl border p-2 shadow-2xl backdrop-blur-2xl z-50 grid grid-cols-2 gap-1 ${isLight
                      ? "bg-white/98 border-slate-200 text-slate-800"
                      : "bg-[#0d1322]/98 border-white/12 text-slate-100"
                      }`}>
                      <div className="col-span-2 px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-widest opacity-50">
                        Specialized STEM Studios
                      </div>
                      {labItems.map((lab) => {
                        const LIcon = lab.icon;
                        const isSel = currentView === lab.id;
                        return (
                          <button
                            key={lab.id}
                            type="button"
                            onClick={() => {
                              setCurrentView(lab.id);
                              setIsLabsMenuOpen(false);
                            }}
                            className={`p-2.5 rounded-xl flex items-start gap-2.5 text-left transition-all cursor-pointer ${isSel
                              ? (isLight ? "bg-blue-50 text-blue-700" : "bg-indigo-500/15 text-white border border-indigo-400/30")
                              : (isLight ? "hover:bg-slate-100" : "hover:bg-white/[0.06]")
                              }`}
                          >
                            <div className={`mt-0.5 p-1.5 rounded-lg ${isLight ? "bg-slate-100" : "bg-white/[0.06]"}`}>
                              <LIcon className={`w-3.5 h-3.5 ${lab.color}`} />
                            </div>
                            <div className="min-w-0">
                              <div className="text-xs font-semibold truncate">{lab.label}</div>
                              <div className="text-[10px] opacity-60 leading-snug line-clamp-1 mt-0.5">{lab.desc}</div>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </>
              );
            })()}
          </div>
        </nav>

        {/* Right: Calm Minimal Utility Cluster */}
        <div className="flex items-center gap-2 shrink-0">
          {/* Tools Popover (Vision, Database Hub, Security, Randomize) */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setIsToolsMenuOpen(!isToolsMenuOpen);
                setIsThemeMenuOpen(false);
                setIsLabsMenuOpen(false);
              }}
              className={`px-2.5 py-1.5 rounded-lg border text-xs font-medium flex items-center gap-1.5 transition-all cursor-pointer ${isLight
                ? "bg-white hover:bg-slate-50 text-slate-700 border-slate-200"
                : "bg-white/[0.04] hover:bg-white/[0.09] text-slate-200 border-white/10"
                }`}
              title="Workspace Utilities"
            >
              <Sliders className="w-3.5 h-3.5 text-slate-400" />
              <span className="hidden lg:inline">Tools</span>
              <ChevronDown className="w-3 h-3 opacity-50" />
            </button>

            {isToolsMenuOpen && (
              <div className={`absolute right-0 top-full mt-2 w-60 rounded-2xl border p-1.5 shadow-2xl backdrop-blur-2xl z-50 text-xs ${isLight
                ? "bg-white/98 border-slate-200 text-slate-800"
                : "bg-[#0d1322]/98 border-white/12 text-slate-100"
                }`}>
                <div className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-widest opacity-50">
                  Workspace Tools
                </div>
                <button
                  type="button"
                  onClick={() => { setIsShapeModalOpen(true); setIsToolsMenuOpen(false); }}
                  className={`w-full px-2.5 py-2 rounded-xl flex items-center gap-2.5 text-left transition-colors cursor-pointer ${isLight ? "hover:bg-slate-100" : "hover:bg-white/[0.07]"}`}
                >
                  <Shapes className="w-4 h-4 text-indigo-400" />
                  <div>
                    <div className="font-semibold">Shape Vision OCR</div>
                    <div className="text-[10px] opacity-60">Scan & solve geometric figures</div>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => { setIsDatabaseHubOpen(true); setIsToolsMenuOpen(false); }}
                  className={`w-full px-2.5 py-2 rounded-xl flex items-center gap-2.5 text-left transition-colors cursor-pointer ${isLight ? "hover:bg-slate-100" : "hover:bg-white/[0.07]"}`}
                >
                  <Database className="w-4 h-4 text-sky-400" />
                  <div>
                    <div className="font-semibold">Database Hub</div>
                    <div className="text-[10px] opacity-60">History, notebooks & formulas</div>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => { setIsCyberModalOpen(true); setIsToolsMenuOpen(false); }}
                  className={`w-full px-2.5 py-2 rounded-xl flex items-center gap-2.5 text-left transition-colors cursor-pointer ${isLight ? "hover:bg-slate-100" : "hover:bg-white/[0.07]"}`}
                >
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <div>
                    <div className="font-semibold">Security Telemetry</div>
                    <div className="text-[10px] opacity-60">Audit logs & trusted devices</div>
                  </div>
                </button>
                <div className="my-1 border-t border-current/10" />
                <button
                  type="button"
                  onClick={() => {
                    const randomPreset = PRESET_EQUATIONS[Math.floor(Math.random() * PRESET_EQUATIONS.length)];
                    setEquationInput(randomPreset.expr);
                    setCurrentView("dashboard");
                    handleSolve(randomPreset.expr);
                    setIsToolsMenuOpen(false);
                  }}
                  className={`w-full px-2.5 py-2 rounded-xl flex items-center gap-2.5 text-left transition-colors cursor-pointer ${isLight ? "hover:bg-slate-100" : "hover:bg-white/[0.07]"}`}
                >
                  <Sparkles className="w-4 h-4 text-amber-400" />
                  <div>
                    <div className="font-semibold">Try Random Exercise</div>
                    <div className="text-[10px] opacity-60">Load a curated sample problem</div>
                  </div>
                </button>
              </div>
            )}
          </div>

          {/* Theme Switcher Popover (Full Theme Picker) */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setIsThemeMenuOpen(!isThemeMenuOpen);
                setIsToolsMenuOpen(false);
                setIsLabsMenuOpen(false);
              }}
              className={`p-2 rounded-lg border text-xs flex items-center gap-1.5 transition-all cursor-pointer ${isLight
                ? "bg-white hover:bg-slate-50 text-slate-700 border-slate-200"
                : "bg-white/[0.04] hover:bg-white/[0.09] text-slate-200 border-white/10"
                }`}
              title={`Theme: ${THEME_CLASSES[theme].label}`}
            >
              <Palette className="w-3.5 h-3.5 text-indigo-400" />
            </button>

            {isThemeMenuOpen && (
              <div className={`absolute right-0 top-full mt-2 w-72 rounded-2xl border p-2 shadow-2xl backdrop-blur-2xl z-50 text-xs ${isLight
                ? "bg-white/98 border-slate-200 text-slate-800"
                : "bg-[#0d1322]/98 border-white/12 text-slate-100"
                }`}>
                <div className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-widest opacity-50">
                  Flagship Themes
                </div>
                <div className="space-y-0.5 mb-2">
                  {(["executive", "darkAI", "lightAcademic", "notebook", "chalkboard", "blueprint", "cosmos"] as ThemeType[]).map((key) => {
                    const t = THEME_CLASSES[key];
                    const isSel = theme === key;
                    return (
                      <button
                        key={key}
                        type="button"
                        onClick={() => {
                          handleTheme(key);
                          setIsThemeMenuOpen(false);
                        }}
                        className={`w-full px-2.5 py-1.5 rounded-xl flex items-center justify-between text-left transition-all cursor-pointer ${isSel
                          ? (isLight ? "bg-blue-50 text-blue-700 font-semibold" : "bg-white/12 text-white font-semibold")
                          : (isLight ? "hover:bg-slate-100" : "opacity-80 hover:opacity-100 hover:bg-white/[0.06]")
                          }`}
                      >
                        <span className="flex items-center gap-2">
                          <span className={`w-2.5 h-2.5 rounded-full ${t.dot}`} />
                          <span>{key === "darkAI" ? "QED Obsidian" : t.label}</span>
                        </span>
                        {isSel && <Check className="w-3.5 h-3.5 text-emerald-400" />}
                      </button>
                    );
                  })}
                </div>
                <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest opacity-50 border-t border-current/10 pt-2">
                  More Palettes
                </div>
                <div className="grid grid-cols-2 gap-1 mt-1">
                  {(Object.keys(THEME_CLASSES) as ThemeType[])
                    .filter((k) => !["executive", "darkAI", "lightAcademic", "notebook", "chalkboard", "blueprint", "cosmos"].includes(k))
                    .map((key) => {
                      const t = THEME_CLASSES[key];
                      const isSel = theme === key;
                      return (
                        <button
                          key={key}
                          type="button"
                          onClick={() => { handleTheme(key); setIsThemeMenuOpen(false); }}
                          className={`px-2 py-1.5 rounded-lg flex items-center gap-1.5 text-[11px] transition-all cursor-pointer ${isSel
                            ? "bg-indigo-500/20 text-indigo-300 font-semibold"
                            : (isLight ? "hover:bg-slate-100" : "opacity-75 hover:opacity-100 hover:bg-white/[0.06]")
                            }`}
                        >
                          <span className={`w-2 h-2 rounded-full shrink-0 ${t.dot}`} />
                          <span className="truncate">{t.label}</span>
                        </button>
                      );
                    })}
                </div>
              </div>
            )}
          </div>

          {/* Subtle Pro Upgrade Pill */}
          <button
            type="button"
            onClick={() => setIsPaymentModalOpen(true)}
            className={`px-2.5 py-1.5 border text-xs font-semibold rounded-lg transition-all cursor-pointer flex items-center gap-1.5 ${isPremium
              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
              : isLight
                ? "bg-amber-50 hover:bg-amber-100 text-amber-800 border-amber-200"
                : "bg-amber-500/10 hover:bg-amber-500/20 border-amber-500/25 text-amber-300"
              }`}
          >
            <Star className="w-3.5 h-3.5 text-amber-400 fill-amber-400/30" />
            <span>{isPremium ? "Pro" : "Upgrade"}</span>
          </button>

          {/* User Session / Sign In */}
          {userToken ? (
            <div className={`flex items-center gap-1.5 pl-1.5 pr-2 py-1 rounded-xl border text-xs ${isLight
              ? "bg-slate-50 border-slate-200"
              : "bg-white/[0.04] border-white/10"
              }`}>
              <button
                type="button"
                onClick={() => setIsAccountSettingsOpen(true)}
                className="flex items-center gap-2 hover:opacity-90 transition-opacity cursor-pointer"
                title="Account Settings"
              >
                <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-indigo-500 to-sky-500 text-white flex items-center justify-center font-semibold text-[11px]">
                  {(userName || userEmail || "U").slice(0, 1).toUpperCase()}
                </div>
                <span className="hidden xl:inline font-medium text-xs truncate max-w-[100px]">
                  {userName || userEmail?.split("@")[0]}
                </span>
              </button>
              <button
                type="button"
                onClick={handleSignOut}
                className="opacity-50 hover:opacity-100 hover:text-rose-400 transition-all p-1 cursor-pointer"
                title="Sign Out"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => { setGuestLimitNotice(null); setAuthModalMode("signin"); setIsAuthModalOpen(true); }}
              className="px-3.5 py-1.5 text-xs font-semibold rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition-all cursor-pointer shadow-xs"
            >
              Sign In
            </button>
          )}
        </div>
      </header>

      {/* View Switcher: Methods Guide or Matrix Lab or Dashboard */}
      {currentView === "methods" ? (
        <Explanation
          theme={theme}
          initialEquation={equationInput}
          currentSolution={solution}
          onTryExample={(expr) => {
            setEquationInput(expr);
            setCurrentView("dashboard");
            handleSolve(expr);
          }}
          onClose={() => setCurrentView("dashboard")}
        />
      ) : currentView === "matrix" ? (
        <div className="flex-1 p-4 sm:p-8 max-w-7xl mx-auto w-full">
          <KineticMatrix
            theme={theme}
            title={isChalkboard ? "SCHOLAR LINEAR ALGEBRA & MATRIX LAB" : "LINEAR ALGEBRA & MATRIX LAB"}
            standalone={true}
            initialMatrix={extractedMatrix?.matrix}
            matrixExpr={equationInput}
            onMatrixExprChange={(expr) => setEquationInput(expr)}
            onSolve={(expr) => {
              setEquationInput(expr);
              setCurrentView("dashboard");
              handleSolve(expr);
            }}
          />
        </div>
      ) : currentView === "aichat" ? (
        <div className="flex-1 p-4 sm:p-8 max-w-5xl mx-auto w-full flex flex-col">
          <AIChat
            solution={solution}
            currentSence={currentScene}
            theme={theme}
            standalone={true}
            onClose={() => setCurrentView("dashboard")}
            onSolveEquation={(eq) => {
              setEquationInput(eq);
              setCurrentView("dashboard");
              handleSolve(eq);
            }}
          />
        </div>
      ) : currentView === "word_problems" ? (
        <WordProblemSolver
          theme={theme}
          userToken={userToken}
          onSendToStudio={(eq) => {
            setEquationInput(eq);
            handleSolve(eq);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "functions" ? (
        <FunctionAnalyzer
          theme={theme}
          initialFunction={equationInput || "x^3 - 3*x^2 + 2"}
          onSendToStudio={(expr) => {
            setEquationInput(expr);
            handleSolve(expr);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "proofs" ? (
        <ProofEngine
          theme={theme}
          initialStatement="sum(i, 1, n) = n*(n+1)/2"
          onSendToStudio={(formula) => {
            setEquationInput(formula);
            handleSolve(formula);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "geometry" ? (
        <GeometrySolver
          theme={theme}
          userToken={userToken}
          onSendToStudio={(formula) => {
            setEquationInput(formula);
            handleSolve(formula);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "complex" ? (
        <ComplexStudio
          theme={theme}
          initialZ={/(?<![a-zA-Z])i(?![a-zA-Z])|polar\(|cis\(|roots\(/i.test(equationInput) ? equationInput : "3 + 4i"}
          onSendToStudio={(formula) => {
            setEquationInput(formula);
            handleSolve(formula);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "vectors" ? (
        <VectorStudio
          theme={theme}
          initialU={/^\s*\[[^\[\]]+\]\s*$/.test(equationInput) ? equationInput : "[3, 4]"}
          onSendToStudio={(formula) => {
            setEquationInput(formula);
            handleSolve(formula);
            setCurrentView("dashboard");
          }}
        />
      ) : currentView === "reasoning" ? (
        <AxiomReasoningStudio
          theme={theme}
          onOpenInVideoStudio={(prob, dom, domRes) => {
            setVideoSeed({ problem: prob, domainHint: dom, domainResult: domRes as Record<string, any> });
            setCurrentView("video_lesson");
          }}
        />
      ) : currentView === "video_lesson" ? (
        <VideoGenerator
          initialProblem={videoSeed?.problem || equationInput || solution?.equation || "x^2 - 5x + 6 = 0"}
          initialDomainHint={videoSeed?.domainHint || "auto"}
          solvedSolution={solution}
          solvedDomainResult={videoSeed?.domainResult || null}
          theme={theme}
          userToken={userToken}
          isPremium={isPremium}
          onRequireAuth={() => {
            setAuthModalMode("signin");
            setIsAuthModalOpen(true);
          }}
          onRequireUpgrade={() => setIsPaymentModalOpen(true)}
          onOpenInAIChat={() => setCurrentView("aichat")}
        />
      ) : (

        /* Main interactive grid dashboard layouts */
        <main className="flex-1 flex flex-col lg:flex-row h-full">

          {/* Left Interactive Editor and Video Slate Section (70% width) */}
          <section className={`flex-1 border-r flex flex-col p-4 sm:p-8 transition-colors ${isChalkboard ? "border-amber-900/30" : "border-white/10"
            }`} id="left-editor-section">

            {/* Elegant Mathematical Proposition Card */}
            <div className="flex-1 space-y-6">
              <div className={`p-5 sm:p-6 rounded-2xl border transition-all ${isExecutive
                ? "bg-[#11141b] border-[#1f2633] text-[#f4f6fa] executive-frame"
                : isChalkboard
                  ? "bg-[#0b1712] border-amber-900/40 text-amber-100"
                  : isLight
                    ? "bg-white border-slate-200 text-slate-900 shadow-sm"
                    : "bg-white/[0.03] border-white/10 text-white backdrop-blur-md"
                }`}>
                <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] font-mono uppercase tracking-widest px-2.5 py-0.5 rounded-full border ${isChalkboard ? "bg-amber-500/10 text-amber-300 border-amber-500/20" : "bg-blue-500/10 text-blue-400 border-blue-500/20"
                      }`}>
                      {solution?.equationType || "Mathematical Equation"}
                    </span>
                    {currentScene && (
                      <span className="text-[11px] font-mono opacity-50">
                        Step {activeSceneIndex + 1} of {solution?.scenes?.length || 1}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <span className={`text-[11px] font-medium px-2.5 py-1 rounded-full border flex items-center gap-1.5 ${loading
                      ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                      : isLight
                        ? "bg-emerald-50 border-emerald-200 text-emerald-700"
                        : "bg-emerald-500/10 border-emerald-500/25 text-emerald-300"
                      }`}>
                      <span className={`w-1.5 h-1.5 rounded-full bg-current ${loading ? "animate-pulse" : ""}`} />
                      {loading ? "Solving..." : "Axiom Verified"}
                    </span>
                    {solution && (
                      <button
                        type="button"
                        onClick={() => setCurrentView("video_lesson")}
                        className="px-3 py-1 rounded-full bg-indigo-600 hover:bg-indigo-500 text-white text-[11px] font-semibold flex items-center gap-1.5 transition-all cursor-pointer shadow-xs"
                      >
                        <Film className="w-3 h-3" />
                        Explain with Video
                      </button>
                    )}
                  </div>
                </div>

                <div className="py-2 overflow-x-auto">
                  <div className="text-2xl sm:text-3xl font-mono tracking-tight font-bold">
                    <KatexMath math={solution?.equation || equationInput} block={false} />
                  </div>
                </div>

                {solution?.summary && (
                  <p className="text-xs opacity-70 mt-1 font-sans leading-relaxed max-w-3xl">
                    {solution.summary}
                  </p>
                )}
              </div>

              {/* Error or Notice status panel */}
              {solution?.needsKey && (
                <div className="bg-amber-950/40 border border-amber-500/30 rounded-xl p-4 flex gap-3 text-sm text-amber-200">
                  <AlertCircle className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
                  <div>
                    <span className="font-bold block mb-1">Demo Presentation Mode</span>
                    <span>Gemini API Key is not set in Settings Secrets. Rendering dynamic interactive whiteboard lessons with coordinate plotting locally.</span>
                  </div>
                </div>
              )}

              {statusMessage && (
                <div className={`rounded-xl p-3 text-xs flex items-center gap-2 animate-pulse font-mono ${isChalkboard
                  ? "bg-[#12231b] border border-amber-500/30 text-amber-200"
                  : "bg-blue-950/30 border border-blue-500/20 text-blue-300"
                  }`}>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  {statusMessage}
                </div>
              )}

              {/* Grid container layout splitting whiteboard display vs coordinate plotting graph */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-6">

                {/* Animated Scene Whiteboard Box Component */}
                <div className="flex flex-col h-full justify-between" id="whiteboard-container">
                  {currentScene ? (
                    <Whiteboard
                      scene={currentScene}
                      theme={theme}
                      isNarrating={isPlaying && narrator !== "mute" && !isMuted}
                      typingProgress={typingProgress}
                    />
                  ) : (
                    <div className={`h-[360px] border border-dashed rounded-2xl flex flex-col items-center justify-center p-6 text-center ${isChalkboard ? "bg-[#0e1a14] border-amber-900/40 text-amber-200/50" : "bg-white/5 border-white/10 text-white/40"
                      }`}>
                      <Sparkles className="w-8 h-8 mb-2 text-amber-400 animate-pulse" />
                      <span>No active math whiteboard. Write an equation below to start.</span>
                    </div>
                  )}
                </div>

                {/* Interactive Dynamic Board Container: automatically picks the correct board for every question */}
                <div className="flex flex-col space-y-2">
                  <UnifiedBoardContainer
                    solution={solution}
                    currentScene={currentScene}
                    equationInput={equationInput}
                    theme={theme}
                    extractedMatrix={extractedMatrix}
                    onSolve={handleSolve}
                    onEquationChange={(expr) => setEquationInput(expr)}
                  />



                  {/* Visual coordinate context info cards beneath Graph */}
                  <div className="grid grid-cols-2 gap-3 mt-1.5">
                    <div className={`p-3 rounded-xl ${isChalkboard ? "bg-[#0e1a14] border border-amber-900/40 academic-frame" : isLightAcademic ? "bg-white border border-[#E2E8F0] academic-light-frame" : isDarkAI ? "bg-[#111827] border border-[#273449] dark-ai-frame" : isNotebook ? "bg-[#FFFDF8] border border-[#E2DAC7] notebook-frame" : "bg-white/5 border border-white/10"
                      }`}>
                      <p className={`text-[10px] uppercase font-semibold tracking-wider ${isChalkboard ? "text-amber-200/60" : isLight ? "text-slate-500" : "text-slate-400"}`}>
                        Subject Domain
                      </p>
                      <p className={`text-base font-bold mt-1 ${isChalkboard ? "text-amber-100 font-scholar-title" : isLight ? "text-slate-900" : "text-white"}`}>
                        {solution?.equationType || "Pre-Algebra"}
                      </p>
                    </div>
                    <div className={`p-3 rounded-xl ${isChalkboard ? "bg-[#0e1a14] border border-amber-900/40 academic-frame" : isLightAcademic ? "bg-white border border-[#E2E8F0] academic-light-frame" : isDarkAI ? "bg-[#111827] border border-[#273449] dark-ai-frame" : isNotebook ? "bg-[#FFFDF8] border border-[#E2DAC7] notebook-frame" : "bg-white/5 border border-white/10"
                      }`}>
                      <p className={`text-[10px] uppercase font-semibold tracking-wider ${isChalkboard ? "text-amber-200/60" : isLight ? "text-slate-500" : "text-slate-400"}`}>
                        Verified Solution
                      </p>
                      <div className={`text-sm font-bold mt-1 font-mono truncate overflow-x-auto whitespace-normal scrollbar-none ${isChalkboard ? "text-amber-300 font-academic" : isLightAcademic ? "text-blue-600" : isDarkAI ? "text-cyan-400 font-mono" : isNotebook ? "text-blue-900 font-academic" : "text-blue-400"
                        }`}>
                        {solution ? (
                          <span className="inline-flex items-center gap-1">
                            Ans: <KatexMath math={solution.finalAnswer} block={false} />
                          </span>
                        ) : (
                          "Calculating..."
                        )}
                      </div>
                    </div>
                  </div>
                </div>

              </div>

            </div>

            {/* New equation entry prompt bar aligned with Academic Chalkboard */}
            <div className={`mt-8 pt-6 border-t ${isChalkboard ? "border-amber-900/30" : isLight ? "border-slate-200" : "border-white/10"}`} id="equation-entry-panel">
              {/* Quick Math & LaTeX Symbols Toolbar */}
              <div className="flex flex-wrap items-center gap-1.5 mb-2.5">
                <span className={`text-[9px] font-bold uppercase tracking-wider mr-1 ${isChalkboard ? "text-amber-300 font-scholar-title" : isLightAcademic ? "text-blue-700 font-sans" : isDarkAI ? "text-cyan-400 font-mono" : isNotebook ? "text-stone-700 font-academic font-bold" : "text-blue-400 font-mono"
                  }`}>
                  {isChalkboard ? "Scholar's Chalk Keys:" : isNotebook ? "Notebook Math Keys:" : isLightAcademic ? "Academic Notation:" : isDarkAI ? "Neural Math Tokens:" : "Insert Symbol:"}
                </span>
                {[
                  { label: "∫ dx", insert: "integrate(x^2)" },
                  { label: "d/dx", insert: "derive(x^2 + sin(x))" },
                  { label: "x²", insert: "^2" },
                  { label: "√x", insert: "sqrt(x)" },
                  { label: "sin", insert: "sin(x)" },
                  { label: "cos", insert: "cos(x)" },
                  { label: "ln", insert: "ln(x)" },
                  { label: "exp", insert: "exp(x)" },
                  { label: "matrix", insert: "[[1, 2], [3, 4]]" },
                  { label: "det", insert: "det([[1, 2], [3, 4]])" },
                  { label: "eigen", insert: "eigen([[4, 2], [2, 3]])" }
                ].map((sym, idx) => (
                  <button
                    key={idx}
                    onClick={() => setEquationInput((prev) => prev ? `${prev} ${sym.insert}` : sym.insert)}
                    className={`px-2 py-1 text-[10px] font-mono rounded border transition-colors cursor-pointer ${isChalkboard
                      ? "bg-[#13221a] hover:bg-[#1c3829] hover:border-amber-500/50 text-amber-200/90 hover:text-amber-100 border-amber-900/40 shadow-xs"
                      : isLightAcademic
                        ? "bg-white hover:bg-blue-50 hover:border-blue-300 text-slate-700 hover:text-blue-700 border-slate-200 shadow-xs"
                        : isDarkAI
                          ? "bg-[#111827] hover:bg-[#1f2937] hover:border-indigo-500/50 text-cyan-300 hover:text-cyan-200 border-[#273449]"
                          : isNotebook
                            ? "bg-[#FFFDF8] hover:bg-[#F5EFE0] hover:border-blue-400 text-stone-800 hover:text-blue-900 border-[#E2DAC7] shadow-xs"
                            : "bg-white/5 hover:bg-blue-600/30 hover:border-blue-500/50 text-white/80 hover:text-white border-white/10"
                      }`}
                  >
                    {sym.label}
                  </button>
                ))}
              </div>

              <div className="flex flex-col md:flex-row gap-3">
                <div className="flex-1 relative">
                  <input
                    type="text"
                    id="equation-bar-input"
                    name="equation-bar-input"
                    placeholder="Enter mathematical equation (e.g. x^2 - 5x + 6, det([[1, 2], [3, 4]]), sin(x) = 0.5)..."
                    className={`w-full border px-4 py-3.5 font-mono text-sm sm:text-base focus:outline-none transition-all rounded-xl ${isExecutive
                      ? "bg-[#11141b] border-[#1f2633] focus:border-[#3b82f6] text-[#f4f6fa] placeholder:text-[#6e7681]"
                      : isChalkboard
                        ? "bg-[#0a1510] border-amber-900/50 focus:border-amber-400 text-[#faf8f2] placeholder:text-amber-200/30"
                        : isLightAcademic
                          ? "bg-white border-slate-200 focus:border-blue-600 text-slate-900 placeholder:text-slate-400 shadow-xs"
                          : isDarkAI
                            ? "bg-[#0b1020] border-slate-800 focus:border-indigo-500 text-white placeholder:text-slate-500"
                            : isNotebook
                              ? "bg-[#FFFDF8] border-[#E2DAC7] focus:border-[#1E40AF] text-[#242018] placeholder:text-stone-400 shadow-xs"
                              : "bg-white/5 border-white/15 focus:border-blue-500 placeholder:text-white/30"
                      }`}
                    value={equationInput}
                    onChange={(e) => setEquationInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        handleSolve(equationInput);
                      }
                    }}
                  />
                  <button
                    onClick={() => setEquationInput("")}
                    className={`absolute right-3 top-1/2 -translate-y-1/2 text-xs px-2.5 py-1 rounded-lg cursor-pointer transition-all ${isChalkboard
                      ? "text-amber-200/60 hover:text-amber-100 bg-[#16291e]"
                      : isLightAcademic
                        ? "text-slate-400 hover:text-slate-700 bg-slate-100"
                        : isNotebook
                          ? "text-stone-400 hover:text-stone-700 bg-stone-100"
                          : "text-white/50 hover:text-white bg-white/10"
                      }`}
                  >
                    Clear
                  </button>
                </div>

                <input
                  type="file"
                  accept="image/*"
                  ref={fileInputRef}
                  onChange={handleImageUpload}
                  className="hidden"
                />
                {/* Voice Dictation Button for Main Input */}
                <button
                  onClick={toggleMainVoice}
                  title={isRecordingMainInput ? "Stop Dictation" : "Dictate Equation (Voice Input)"}
                  className={`p-3.5 transition-all cursor-pointer rounded-xl flex items-center justify-center border ${isRecordingMainInput
                    ? "bg-red-500/30 border-red-500 text-red-400 animate-pulse"
                    : (isChalkboard ? "bg-[#13221a] hover:bg-[#1b3427] text-amber-300 border-amber-900/40" : isLightAcademic ? "bg-white hover:bg-slate-50 text-blue-600 border-slate-200 shadow-xs" : isNotebook ? "bg-[#FFFDF8] hover:bg-[#F5EFE0] text-blue-900 border-[#E2DAC7] shadow-xs" : isDarkAI ? "bg-[#111827] hover:bg-[#1a2336] text-cyan-300 border-[#273449]" : "bg-white/10 hover:bg-white/20 text-blue-400 border-white/20")
                    }`}
                >
                  {isRecordingMainInput ? (
                    <MicOff className="w-5 h-5 animate-pulse" />
                  ) : (
                    <Mic className="w-5 h-5" />
                  )}
                </button>

                <button
                  onClick={() => setIsOcrModalOpen(true)}
                  disabled={isOcrLoading}
                  title="Upload Image or Scan Math with Camera"
                  className={`px-3.5 py-3 transition-colors cursor-pointer rounded-xl flex items-center justify-center gap-1.5 border text-xs font-medium disabled:opacity-40 ${isChalkboard
                    ? "bg-[#13221a] hover:bg-[#1b3427] text-amber-300 border-amber-900/40"
                    : isLightAcademic
                      ? "bg-white hover:bg-slate-50 text-blue-600 border-slate-200 shadow-xs"
                      : isNotebook
                        ? "bg-[#FFFDF8] hover:bg-[#F5EFE0] text-stone-700 border-[#E2DAC7] shadow-xs"
                        : isDarkAI
                          ? "bg-[#111827] hover:bg-[#1a2336] text-cyan-300 border-[#273449]"
                          : "bg-white/10 hover:bg-white/20 text-white border-white/20"
                    }`}
                >
                  {isOcrLoading ? (
                    <RefreshCw className={`w-4 h-4 animate-spin ${isChalkboard ? "text-amber-400" : "text-blue-400"}`} />
                  ) : (
                    <ImagePlus className={`w-4 h-4 ${isChalkboard ? "text-amber-300" : isLightAcademic ? "text-blue-600" : isDarkAI ? "text-cyan-400" : isNotebook ? "text-stone-700" : "text-blue-400"}`} />
                  )}
                  <span className="hidden sm:inline">Upload Image</span>
                </button>

                {/* Shape Vision & Geometric Solver Button */}
                <button
                  onClick={() => setIsShapeModalOpen(true)}
                  title="Shape Vision & Geometric Solver (Find Angles, Sides, Area)"
                  className={`p-3.5 transition-colors cursor-pointer rounded-xl flex items-center justify-center border ${isChalkboard
                    ? "bg-[#183626] hover:bg-[#234d37] text-amber-200 border-amber-500/40 shadow-sm"
                    : isLightAcademic
                      ? "bg-white hover:bg-slate-50 text-indigo-600 border-indigo-200 shadow-xs"
                      : isNotebook
                        ? "bg-[#FFFDF8] hover:bg-[#F5EFE0] text-blue-900 border-[#E2DAC7] shadow-xs"
                        : isDarkAI
                          ? "bg-[#111827] hover:bg-[#1a2336] text-indigo-400 border-[#273449]"
                          : "bg-white/10 hover:bg-white/20 text-indigo-400 border-white/20"
                    }`}
                >
                  <Shapes className={`w-5 h-5 ${isChalkboard ? "text-amber-300" : isLightAcademic ? "text-indigo-600" : isDarkAI ? "text-indigo-400" : isNotebook ? "text-blue-900" : "text-indigo-400"}`} />
                </button>

                <button
                  onClick={() => handleSolve(equationInput)}
                  disabled={loading}
                  className={`font-bold px-7 py-3.5 transition-all cursor-pointer rounded-xl flex items-center justify-center gap-2 text-sm shadow-md active:scale-95 ${isChalkboard
                    ? "bg-[#1a3829] hover:bg-[#254f3a] disabled:opacity-50 text-amber-200 border border-amber-500/40 font-scholar-title shadow-black/50"
                    : isLightAcademic
                      ? "bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-sans shadow-blue-500/20"
                      : isDarkAI
                        ? "bg-gradient-to-r from-indigo-500 to-blue-600 hover:from-indigo-600 hover:to-blue-700 disabled:opacity-50 text-white font-mono shadow-indigo-500/25"
                        : isNotebook
                          ? "bg-[#1E40AF] hover:bg-blue-900 disabled:opacity-50 text-[#FAF8F3] font-academic shadow-stone-400/40"
                          : "bg-blue-600 hover:bg-blue-700 disabled:bg-blue-800 text-white"
                    }`}
                  id="parse_equation_btn"
                >
                  {loading ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      <span>Solving...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4" />
                      <span>Solve ↵</span>
                    </>
                  )}
                </button>
              </div>

              {/* Live KaTeX Equation Preview Card */}
              {equationInput.trim() && (
                <div className={`mt-3 px-4 py-2.5 rounded-lg flex items-center justify-between border ${isChalkboard
                  ? "bg-[#0e1a14] border-amber-900/40"
                  : isLightAcademic
                    ? "bg-blue-50/60 border-blue-200"
                    : isDarkAI
                      ? "bg-[#111827] border-[#273449]"
                      : isNotebook
                        ? "bg-[#FAF5EA] border-[#E2DAC7]"
                        : "bg-blue-950/20 border-blue-500/30"
                  }`}>
                  <span className={`text-[10px] uppercase font-bold tracking-wider ${isChalkboard ? "text-amber-300 font-scholar-title" : isLightAcademic ? "text-blue-700 font-sans font-semibold" : isDarkAI ? "text-cyan-400 font-mono" : isNotebook ? "text-stone-700 font-academic font-semibold" : "font-mono text-blue-400"
                    }`}>
                    Live LaTeX Preview:
                  </span>
                  <div className="flex items-center gap-2">
                    {extractedMatrix && (
                      <button
                        onClick={() => setCurrentView("matrix")}
                        className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-mono font-bold transition-all cursor-pointer border shadow-xs ${isChalkboard
                          ? "bg-[#183626] hover:bg-[#234e37] text-amber-200 border-amber-500/40"
                          : "bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border-emerald-500/30"
                          }`}
                        title="Explore and visualize this matrix in the interactive 2D/3D Matrix Lab"
                      >
                        <Grid className="w-3.5 h-3.5 text-emerald-400" />
                        Open in Matrix Lab ({extractedMatrix.dim}×{extractedMatrix.dim})
                      </button>
                    )}
                    <div className={`text-sm font-medium px-2 py-0.5 rounded border ${isChalkboard
                      ? "bg-black/50 text-amber-200 border-amber-500/20"
                      : isLightAcademic
                        ? "bg-white text-blue-700 border-blue-200 shadow-xs"
                        : isDarkAI
                          ? "bg-[#0B1020] text-cyan-300 border-[#273449]"
                          : isNotebook
                            ? "bg-[#FFFDF8] text-stone-900 border-[#E2DAC7] shadow-xs"
                            : "bg-black/40 text-white border-white/5"
                      }`}>
                      <KatexMath math={equationInput} block={false} />
                    </div>
                  </div>
                </div>
              )}

              {/* Clean Collapsible Examples & Presets Bar */}
              <div className="mt-4 pt-3 border-t border-current/10">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className={`text-[11px] font-medium ${isLight ? "text-slate-500" : "text-slate-400"}`}>
                    Quick Examples
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowAllPresets(!showAllPresets)}
                    className={`text-[11px] font-medium hover:underline cursor-pointer ${isLight ? "text-blue-600" : "text-indigo-400"}`}
                  >
                    {showAllPresets ? "Show fewer" : `Browse all ${PRESET_EQUATIONS.length} examples`}
                  </button>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {(showAllPresets
                    ? PRESET_EQUATIONS
                    : [
                      { name: "Quadratic: x² − 5x + 6 = 0", expr: "x^2 - 5x + 6 = 0" },
                      { name: "Derivative: x³ + 2x", expr: "derive(x^3 + 2x)" },
                      { name: "Integral: ∫(x² − 5x + 6)", expr: "integrate(x^2 - 5x + 6)" },
                      { name: "2×2 Determinant", expr: "det([[1, 2], [3, 4]])" },
                      { name: "Linear System", expr: "2x + 3y = 8, x - y = -1" },
                      { name: "Trig: sin(x) = 0.5", expr: "sin(x) = 0.5" },
                    ]
                  ).map((preset, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => {
                        setEquationInput(preset.expr);
                        handleSolve(preset.expr);
                      }}
                      className={`px-2.5 py-1 rounded-lg border transition-all text-xs cursor-pointer ${isLight
                        ? "bg-slate-50 hover:bg-slate-100 text-slate-700 border-slate-200"
                        : "bg-white/[0.04] hover:bg-white/[0.09] text-slate-300 hover:text-white border-white/[0.08]"
                        }`}
                    >
                      {preset.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>

          </section>

          {/* Right Inspector Sidebar (Clean, Focused Studio Controls) */}
          <aside className={`w-full lg:w-80 xl:w-84 flex flex-col border-t lg:border-t-0 transition-colors ${isChalkboard
            ? "border-amber-900/30 bg-[#09130f]/80"
            : isLight
              ? "border-slate-200 bg-slate-50/70"
              : "border-white/[0.08] bg-white/[0.015]"
            }`} id="right-aside-settings">

            {/* Dynamic settings options box */}
            <div className={`p-5 border-b ${isChalkboard ? "border-amber-900/30" : isLight ? "border-slate-200" : "border-white/[0.08]"}`}>
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Sliders className={`w-4 h-4 ${isLight ? "text-blue-600" : "text-indigo-400"}`} />
                  <h2 className={`text-xs font-semibold uppercase tracking-wider ${isLight ? "text-slate-600" : "text-slate-400"}`}>
                    Lesson Controls
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => setIsThemeMenuOpen(true)}
                  className={`text-[11px] font-medium flex items-center gap-1 hover:underline cursor-pointer ${isLight ? "text-blue-600" : "text-indigo-400"}`}
                >
                  <Palette className="w-3 h-3" />
                  Theme
                </button>
              </div>

              <div className="space-y-5">

                {/* Synthesized voice setting */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className={`text-[10px] uppercase font-bold block tracking-wider ${isChalkboard ? "text-amber-200/70 font-scholar-title" :
                      isLightAcademic ? "text-slate-700 font-sans" :
                        isNotebook ? "text-stone-800 font-academic" :
                          isDarkAI ? "text-slate-300 font-mono" :
                            "text-white/60"
                      }`}>
                      {isChalkboard ? "Lecturer Persona" : "Auto Audio Narrator"}
                    </label>
                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={() => {
                          const testText = isChalkboard
                            ? "Step one: we apply the fundamental theorem of calculus to evaluate the definite integral."
                            : narrator === "assistant"
                              ? "Step one: let us analyze the discriminant to determine the nature of the roots."
                              : narrator === "cyborg"
                                ? "Step one: plotting the quadratic curve and identifying the vertex coordinates."
                                : "Step one: let us factor the quadratic polynomial into linear binomial factors.";
                          triggerAudioNarration(testText);
                        }}
                        className={`text-[9px] px-1.5 py-0.5 rounded flex items-center gap-1 font-mono transition-colors cursor-pointer ${isChalkboard ? "bg-amber-900/40 text-amber-300 hover:bg-amber-800/60" :
                          isLightAcademic ? "bg-blue-100 text-blue-700 hover:bg-blue-200" :
                            isNotebook ? "bg-stone-200 text-stone-800 hover:bg-stone-300" :
                              isDarkAI ? "bg-indigo-950/80 text-cyan-300 border border-indigo-800/40 hover:bg-indigo-900" :
                                "bg-white/10 text-white/80 hover:bg-white/20"
                          }`}
                        title="Preview Narrator Voice"
                      >
                        <Volume2 className="w-3 h-3" />
                        <span>Preview Voice</span>
                      </button>
                      <button
                        onClick={() => setIsMuted(!isMuted)}
                        className={`p-1 rounded transition-colors cursor-pointer ${isLightAcademic ? "text-slate-500 hover:text-slate-800" :
                          isNotebook ? "text-stone-600 hover:text-stone-900" :
                            "text-white/60 hover:text-white"
                          }`}
                        title={isMuted ? "Unmute Voice" : "Mute Voice"}
                      >
                        {isMuted ? <VolumeX className="w-4 h-4 text-red-400" /> : <Volume2 className={`w-4 h-4 ${isChalkboard ? "text-amber-400" : isLightAcademic ? "text-blue-600" : isDarkAI ? "text-cyan-400" : "text-emerald-400"}`} />}
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2" id="narrator-type-deck">
                    <button
                      onClick={() => { setNarrator("natural"); setIsMuted(false); }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded ${narrator === "natural" && !isMuted
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40"
                          : isLightAcademic ? "bg-blue-600 text-white border-blue-600 shadow-sm"
                            : isDarkAI ? "bg-indigo-600 text-white border-indigo-500 shadow-sm"
                              : isNotebook ? "bg-blue-900 text-white border-blue-900 shadow-sm"
                                : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5"
                          : isLightAcademic ? "border-slate-200 text-slate-700 bg-white hover:bg-slate-100"
                            : isDarkAI ? "border-[#273449] text-slate-300 bg-[#111827] hover:bg-[#1a2336]"
                              : isNotebook ? "border-[#E2DAC7] text-stone-700 bg-[#FFFDF8] hover:bg-[#F5EFE0]"
                                : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      {isChalkboard ? "Prof. Emeritus (Male)" : "Professor AI (Male)"}
                    </button>
                    <button
                      onClick={() => { setNarrator("assistant"); setIsMuted(false); }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded ${narrator === "assistant" && !isMuted
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40"
                          : isLightAcademic ? "bg-blue-600 text-white border-blue-600 shadow-sm"
                            : isDarkAI ? "bg-indigo-600 text-white border-indigo-500 shadow-sm"
                              : isNotebook ? "bg-blue-900 text-white border-blue-900 shadow-sm"
                                : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5"
                          : isLightAcademic ? "border-slate-200 text-slate-700 bg-white hover:bg-slate-100"
                            : isDarkAI ? "border-[#273449] text-slate-300 bg-[#111827] hover:bg-[#1a2336]"
                              : isNotebook ? "border-[#E2DAC7] text-stone-700 bg-[#FFFDF8] hover:bg-[#F5EFE0]"
                                : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      {isChalkboard ? "Oxford Fellow (Female)" : "Scholar AI (Female)"}
                    </button>
                    <button
                      onClick={() => { setNarrator("cyborg"); setIsMuted(false); }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded ${narrator === "cyborg" && !isMuted
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40"
                          : isLightAcademic ? "bg-blue-600 text-white border-blue-600 shadow-sm"
                            : isDarkAI ? "bg-indigo-600 text-white border-indigo-500 shadow-sm"
                              : isNotebook ? "bg-blue-900 text-white border-blue-900 shadow-sm"
                                : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5"
                          : isLightAcademic ? "border-slate-200 text-slate-700 bg-white hover:bg-slate-100"
                            : isDarkAI ? "border-[#273449] text-slate-300 bg-[#111827] hover:bg-[#1a2336]"
                              : isNotebook ? "border-[#E2DAC7] text-stone-700 bg-[#FFFDF8] hover:bg-[#F5EFE0]"
                                : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      {isChalkboard ? "Cambridge Fellow" : "Conversational"}
                    </button>
                    <button
                      onClick={() => { setNarrator("mute"); }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded ${narrator === "mute" || isMuted
                        ? isChalkboard ? "bg-[#14231b] text-amber-200/70 border-amber-900/50"
                          : isLightAcademic ? "bg-slate-200 text-slate-800 border-slate-300"
                            : isDarkAI ? "bg-zinc-800 text-white border-zinc-700"
                              : isNotebook ? "bg-stone-300 text-stone-800 border-stone-400"
                                : "bg-zinc-800 text-white border-zinc-700"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5"
                          : isLightAcademic ? "border-slate-200 text-slate-700 bg-white hover:bg-slate-100"
                            : isDarkAI ? "border-[#273449] text-slate-300 bg-[#111827] hover:bg-[#1a2336]"
                              : isNotebook ? "border-[#E2DAC7] text-stone-700 bg-[#FFFDF8] hover:bg-[#F5EFE0]"
                                : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      Muted
                    </button>
                  </div>

                  {/* Active Voice Indicator Badge */}
                  <div className={`mt-2 px-2 py-1 rounded text-[9px] flex items-center justify-between font-mono ${isChalkboard ? "bg-[#111f18] text-amber-300/80 border border-amber-900/30" :
                    isLightAcademic ? "bg-slate-100 text-slate-600 border border-slate-200" :
                      isNotebook ? "bg-[#F5EFE0] text-stone-600 border border-[#E2DAC7]" :
                        isDarkAI ? "bg-[#111827] text-slate-400 border border-[#273449]" :
                          "bg-white/5 text-white/50 border border-white/5"
                    }`}>
                    <span className="truncate">
                      Voice: {getVoiceDisplayName(getBestHumanVoice({ persona: narrator === "assistant" ? "scholar" : narrator === "cyborg" ? "friendly" : "natural" }))}
                    </span>
                    <span className="shrink-0 text-emerald-400 font-sans font-medium text-[8px] uppercase tracking-wider ml-1">
                      Human Audio
                    </span>
                  </div>
                </div>

                {/* Video play speed multiplier */}
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <label className={`text-[10px] uppercase font-bold block tracking-wider ${isChalkboard ? "text-amber-200/70 font-scholar-title" : "text-white/60"}`}>
                      {isChalkboard ? "Lecture Cadence / Speed" : "Narration Pace / Speed"}
                    </label>
                    <span className={`text-[10px] font-mono font-bold ${isChalkboard ? "text-amber-300" : "text-blue-400"}`}>{speed}x</span>
                  </div>
                  <div className={`flex gap-1 p-1 rounded border ${isChalkboard ? "bg-[#111f18] border-amber-900/40" : "bg-white/5 border-white/10"}`}>
                    {[0.5, 1.0, 1.5, 2.0].map((sVal) => (
                      <button
                        key={sVal}
                        onClick={() => setSpeed(sVal)}
                        className={`flex-1 text-[10px] py-1 px-1 text-center font-mono rounded transition-colors ${speed === sVal
                          ? isChalkboard ? "bg-[#1b3829] text-amber-200 font-bold border border-amber-500/30" : "bg-blue-600 text-white font-bold"
                          : isChalkboard ? "text-amber-200/50 hover:text-amber-100" : "text-white/50 hover:text-white"
                          }`}
                      >
                        {sVal}x
                      </button>
                    ))}
                  </div>
                </div>

                {/* Video Render Quality */}
                <div>
                  <div className="flex justify-between items-center mb-2">
                    <label className={`text-[10px] uppercase font-bold block tracking-wider ${isChalkboard ? "text-amber-200/70 font-scholar-title" : "text-white/60"}`}>
                      Video Render Quality
                    </label>
                    <span className={`text-[10px] font-mono font-bold uppercase ${isChalkboard ? "text-amber-300" : "text-blue-400"}`}>
                      {videoQuality === "low" ? "480p15 (Low)" : videoQuality === "medium" ? "720p30 (Med)" : "1080p60 (High)"}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2" id="video-quality-deck">
                    <button
                      onClick={() => setVideoQuality("low")}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded ${videoQuality === "low"
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40" : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5" : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      Low
                    </button>
                    <button
                      onClick={() => {
                        if (!isPremium) {
                          setIsPaymentModalOpen(true);
                        } else {
                          setVideoQuality("medium");
                        }
                      }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded relative ${videoQuality === "medium"
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40" : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5" : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      Medium
                      {!isPremium && <span className="absolute -top-1.5 -right-1.5 text-[7px] bg-amber-400 text-black px-1 rounded font-scholar-title font-bold">FELLOW</span>}
                    </button>
                    <button
                      onClick={() => {
                        if (!isPremium) {
                          setIsPaymentModalOpen(true);
                        } else {
                          setVideoQuality("high");
                        }
                      }}
                      className={`py-2 px-1 text-[10px] font-mono border tracking-tight transition-all rounded relative ${videoQuality === "high"
                        ? isChalkboard ? "bg-[#183626] text-amber-200 border-amber-500/40" : "bg-blue-600 text-white border-blue-500"
                        : isChalkboard ? "border-amber-900/30 text-amber-200/60 hover:bg-white/5" : "border-white/10 text-white/60 hover:bg-white/5"
                        }`}
                    >
                      High
                      {!isPremium && <span className="absolute -top-1.5 -right-1.5 text-[7px] bg-amber-400 text-black px-1 rounded font-scholar-title font-bold">FELLOW</span>}
                    </button>
                  </div>
                </div>

              </div>
            </div>

            {/* Active Generation and History Log Queue */}
            <div className="flex-1 p-6 flex flex-col min-h-[180px]">
              <div className="flex items-center gap-1.5 mb-4">
                <Layers className={`w-4 h-4 ${isChalkboard ? "text-amber-400" : "text-blue-500"}`} />
                <h2 className={`text-xs font-bold uppercase tracking-[0.2em] ${isChalkboard ? "font-scholar-title text-amber-200/80" : "text-white/50"}`}>
                  {isChalkboard ? "Manuscripts & Derivation Queue" : "Render & Synthesis Queue"}
                </h2>
              </div>

              <div className="space-y-3 flex-1 overflow-y-auto max-h-[220px] pr-1.5 scrollbar-thin" id="renders-queue-deck">
                {historyList.map((item, index) => (
                  <div
                    key={index}
                    onClick={() => {
                      setEquationInput(item.equation);
                      handleSolve(item.equation);
                    }}
                    className={`group flex items-center gap-3 p-3 border transition-all cursor-pointer rounded-lg ${solution?.equation.toLowerCase() === item.equation.toLowerCase()
                      ? isChalkboard ? "border-amber-500/60 bg-[#16291e]" : "border-blue-500 bg-blue-950/20"
                      : isChalkboard ? "border-amber-900/30 bg-[#0e1a14] hover:bg-[#14261d]" : "border-white/5 bg-white/5 hover:bg-white/10"
                      }`}
                  >
                    <div className={`w-8 h-8 rounded-lg flex items-center justify-center font-mono text-xs transition-all border ${isChalkboard
                      ? "bg-[#182a20] border-amber-900/40 text-amber-300"
                      : "bg-black/40 text-white/60 group-hover:bg-blue-600/20 group-hover:text-blue-400 border-white/5"
                      }`}>
                      §0{historyList.length - index}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-[11px] font-black uppercase text-white truncate font-mono">
                        {item.equation}
                      </div>
                      <div className="flex items-center justify-between mt-1">
                        <span className={`text-[9px] tracking-wider font-medium ${isChalkboard ? "text-amber-200/50" : "text-white/40"}`}>{item.type}</span>
                        <span className={`text-[8px] px-1 py-0.2 rounded font-mono ${isChalkboard ? "bg-amber-500/15 text-amber-300 border border-amber-500/30" : "bg-emerald-500/10 text-emerald-400"
                          }`}>
                          {item.date}
                        </span>
                      </div>
                    </div>
                    <ChevronRight className="w-3.5 h-3.5 text-white/20 group-hover:text-white transition-colors" />
                  </div>
                ))}
              </div>

              {/* ThetaWise Video Engine: Explain with Video Lesson */}
              <button
                onClick={() => setCurrentView("video_lesson")}
                disabled={!solution}
                className="mt-4 w-full py-3 transition-all font-semibold text-xs tracking-wide cursor-pointer rounded-xl active:scale-[0.99] flex items-center justify-center gap-2 bg-gradient-to-r from-indigo-600 via-sky-600 to-cyan-600 hover:from-indigo-500 hover:via-sky-500 hover:to-cyan-500 disabled:opacity-40 text-white shadow-lg shadow-indigo-500/20"
                id="explain_with_video_btn"
              >
                <Film className="w-4 h-4" />
                Explain with Video
              </button>

              {/* Instant Render Sequence Action */}
              <button
                onClick={handleExportVideo}
                disabled={renderingVideo || !solution}
                className={`mt-2 w-full py-2.5 transition-all font-medium text-xs cursor-pointer rounded-xl active:scale-[0.99] flex items-center justify-center gap-2 border ${isLight
                  ? "bg-white hover:bg-slate-100 border-slate-200 text-slate-700 disabled:opacity-40"
                  : "bg-white/[0.04] hover:bg-white/[0.09] border-white/10 text-slate-200 disabled:opacity-40"
                  }`}
                id="render_sequence_bar"
              >
                {renderingVideo ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    Rendering MP4...
                  </>
                ) : "Quick Manim MP4"}
              </button>
            </div>

          </aside>
        </main>
      )}

      {/* Sleek Glassmorphic Playback Dock Footer (Solver view only) */}
      {currentView === "dashboard" && (
        <footer className={`border-t flex flex-col md:flex-row items-center px-6 sm:px-8 py-3.5 md:h-20 gap-4 md:gap-6 backdrop-blur-xl transition-colors ${isExecutive
          ? "bg-[#0b0e14]/95 border-[#1f2633]"
          : isChalkboard
            ? "bg-[#09130f]/95 border-amber-900/35"
            : isLight
              ? "bg-white/95 border-slate-200"
              : "bg-[#070b14]/90 border-white/[0.08]"
          }`}>

          {/* Playback step indicator */}
          <div className="flex flex-row md:flex-col gap-2 md:gap-0.5 justify-between w-full md:w-28 shrink-0">
            <div className="text-xs font-mono font-semibold flex items-center gap-1.5" id="total_time_tracker">
              <Clock className="w-3.5 h-3.5 text-indigo-400" />
              {solution?.scenes.length ? `Step ${activeSceneIndex + 1} / ${solution.scenes.length}` : "Ready"}
            </div>
            <div className="text-[11px] opacity-55">
              {solution?.equationType || "Interactive Board"}
            </div>
          </div>

          {/* Rounded Transport Controls */}
          <div className="flex gap-2 items-center justify-center shrink-0">
            <button
              onClick={() => {
                if (solution) {
                  const prev = Math.max(0, activeSceneIndex - 1);
                  setActiveSceneIndex(prev);
                  setIsPlaying(false);
                }
              }}
              disabled={!solution || activeSceneIndex === 0}
              className={`w-9 h-9 border flex items-center justify-center transition-colors disabled:opacity-30 cursor-pointer rounded-xl ${isLight
                ? "border-slate-200 text-slate-700 hover:bg-slate-100"
                : "border-white/10 text-slate-200 hover:bg-white/10"
                }`}
              title="Previous Step"
            >
              <SkipBack className="w-4 h-4" />
            </button>

            <button
              onClick={() => {
                if (!solution) return;
                setIsPlaying(!isPlaying);
              }}
              disabled={!solution}
              className="w-10 h-10 flex items-center justify-center transition-all active:scale-95 font-bold disabled:opacity-30 cursor-pointer rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white shadow-md shadow-indigo-500/25"
              title={isPlaying ? "Pause Walkthrough" : "Play Walkthrough"}
            >
              {isPlaying ? (
                <Pause className="w-4 h-4 fill-current" />
              ) : (
                <Play className="w-4 h-4 fill-current ml-0.5" />
              )}
            </button>

            <button
              onClick={() => {
                if (solution) {
                  const next = Math.min(solution.scenes.length - 1, activeSceneIndex + 1);
                  setActiveSceneIndex(next);
                  setIsPlaying(false);
                }
              }}
              disabled={!solution || activeSceneIndex === (solution?.scenes.length || 1) - 1}
              className={`w-9 h-9 border flex items-center justify-center transition-colors disabled:opacity-30 cursor-pointer rounded-xl ${isLight
                ? "border-slate-200 text-slate-700 hover:bg-slate-100"
                : "border-white/10 text-slate-200 hover:bg-white/10"
                }`}
              title="Next Step"
            >
              <SkipForward className="w-4 h-4" />
            </button>
          </div>

          {/* Horizontal step segment tracks */}
          <div className="flex-1 flex gap-2 w-full h-11 items-center overflow-x-auto py-0.5 scrollbar-none pr-56 sm:pr-72" id="timeline-tracks-deck">
            {solution && solution.scenes.length > 0 ? (
              solution.scenes.map((scene, idx) => {
                const isActive = idx === activeSceneIndex;
                return (
                  <button
                    key={idx}
                    onClick={() => {
                      setActiveSceneIndex(idx);
                      setIsPlaying(false);
                    }}
                    className={`h-full flex-1 min-w-[120px] border px-3 flex flex-col justify-center transition-all text-left rounded-xl cursor-pointer ${isActive
                      ? isLight
                        ? "bg-blue-50 border-blue-400 text-blue-900 shadow-2xs"
                        : "bg-indigo-500/20 border-indigo-400/60 text-white shadow-sm"
                      : isLight
                        ? "bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-600"
                        : "bg-white/[0.03] hover:bg-white/[0.07] border-white/[0.08] text-slate-400 hover:text-slate-200"
                      }`}
                  >
                    <span className="text-[9px] font-mono uppercase tracking-wider opacity-65">
                      Step {scene.sceneNumber}
                    </span>
                    <span className={`text-[10px] font-bold truncate block ${isChalkboard ? "font-academic text-[11px]" : ""}`}>{scene.title}</span>
                  </button>
                );
              })
            ) : (
              <div className={`flex-1 flex items-center justify-center text-[10px] uppercase tracking-widest font-mono ${isChalkboard ? "text-amber-200/30 font-scholar-title" : "text-white/20"
                }`}>
                Waiting for equation parsing to map derivation timeline...
              </div>
            )}
          </div>

        </footer>
      )}

      {/* Auth Modal popup */}
      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => {
          setIsAuthModalOpen(false);
          setGuestLimitNotice(null);
        }}
        initialMode={authModalMode}
        onAuthSuccess={handleAuthSuccess}
        guestLimitMessage={guestLimitNotice}
      />

      {/* Scholar Account Settings & Profile Modal */}
      <AccountSettingsModal
        isOpen={isAccountSettingsOpen}
        onClose={() => setIsAccountSettingsOpen(false)}
        userToken={userToken}
        userEmail={userEmail}
        userName={userName}
        isPremium={isPremium}
        authProvider={authProvider}
        onSignOut={handleSignOut}
        onOpenUpgrade={() => setIsPaymentModalOpen(true)}
        onOpenDatabaseHub={() => setIsDatabaseHubOpen(true)}
        onProfileUpdated={(newName) => {
          setUserName(newName);
          localStorage.setItem("math_user_name", newName);
        }}
        onSubscriptionStatusChange={() => {
          if (userToken) {
            fetch("/api/auth/me", { headers: { Authorization: `Bearer ${userToken}` } })
              .then((res) => res.json())
              .then((data) => {
                if (data.is_premium !== undefined) {
                  setIsPremium(data.is_premium);
                  localStorage.setItem("math_premium", String(data.is_premium));
                }
              })
              .catch(() => { });
          }
        }}
      />

      {/* Database Hub & History Modal */}
      <DatabaseHubModal
        isOpen={isDatabaseHubOpen}
        onClose={() => setIsDatabaseHubOpen(false)}
        userToken={userToken}
        userEmail={userEmail}
        onOpenAuth={() => {
          setAuthModalMode("signin");
          setIsAuthModalOpen(true);
        }}
        onSelectEquation={(eq) => {
          setEquationInput(eq);
          handleSolve(eq);
        }}
      />

      {/* Payment Upgrade Modal popup */}
      <PaymentModal
        isOpen={isPaymentModalOpen}
        onClose={() => {
          setIsPaymentModalOpen(false);
          setPaymentSuccessInvoice(null);
        }}
        userToken={userToken}
        initialInvoice={paymentSuccessInvoice}
        initialStep={paymentSuccessInvoice ? "success" : "plans"}
        onPaymentSuccess={(invoice) => {
          setIsPremium(true);
          localStorage.setItem("math_premium", "true");
          if (invoice) {
            setPaymentSuccessInvoice(invoice);
          }
        }}
      />

      {/* Cyber Defense Matrix Modal popup */}
      <CyberShieldModal
        isOpen={isCyberModalOpen}
        onClose={() => setIsCyberModalOpen(false)}
      />

      {/* AI Chat assistant */}
      {currentView !== "aichat" && (
        <AIChat solution={solution} currentSence={currentScene} theme={theme} onSolveEquation={handleSolve} />
      )}

      {/* Floating AI Math Voice Assistant */}
      <VoiceAssistant
        solution={solution}
        activeScene={currentScene}
        currentView={currentView}
        theme={theme}
        onSolveEquation={(eq) => {
          setEquationInput(eq);
          setCurrentView("dashboard");
          handleSolve(eq);
        }}
        onNavigateScene={(dir) => {
          if (!solution || !solution.scenes.length) return;
          if (dir === "next") {
            const next = Math.min(solution.scenes.length - 1, activeSceneIndex + 1);
            setActiveSceneIndex(next);
            setIsPlaying(false);
          } else if (dir === "prev") {
            const prev = Math.max(0, activeSceneIndex - 1);
            setActiveSceneIndex(prev);
            setIsPlaying(false);
          } else if (dir === "first") {
            setActiveSceneIndex(0);
            setIsPlaying(false);
          }
        }}
        onSwitchView={(view) => {
          if (view === "whiteboard" || view === "graph") {
            setCurrentView("dashboard");
          } else if (view === "explanation") {
            setCurrentView("methods");
          } else if (view === "matrix") {
            setCurrentView("matrix");
          } else if (view === "aichat") {
            setCurrentView("aichat");
          }
        }}
      />

    </div>
  );
}
