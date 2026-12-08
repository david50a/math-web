import React, { useEffect, useRef, useState, useCallback, useMemo } from "react";
import {
  Play,
  Pause,
  RotateCcw,
  Volume2,
  VolumeX,
  Maximize2,
  Minimize2,
  Download,
  Film,
  Sparkles,
  Subtitles,
  FastForward,
  Rewind,
  CheckCircle2,
  Layers,
  ChevronRight,
  Video,
  FileVideo,
  FileText,
  ArrowRight,
  BookOpen,
  Loader2
} from "lucide-react";
import { VideoScript, VideoScene, WordProblemPipelineResponse, ThemeType } from "../types";
import { KatexMath } from "./Whiteboard";


interface WordProblemVideoPlayerProps {
  videoScript: VideoScript;
  pipelineResponse: WordProblemPipelineResponse;
  theme?: ThemeType;
  onSendToStudio?: (expr: string) => void;
}

export default function WordProblemVideoPlayer({
  videoScript,
  pipelineResponse,
  theme = "chalkboard",
  onSendToStudio
}: WordProblemVideoPlayerProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  // Playback state
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [currentTime, setCurrentTime] = useState<number>(0);
  const [playbackSpeed, setPlaybackSpeed] = useState<number>(1.0);
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [showSubtitles, setShowSubtitles] = useState<boolean>(true);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [isRecording, setIsRecording] = useState<boolean>(false);
  const [recordingProgress, setRecordingProgress] = useState<number>(0);
  const [isManimRendering, setIsManimRendering] = useState<boolean>(false);
  const [manimVideoUrl, setManimVideoUrl] = useState<string | null>(null);
  const [manimStatusMsg, setManimStatusMsg] = useState<string>("");
  const [manimQuality, setManimQuality] = useState<"low" | "medium" | "high">("medium");

  // Time & Animation refs
  const currentTimeRef = useRef<number>(0);
  const isPlayingRef = useRef<boolean>(false);
  const playbackSpeedRef = useRef<number>(1.0);
  const animationFrameRef = useRef<number | null>(null);
  const lastTimestampRef = useRef<number | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);

  // Speech Narration Ref
  const speechUtteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const currentNarratedSceneIdRef = useRef<string | null>(null);
  const showSubtitlesRef = useRef<boolean>(showSubtitles);
  const isRecordingRef = useRef<boolean>(isRecording);
  // Cached SVG/PNG dataset illustrations for 60FPS canvas drawing
  const illustrationImgCacheRef = useRef<Record<string, HTMLImageElement>>({});

  const totalDuration = videoScript.total_duration_sec || 30.0;

  // Sync refs with state
  useEffect(() => {
    currentTimeRef.current = currentTime;
  }, [currentTime]);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);

  useEffect(() => {
    showSubtitlesRef.current = showSubtitles;
  }, [showSubtitles]);

  useEffect(() => {
    isRecordingRef.current = isRecording;
  }, [isRecording]);

  useEffect(() => {
    playbackSpeedRef.current = playbackSpeed;
    if (speechUtteranceRef.current && window.speechSynthesis) {
      speechUtteranceRef.current.rate = playbackSpeed;
    }
  }, [playbackSpeed]);

  // Lazy-load & cache any dataset SVG/PNG sprite by filename or URL
  const getDatasetSprite = useCallback((fileOrUrl: string): HTMLImageElement | null => {
    if (!fileOrUrl) return null;
    const url = fileOrUrl.startsWith("/") || fileOrUrl.startsWith("http")
      ? fileOrUrl
      : `/api/assets/illustrations/${fileOrUrl}`;
    let img = illustrationImgCacheRef.current[url];
    if (!img) {
      img = new Image();
      img.crossOrigin = "anonymous";
      img.src = url;
      illustrationImgCacheRef.current[url] = img;
    }
    return img.complete && img.naturalWidth > 0 ? img : null;
  }, []);

  const matchSpriteFromText = (text: string): string | null => {
    const t = (text || "").toLowerCase();
    if (t.includes("rocket") || t.includes("spaceship")) return "rocket.svg";
    if (t.includes("plane") || t.includes("airplane") || t.includes("jet") || t.includes("flight")) return "airplane.svg";
    if (t.includes("boat") || t.includes("ship") || t.includes("kayak") || t.includes("river")) return "boat.svg";
    if (t.includes("runner") || t.includes("jogger") || t.includes("hiker") || t.includes("walk")) return "runner.svg";
    if (t.includes("bus") || t.includes("shuttle")) return "bus.svg";
    if (t.includes("cyclist") || t.includes("bike") || t.includes("bicycle")) return "bicycle.svg";
    if (t.includes("train") || t.includes("locomotive")) return "train.svg";
    if (t.includes("car") || t.includes("truck") || t.includes("automobile")) return "car.svg";
    return null;
  };

  const pickVehicleSpriteFile = (actorName: string, questionText: string, fallback: string): string => {
    return matchSpriteFromText(actorName) || matchSpriteFromText(questionText) || fallback;
  };

  // Preload dataset SVG/PNG illustrations referenced in videoScript scenes
  useEffect(() => {
    const scenes = videoScript?.scenes || [];
    scenes.forEach((sc) => {
      const illusts = (sc.visual_params as any)?.illustrations;
      if (Array.isArray(illusts)) {
        illusts.forEach((asset: any) => {
          if (asset?.svg_url) getDatasetSprite(asset.svg_url);
        });
      }
      if (sc.visual_type === "motion_race" || sc.visual_type === "motion_convergence") {
        getDatasetSprite("train.svg");
        getDatasetSprite("car.svg");
        getDatasetSprite("bicycle.svg");
      } else if (sc.visual_type === "extremum_graph") {
        getDatasetSprite("ball.svg");
        getDatasetSprite("rocket.svg");
      }
    });
  }, [videoScript, getDatasetSprite]);

  // Reset player cleanly when a new word problem videoScript arrives
  useEffect(() => {
    setIsPlaying(false);
    isPlayingRef.current = false;
    setCurrentTime(0);
    currentTimeRef.current = 0;
    lastTimestampRef.current = null;
    setManimVideoUrl(null);
    setManimStatusMsg("");
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    currentNarratedSceneIdRef.current = null;
  }, [videoScript]);

  // Current Scene Helper
  const currentScene: VideoScene = useMemo(() => {
    const scenes = videoScript.scenes;
    if (!scenes || scenes.length === 0) {
      return {
        scene_id: "generic",
        title: "Video Explanation",
        phase_label: "Phase 1: Problem Overview",
        start_time_sec: 0,
        duration_sec: totalDuration,
        narration: "",
        subtitles: [],
        visual_type: "generic",
        visual_params: {}
      };
    }
    for (let i = scenes.length - 1; i >= 0; i--) {
      if (currentTime >= scenes[i].start_time_sec - 0.05) {
        return scenes[i];
      }
    }
    return scenes[0];
  }, [videoScript, currentTime, totalDuration]);

  // Active Subtitle Helper
  const activeSubtitle = useMemo(() => {
    if (!showSubtitles || !currentScene.subtitles) return "";
    const match = currentScene.subtitles.find(
      (s) => currentTime >= s.start_sec && currentTime <= s.end_sec
    );
    return match ? match.text : currentScene.narration.slice(0, 90) + "...";
  }, [currentScene, currentTime, showSubtitles]);

  // Handle Speech Narration on Scene Change
  const speakCurrentScene = useCallback((scene: VideoScene) => {
    if (isMuted || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    if (!scene.narration) return;

    const utter = new SpeechSynthesisUtterance(scene.narration);
    utter.rate = playbackSpeedRef.current;
    utter.pitch = 1.0;
    utter.lang = "en-US";
    speechUtteranceRef.current = utter;
    currentNarratedSceneIdRef.current = scene.scene_id;
    window.speechSynthesis.speak(utter);
  }, [isMuted]);

  // Stop Speech
  const stopSpeech = useCallback(() => {
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    currentNarratedSceneIdRef.current = null;
  }, []);

  // Automatically narrate each new scene as playback advances across chapters
  useEffect(() => {
    if (
      isPlaying &&
      !isMuted &&
      !isRecording &&
      currentScene.scene_id &&
      currentNarratedSceneIdRef.current !== currentScene.scene_id
    ) {
      speakCurrentScene(currentScene);
    }
  }, [isPlaying, isMuted, isRecording, currentScene, speakCurrentScene]);

  // Cleanup speech only on unmount
  useEffect(() => {
    return () => {
      if (window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  // Play / Pause toggle
  const togglePlay = () => {
    if (isPlaying) {
      setIsPlaying(false);
      stopSpeech();
    } else {
      if (currentTime >= totalDuration - 0.2) {
        seekTo(0);
      }
      setIsPlaying(true);
      speakCurrentScene(currentScene);
    }
  };

  const seekTo = (timeSec: number) => {
    const clamped = Math.max(0, Math.min(totalDuration, timeSec));
    currentTimeRef.current = clamped;
    setCurrentTime(clamped);
    stopSpeech();
    if (isPlaying) {
      // Find scene at new time
      const targetScene = videoScript.scenes.find(
        (s) => clamped >= s.start_time_sec && clamped <= s.start_time_sec + s.duration_sec
      ) || currentScene;
      speakCurrentScene(targetScene);
    }
  };

  const handleSkip = (deltaSec: number) => {
    seekTo(currentTime + deltaSec);
  };

  // Fullscreen toggle
  const toggleFullscreen = () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen().then(() => setIsFullscreen(true)).catch(() => { });
    } else {
      document.exitFullscreen().then(() => setIsFullscreen(false)).catch(() => { });
    }
  };

  // ══════════════════════════════════════════════════════════════════════════════
  // HIGH-PERFORMANCE 60FPS CANVAS RENDERER
  // ══════════════════════════════════════════════════════════════════════════════
  const renderFrame = useCallback((ctx: CanvasRenderingContext2D, width: number, height: number, time: number) => {
    // Background Dark Slate / Cyber Chalkboard
    const bgGrad = ctx.createLinearGradient(0, 0, width, height);
    bgGrad.addColorStop(0, "#090d16");
    bgGrad.addColorStop(0.5, "#0b1220");
    bgGrad.addColorStop(1, "#050811");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, width, height);

    // Subtle Grid Overlay
    ctx.strokeStyle = "rgba(255, 255, 255, 0.035)";
    ctx.lineWidth = 1;
    const gridSize = 40;
    for (let x = 0; x < width; x += gridSize) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
      ctx.stroke();
    }
    for (let y = 0; y < height; y += gridSize) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
      ctx.stroke();
    }

    // Determine current scene & progress within scene
    const scenes = videoScript.scenes;
    if (!scenes || scenes.length === 0) {
      ctx.fillStyle = "#94a3b8";
      ctx.font = "bold 14px monospace";
      ctx.textAlign = "center";
      ctx.fillText("No video scenes available for this problem.", width / 2, height / 2);
      return;
    }
    let scene = scenes[0];
    for (let i = scenes.length - 1; i >= 0; i--) {
      if (time >= scenes[i].start_time_sec - 0.05) {
        scene = scenes[i];
        break;
      }
    }

    const sceneProgress = Math.min(1.0, Math.max(0.0, (time - scene.start_time_sec) / Math.max(0.1, scene.duration_sec)));
    const globalProgress = Math.min(1.0, Math.max(0.0, time / Math.max(0.1, totalDuration)));

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: MOTION RACE 
    // ──────────────────────────────────────────────────────────────────────────
    if (scene.visual_type === "motion_race") {
      const p = scene.visual_params;
      const v1 = p.speed1 || 60;
      const v2 = p.speed2 || 90;
      const delay = p.delay || 2.0;
      const meetTime = p.meet_time || 4.0;
      const meetDist = p.meet_distance || 360;

      const speedUnit = p.speed_unit || "mph";
      const distUnit = p.distance_unit || "miles";
      const timeUnit = p.time_unit || "hours";
      const distUnitShort = distUnit === "miles" ? "mi" : (distUnit === "kilometers" || distUnit === "km" ? "km" : distUnit === "meters" ? "m" : distUnit);
      const timeUnitShort = timeUnit === "hours" ? "h" : (timeUnit === "minutes" ? "min" : "s");

      // Simulated elapsed problem time T_sim in hours
      // Map global progress: at globalProgress = 0, T_sim = 0; at globalProgress = 0.8, T_sim = meetTime
      const simulatedHours = Math.min(meetTime, (time / (totalDuration * 0.75)) * meetTime);

      const trackY = height * 0.62;
      const startX = width * 0.12;
      const endX = width * 0.88;
      const trackLength = endX - startX;

      // Draw Horizon & Sky Stars
      ctx.fillStyle = "rgba(148, 163, 184, 0.4)";
      for (let i = 0; i < 25; i++) {
        const starX = (i * 73 + 17) % width;
        const starY = (i * 41 + 11) % (trackY - 60);
        ctx.beginPath();
        ctx.arc(starX, starY, (i % 3 === 0) ? 1.5 : 1.0, 0, Math.PI * 2);
        ctx.fill();
      }

      const actor1Label = String(p.actor1 || "Object A").slice(0, 14);
      const actor2Label = String(p.actor2 || "Object B").slice(0, 14);
      const sprite1File = pickVehicleSpriteFile(actor1Label, pipelineResponse?.original_question || "", "car.svg");
      const sprite2File = pickVehicleSpriteFile(actor2Label, pipelineResponse?.original_question || "", "car.svg");
      const hasDistinctVehicles = sprite1File !== sprite2File;
      const lane1Y = hasDistinctVehicles ? trackY - 46 : trackY;
      const lane2Y = hasDistinctVehicles ? trackY + 18 : trackY;

      const drawPathSurface = (spriteFile: string, laneY: number) => {
        if (spriteFile === "train.svg") {
          ctx.strokeStyle = "rgba(71, 85, 105, 0.8)";
          ctx.lineWidth = 4;
          ctx.beginPath();
          ctx.moveTo(startX - 20, laneY);
          ctx.lineTo(endX + 20, laneY);
          ctx.stroke();

          ctx.strokeStyle = "rgba(51, 65, 85, 0.6)";
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(startX - 20, laneY + 8);
          ctx.lineTo(endX + 20, laneY + 8);
          ctx.stroke();

          ctx.strokeStyle = "rgba(100, 116, 139, 0.5)";
          ctx.lineWidth = 2;
          for (let tx = startX; tx <= endX; tx += 24) {
            ctx.beginPath();
            ctx.moveTo(tx, laneY - 4);
            ctx.lineTo(tx, laneY + 12);
            ctx.stroke();
          }
        } else if (spriteFile === "boat.svg") {
          ctx.strokeStyle = "rgba(56, 189, 248, 0.75)";
          ctx.lineWidth = 3;
          ctx.beginPath();
          for (let wx = startX - 20; wx <= endX + 20; wx += 12) {
            const wy = laneY + Math.sin(wx * 0.08 + time * 4) * 3.5;
            if (wx === startX - 20) ctx.moveTo(wx, wy);
            else ctx.lineTo(wx, wy);
          }
          ctx.stroke();
        } else if (spriteFile === "airplane.svg" || spriteFile === "rocket.svg") {
          ctx.save();
          ctx.setLineDash([8, 6]);
          ctx.strokeStyle = "rgba(56, 189, 248, 0.55)";
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          ctx.moveTo(startX - 20, laneY);
          ctx.lineTo(endX + 20, laneY);
          ctx.stroke();
          ctx.restore();
        } else {
          // Generic road / path with dashed center lane
          ctx.fillStyle = "rgba(30, 41, 59, 0.75)";
          ctx.fillRect(startX - 20, laneY - 5, trackLength + 40, 16);
          ctx.save();
          ctx.setLineDash([12, 10]);
          ctx.strokeStyle = "rgba(250, 204, 21, 0.55)";
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(startX - 16, laneY + 3);
          ctx.lineTo(endX + 16, laneY + 3);
          ctx.stroke();
          ctx.restore();
        }
      };

      // Draw one shared surface if same vehicle type, or two tailored lanes if different vehicles
      drawPathSurface(sprite1File, lane1Y);
      if (hasDistinctVehicles) {
        drawPathSurface(sprite2File, lane2Y);
      }

      // Distance Markers Along Track
      ctx.fillStyle = "rgba(148, 163, 184, 0.6)";
      ctx.font = "10px monospace";
      ctx.textAlign = "center";
      const stepM = Math.max(10, Math.round(meetDist / 6));
      for (let m = 0; m <= meetDist + stepM; m += stepM) {
        const markerX = startX + (m / meetDist) * (trackLength * 0.85);
        if (markerX <= endX) {
          ctx.beginPath();
          ctx.arc(markerX, trackY, 2.5, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillText(`${m} ${distUnitShort}`, markerX, trackY + 26);
        }
      }

      // Station Flag / Sign at startX
      ctx.fillStyle = "#38bdf8";
      ctx.fillRect(startX - 6, trackY - 45, 12, 45);
      ctx.fillStyle = "rgba(14, 165, 233, 0.25)";
      ctx.fillRect(startX - 40, trackY - 65, 80, 20);
      ctx.strokeStyle = "#38bdf8";
      ctx.strokeRect(startX - 40, trackY - 65, 80, 20);
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 9px sans-serif";
      ctx.fillText(`START (0 ${distUnitShort})`, startX, trackY - 51);

      // Current positions calculation
      // Train A distance:
      const d1 = v1 * (simulatedHours + delay);
      const frac1 = Math.min(1.0, d1 / meetDist);
      const train1X = startX + frac1 * (trackLength * 0.85);

      // Train B distance:
      let d2 = 0;
      let train2X = startX;
      if (simulatedHours > 0) {
        d2 = v2 * simulatedHours;
        const frac2 = Math.min(1.0, d2 / meetDist);
        train2X = startX + frac2 * (trackLength * 0.85);
      }

      const hasCaughtUp = Math.abs(train1X - train2X) < 4 && simulatedHours >= meetTime * 0.98;

      // ── Draw Actor 1 (Generic Moving Object / Vehicle) ──
      const t1Y = lane1Y - 24;
      // Ambient glow
      const g1 = ctx.createRadialGradient(train1X, t1Y, 5, train1X, t1Y, 45);
      g1.addColorStop(0, "rgba(245, 158, 11, 0.3)");
      g1.addColorStop(1, "transparent");
      ctx.fillStyle = g1;
      ctx.fillRect(train1X - 45, t1Y - 45, 90, 90);

      // Locomotive smoke puffs only when the actor is actually a train
      if (sprite1File === "train.svg") {
        ctx.fillStyle = "rgba(255, 255, 255, 0.15)";
        for (let s = 1; s <= 3; s++) {
          const puffX = train1X - 25 - s * 14;
          const puffY = t1Y - 14 - Math.sin(time * 5 + s) * 4;
          ctx.beginPath();
          ctx.arc(puffX, puffY, 5 + s * 3, 0, Math.PI * 2);
          ctx.fill();
        }
      }

      // Actor 1 Sprite from SVG Dataset (fallback to generic vector body)
      const sprite1 = getDatasetSprite(sprite1File);
      if (sprite1) {
        ctx.drawImage(sprite1, train1X - 42, t1Y - 26, 84, 52);
      } else {
        ctx.fillStyle = "#f59e0b";
        ctx.beginPath();
        ctx.roundRect(train1X - 30, t1Y - 16, 50, 20, 4);
        ctx.fill();
        ctx.fillStyle = "#b45309";
        ctx.fillRect(train1X + 10, t1Y - 12, 8, 16);

        ctx.fillStyle = "#1e293b";
        ctx.beginPath();
        ctx.arc(train1X - 18, t1Y + 6, 5, 0, Math.PI * 2);
        ctx.arc(train1X - 2, t1Y + 6, 5, 0, Math.PI * 2);
        ctx.arc(train1X + 14, t1Y + 6, 5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Headlight beam
      const beamGrad1 = ctx.createLinearGradient(train1X + 20, t1Y, train1X + 80, t1Y);
      beamGrad1.addColorStop(0, "rgba(254, 240, 138, 0.4)");
      beamGrad1.addColorStop(1, "transparent");
      ctx.fillStyle = beamGrad1;
      ctx.beginPath();
      ctx.moveTo(train1X + 20, t1Y - 6);
      ctx.lineTo(train1X + 80, t1Y - 18);
      ctx.lineTo(train1X + 80, t1Y + 12);
      ctx.lineTo(train1X + 20, t1Y + 6);
      ctx.fill();

      // Actor 1 Dynamic HUD Badge
      ctx.font = "bold 9px monospace";
      const badge1Text = `${actor1Label}: ${v1} ${speedUnit}`;
      const badge1W = Math.max(76, ctx.measureText(badge1Text).width + 16);
      ctx.fillStyle = "rgba(245, 158, 11, 0.2)";
      ctx.strokeStyle = "#f59e0b";
      ctx.beginPath();
      ctx.roundRect(train1X - badge1W / 2, t1Y - 44, badge1W, 20, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#fef08a";
      ctx.textAlign = "center";
      ctx.fillText(badge1Text, train1X, t1Y - 30);

      // Distance tag under track for Actor 1
      ctx.fillStyle = "#f59e0b";
      ctx.font = "9px monospace";
      ctx.fillText(`d1 = ${Math.round(d1)} ${distUnitShort}`, train1X, trackY + 44);

      // ── Draw Actor 2 (Generic Moving Object / Vehicle) ──
      const t2Y = lane2Y - 24;
      // Locomotive smoke puffs for Actor 2 if Actor 2 is a train
      if (sprite2File === "train.svg" && simulatedHours > 0) {
        ctx.fillStyle = "rgba(255, 255, 255, 0.15)";
        for (let s = 1; s <= 3; s++) {
          const puffX = train2X - 25 - s * 14;
          const puffY = t2Y - 14 - Math.sin(time * 5 + s) * 4;
          ctx.beginPath();
          ctx.arc(puffX, puffY, 5 + s * 3, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      // Boost trail
      if (simulatedHours > 0) {
        const trailGrad = ctx.createLinearGradient(train2X - 50, t2Y, train2X, t2Y);
        trailGrad.addColorStop(0, "transparent");
        trailGrad.addColorStop(1, "rgba(6, 182, 212, 0.45)");
        ctx.fillStyle = trailGrad;
        ctx.fillRect(train2X - 50, t2Y - 14, 50, 18);
      }

      // Actor 2 Sprite from SVG Dataset (fallback to generic vector body)
      const sprite2 = getDatasetSprite(sprite2File);
      if (sprite2) {
        ctx.drawImage(sprite2, train2X - 42, t2Y - 26, 84, 52);
      } else {
        ctx.fillStyle = "#06b6d4";
        ctx.beginPath();
        ctx.roundRect(train2X - 32, t2Y - 16, 54, 20, 5);
        ctx.fill();
        ctx.fillStyle = "#0891b2";
        ctx.fillRect(train2X - 20, t2Y - 12, 30, 8);

        ctx.fillStyle = "#0f172a";
        ctx.beginPath();
        ctx.arc(train2X - 18, t2Y + 6, 5, 0, Math.PI * 2);
        ctx.arc(train2X, t2Y + 6, 5, 0, Math.PI * 2);
        ctx.arc(train2X + 16, t2Y + 6, 5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Actor 2 Headlight
      const beamGrad2 = ctx.createLinearGradient(train2X + 22, t2Y, train2X + 90, t2Y);
      beamGrad2.addColorStop(0, "rgba(103, 232, 249, 0.6)");
      beamGrad2.addColorStop(1, "transparent");
      ctx.fillStyle = beamGrad2;
      ctx.beginPath();
      ctx.moveTo(train2X + 22, t2Y - 6);
      ctx.lineTo(train2X + 90, t2Y - 18);
      ctx.lineTo(train2X + 90, t2Y + 12);
      ctx.lineTo(train2X + 22, t2Y + 6);
      ctx.fill();

      // Actor 2 Dynamic HUD Badge
      ctx.font = "bold 9px monospace";
      const badge2Text = `${actor2Label}: ${v2} ${speedUnit}`;
      const badge2W = Math.max(76, ctx.measureText(badge2Text).width + 16);
      ctx.fillStyle = "rgba(6, 182, 212, 0.2)";
      ctx.strokeStyle = "#06b6d4";
      ctx.beginPath();
      ctx.roundRect(train2X - badge2W / 2, t2Y - 72, badge2W, 20, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#a5f3fc";
      ctx.textAlign = "center";
      ctx.fillText(badge2Text, train2X, t2Y - 58);

      // Distance tag under track for Actor 2
      ctx.fillStyle = "#06b6d4";
      ctx.font = "9px monospace";
      ctx.fillText(`d2 = ${Math.round(d2)} ${distUnitShort}`, train2X, trackY + 58);

      // ── HUD Panel (Top Center): Clock & Catch-up Gauge ──
      ctx.fillStyle = "rgba(15, 23, 42, 0.75)";
      ctx.strokeStyle = "rgba(255, 255, 255, 0.12)";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 130, 20, 260, 48, 12);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`ELAPSED TIME: ${simulatedHours.toFixed(1)} ${timeUnitShort} / ${meetTime} ${timeUnitShort}`, width * 0.5, 38);

      const gapDist = Math.max(0, Math.round(d1 - d2));
      ctx.fillStyle = hasCaughtUp ? "#4ade80" : "#facc15";
      ctx.font = "bold 10px monospace";
      ctx.fillText(
        hasCaughtUp ? `★ CATCH-UP ACHIEVED! (d1 = d2 = ${Math.round(meetDist)} ${distUnitShort})` : `GAP DISTANCE: ${gapDist} ${distUnitShort}`,
        width * 0.5,
        56
      );

      // Celebration starburst at meeting point
      if (hasCaughtUp) {
        ctx.strokeStyle = "#4ade80";
        ctx.lineWidth = 2;
        const cx = train1X;
        const cy = trackY - 14;
        for (let a = 0; a < 8; a++) {
          const angle = (a * Math.PI) / 4 + time * 3;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(angle) * 15, cy + Math.sin(angle) * 15);
          ctx.lineTo(cx + Math.cos(angle) * 35, cy + Math.sin(angle) * 35);
          ctx.stroke();
        }
      }
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: GEOMETRY PYTHAGOREAN (Right Triangle & Square Proof)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "geometry_pythagorean") {
      const p = scene.visual_params || {};
      const a = Number(p.a) || 5;
      const b = Number(p.b) || 12;
      const c = Number(p.c) || Math.hypot(a, b);
      const areaVal = Number(p.area) || 0.5 * a * b;
      const unit = p.unit || "cm";
      const askingHyp = Boolean(p.asking_for_hyp);
      const fmtVal = (v: number) => (Math.abs(v - Math.round(v)) < 1e-4 ? `${Math.round(v)}` : `${Number(v.toFixed(2))}`);

      // Dynamic scaling so ANY triangle dimensions fit neatly inside the canvas
      const maxLegH = height * 0.34;
      const maxLegW = width * 0.36;
      const rawScale = Math.min(maxLegH / Math.max(a, 1e-3), maxLegW / Math.max(b, 1e-3));
      const drawA = Math.max(60, Math.min(maxLegH, a * rawScale));
      const drawB = Math.max(85, Math.min(maxLegW, b * rawScale));

      const originX = width * 0.5 - drawB * 0.38;
      const originY = height * 0.68;

      const legAX = originX;
      const legAY = originY - drawA;
      const legBX = originX + drawB;
      const legBY = originY;

      // Draw Triangle
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      ctx.moveTo(originX, originY);
      ctx.lineTo(legAX, legAY); // Leg A
      ctx.lineTo(legBX, legBY); // Hypotenuse C
      ctx.lineTo(originX, originY); // Leg B
      ctx.closePath();
      ctx.fillStyle = "rgba(56, 189, 248, 0.14)";
      ctx.fill();
      ctx.stroke();

      // Right Angle Square indicator at origin
      const sqSize = 14;
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 2;
      ctx.strokeRect(originX, originY - sqSize, sqSize, sqSize);

      // Dimension labels
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 12px monospace";
      ctx.textAlign = "right";
      ctx.fillText(`a = ${fmtVal(a)} ${unit}`, originX - 12, (originY + legAY) / 2 + 4);

      ctx.textAlign = "center";
      ctx.fillStyle = scene.scene_id === "situation" && !askingHyp ? "#facc15" : "#4ade80";
      ctx.fillText(
        scene.scene_id === "situation" && !askingHyp ? `b = ? ${unit}` : `b = ${fmtVal(b)} ${unit}`,
        (originX + legBX) / 2,
        originY + 22
      );

      ctx.fillStyle = scene.scene_id === "situation" && askingHyp ? "#facc15" : "#f43f5e";
      ctx.textAlign = "left";
      ctx.fillText(
        scene.scene_id === "situation" && askingHyp ? `c = ? ${unit}` : `c = ${fmtVal(c)} ${unit}`,
        (legAX + legBX) / 2 + 12,
        (legAY + legBY) / 2 - 10
      );

      // Square areas on sides & Theorem Banner
      if (scene.scene_id !== "situation") {
        // Square on side a (clamped so it never clips off the left edge)
        const sqA = Math.min(drawA, originX - 24);
        if (sqA >= 36) {
          ctx.fillStyle = "rgba(245, 158, 11, 0.18)";
          ctx.strokeStyle = "#f59e0b";
          ctx.lineWidth = 1.5;
          ctx.fillRect(originX - sqA, originY - sqA, sqA, sqA);
          ctx.strokeRect(originX - sqA, originY - sqA, sqA, sqA);
          ctx.fillStyle = "#fef08a";
          ctx.font = "bold 11px monospace";
          ctx.textAlign = "center";
          ctx.fillText(`a² = ${fmtVal(a * a)}`, originX - sqA / 2, originY - sqA / 2 + 4);
        }

        // Area / b² strip under leg b
        const sqBH = Math.min(48, height - originY - 68);
        if (sqBH >= 24) {
          ctx.fillStyle = "rgba(16, 185, 129, 0.18)";
          ctx.strokeStyle = "#10b981";
          ctx.fillRect(originX, originY + 28, drawB, sqBH);
          ctx.strokeRect(originX, originY + 28, drawB, sqBH);
          ctx.fillStyle = "#a7f3d0";
          ctx.font = "bold 11px monospace";
          ctx.textAlign = "center";
          ctx.fillText(
            scene.scene_id === "conclusion"
              ? `Area = ½(${fmtVal(a)})(${fmtVal(b)}) = ${fmtVal(areaVal)} ${unit}²`
              : `b² = ${fmtVal(b * b)}`,
            originX + drawB / 2,
            originY + 28 + sqBH / 2 + 4
          );
        }

        // Top Banner Theorem
        ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
        ctx.strokeStyle = "#38bdf8";
        ctx.beginPath();
        ctx.roundRect(width * 0.5 - 165, 20, 330, 44, 10);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#38bdf8";
        ctx.font = "bold 12px monospace";
        ctx.textAlign = "center";
        ctx.fillText(
          `${fmtVal(a)}² + ${fmtVal(b)}² = ${fmtVal(a * a)} + ${fmtVal(b * b)} = ${fmtVal(c * c)} = ${fmtVal(c)}²`,
          width * 0.5,
          46
        );
      }
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: GEOMETRY RECTANGLE (Perimeter & Area plot)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "geometry_rectangle") {
      const p = scene.visual_params;
      const l = p.length || 15;
      const w = p.width || 12;
      const perim = p.perimeter || 54;
      const area = p.area || 180;
      const unit = p.unit || "meters";

      const scale = Math.min(width, height) * 0.016;
      const rectW = l * scale;
      const rectH = w * scale;
      const rx = (width - rectW) / 2;
      const ry = (height - rectH) / 2 + 10;

      // Draw Garden Rectangle
      ctx.fillStyle = "rgba(16, 185, 129, 0.15)";
      ctx.strokeStyle = "#10b981";
      ctx.lineWidth = 3.5;
      ctx.fillRect(rx, ry, rectW, rectH);
      ctx.strokeRect(rx, ry, rectW, rectH);

      // Internal Garden Grid Tiles
      ctx.strokeStyle = "rgba(16, 185, 129, 0.15)";
      ctx.lineWidth = 1;
      const tileStep = rectW / 5;
      for (let gx = rx + tileStep; gx < rx + rectW; gx += tileStep) {
        ctx.beginPath();
        ctx.moveTo(gx, ry);
        ctx.lineTo(gx, ry + rectH);
        ctx.stroke();
      }
      const tileHStep = rectH / 4;
      for (let gy = ry + tileHStep; gy < ry + rectH; gy += tileHStep) {
        ctx.beginPath();
        ctx.moveTo(rx, gy);
        ctx.lineTo(rx + rectW, gy);
        ctx.stroke();
      }

      // Dimensions Calipers
      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 13px monospace";
      ctx.textAlign = "center";
      // Length (top)
      ctx.fillText(`Length: ${l} ${unit}`, rx + rectW / 2, ry - 14);
      // Width (right)
      ctx.fillText(`Width: ${w} ${unit}`, rx + rectW + 55, ry + rectH / 2);

      // Center Area Badge
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#10b981";
      ctx.beginPath();
      ctx.roundRect(rx + rectW / 2 - 75, ry + rectH / 2 - 25, 150, 50, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 12px monospace";
      ctx.fillText(`Area: ${area} sq ${unit}`, rx + rectW / 2, ry + rectH / 2 - 4);
      ctx.fillStyle = "#94a3b8";
      ctx.font = "10px monospace";
      ctx.fillText(`Perimeter: 2(l + w) = ${perim} ${unit}`, rx + rectW / 2, ry + rectH / 2 + 14);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: WORK RATE (Dual Flow Pipes & Filling Reservoir)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "work_rate") {
      const p = scene.visual_params;
      const t1 = p.t1 || 4.0;
      const t2 = p.t2 || 6.0;
      const tComb = p.t_comb || 2.4;
      const unit = p.unit || "hours";
      const timeUnitShort = unit === "hours" ? "h" : (unit === "minutes" ? "min" : (unit === "days" ? "d" : unit));

      const tankW = width * 0.32;
      const tankH = height * 0.48;
      const tankX = (width - tankW) / 2;
      const tankY = height * 0.38;

      // Simulated fill progress
      const simH = Math.min(tComb, (time / (totalDuration * 0.75)) * tComb);
      const fillPct = Math.min(1.0, simH / tComb);

      // Draw Glass Reservoir Tank
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 4;
      ctx.strokeRect(tankX, tankY, tankW, tankH);

      // Water Level with Wave Animation
      const waterH = tankH * fillPct;
      const waterY = tankY + tankH - waterH;
      const waterGrad = ctx.createLinearGradient(0, waterY, 0, tankY + tankH);
      waterGrad.addColorStop(0, "rgba(56, 189, 248, 0.7)");
      waterGrad.addColorStop(1, "rgba(3, 105, 161, 0.9)");
      ctx.fillStyle = waterGrad;

      ctx.beginPath();
      ctx.moveTo(tankX, waterY);
      for (let wx = tankX; wx <= tankX + tankW; wx += 10) {
        const wave = Math.sin((wx / 20) + time * 6) * 3;
        ctx.lineTo(wx, waterY + wave);
      }
      ctx.lineTo(tankX + tankW, tankY + tankH);
      ctx.lineTo(tankX, tankY + tankH);
      ctx.closePath();
      ctx.fill();

      // Pipe 1 (Left - Worker A)
      const p1X = tankX - 70;
      const p1Y = tankY - 30;
      ctx.fillStyle = "#f59e0b";
      ctx.fillRect(p1X, p1Y, 90, 16);
      ctx.fillRect(tankX + 10, p1Y, 16, 40);
      // Stream
      ctx.fillStyle = "rgba(245, 158, 11, 0.6)";
      ctx.fillRect(tankX + 14, p1Y + 40, 8, Math.max(0, waterY - (p1Y + 40)));

      ctx.fillStyle = "#fef08a";
      ctx.font = "bold 10px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`Worker A: 1/${t1} job/${timeUnitShort}`, p1X + 45, p1Y - 8);

      // Pipe 2 (Right - Worker B)
      const p2X = tankX + tankW - 20;
      const p2Y = tankY - 30;
      ctx.fillStyle = "#06b6d4";
      ctx.fillRect(p2X, p2Y, 90, 16);
      ctx.fillRect(tankX + tankW - 26, p2Y, 16, 40);
      // Stream
      ctx.fillStyle = "rgba(6, 182, 212, 0.6)";
      ctx.fillRect(tankX + tankW - 22, p2Y + 40, 8, Math.max(0, waterY - (p2Y + 40)));

      ctx.fillStyle = "#a5f3fc";
      ctx.font = "bold 10px monospace";
      ctx.fillText(`Worker B: 1/${t2} job/${timeUnitShort}`, p2X + 45, p2Y - 8);

      // Tank Fill Gauge
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 110, 20, 220, 46, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`JOB PROGRESS: ${Math.round(fillPct * 100)}% COMPLETE`, width * 0.5, 38);
      ctx.fillStyle = fillPct >= 0.99 ? "#4ade80" : "#facc15";
      ctx.font = "bold 10px monospace";
      ctx.fillText(`Time Working Together: ${simH.toFixed(2)} / ${tComb} ${unit}`, width * 0.5, 54);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: LINEAR BALANCE (Ticket / Quantity Scale)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "linear_balance") {
      const p = scene.visual_params;
      const xVal = p.x || 30;
      const yVal = p.y || 20;
      const c1 = p.c1 || 5;
      const c2 = p.c2 || 8;
      const totalItems = p.total_items || 50;
      const totalCost = p.total_cost || 310;
      const currencySym = p.currency_sym || "$";
      const itemUnit = p.item_unit || "Items";

      const scaleCenterX = width * 0.5;
      const scaleBaseY = height * 0.72;
      const beamLength = width * 0.44;

      // Draw Balance Beam Scale
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 4;
      // Fulcrum Triangle
      ctx.beginPath();
      ctx.moveTo(scaleCenterX, scaleBaseY - 60);
      ctx.lineTo(scaleCenterX - 25, scaleBaseY);
      ctx.lineTo(scaleCenterX + 25, scaleBaseY);
      ctx.closePath();
      ctx.fillStyle = "#334155";
      ctx.fill();
      ctx.stroke();

      // Crossbar Beam
      ctx.beginPath();
      ctx.moveTo(scaleCenterX - beamLength / 2, scaleBaseY - 60);
      ctx.lineTo(scaleCenterX + beamLength / 2, scaleBaseY - 60);
      ctx.strokeStyle = "#e2e8f0";
      ctx.lineWidth = 5;
      ctx.stroke();

      // Left Pan (First Class: x)
      const leftPanX = scaleCenterX - beamLength / 2;
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(leftPanX, scaleBaseY - 60);
      ctx.lineTo(leftPanX - 35, scaleBaseY - 15);
      ctx.moveTo(leftPanX, scaleBaseY - 60);
      ctx.lineTo(leftPanX + 35, scaleBaseY - 15);
      ctx.stroke();

      ctx.fillStyle = "rgba(56, 189, 248, 0.25)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.arc(leftPanX, scaleBaseY - 15, 40, 0, Math.PI);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`${xVal} Type 1`, leftPanX, scaleBaseY + 12);
      ctx.fillStyle = "#38bdf8";
      ctx.font = "10px monospace";
      ctx.fillText(`(${currencySym}${c1} ea = ${currencySym}${xVal * c1})`, leftPanX, scaleBaseY + 26);

      // Right Pan (Second Class: y)
      const rightPanX = scaleCenterX + beamLength / 2;
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(rightPanX, scaleBaseY - 60);
      ctx.lineTo(rightPanX - 35, scaleBaseY - 15);
      ctx.moveTo(rightPanX, scaleBaseY - 60);
      ctx.lineTo(rightPanX + 35, scaleBaseY - 15);
      ctx.stroke();

      ctx.fillStyle = "rgba(168, 85, 247, 0.25)";
      ctx.strokeStyle = "#a855f7";
      ctx.beginPath();
      ctx.arc(rightPanX, scaleBaseY - 15, 40, 0, Math.PI);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`${yVal} Type 2`, rightPanX, scaleBaseY + 12);
      ctx.fillStyle = "#c084fc";
      ctx.font = "10px monospace";
      ctx.fillText(`(${currencySym}${c2} ea = ${currencySym}${yVal * c2})`, rightPanX, scaleBaseY + 26);

      // Top System Balance Gauge
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 130, 20, 260, 48, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`TOTAL VALUE: ${currencySym}${totalCost} BALANCED`, width * 0.5, 38);
      ctx.fillStyle = "#94a3b8";
      ctx.font = "10px monospace";
      ctx.fillText(`Total Items: ${xVal} + ${yVal} = ${totalItems} ${itemUnit}`, width * 0.5, 54);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: EXTREMUM GRAPH (Function, Derivative & Tangent Line)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "extremum_graph") {
      const p = scene.visual_params;
      const a3 = p.a3 !== undefined ? p.a3 : 0.0;
      const a = p.a !== undefined ? p.a : (a3 !== 0 ? 0.0 : 1.0);
      const b = p.b !== undefined ? p.b : (a3 !== 0 ? 27.0 : 8.0);
      const c = p.c !== undefined ? p.c : 0.0;
      const funcName = p.func_name || "f";
      const evalY = (xv: number) => a3 * xv * xv * xv + a * xv * xv + b * xv + c;
      const evalDeriv = (xv: number) => 3 * a3 * xv * xv + 2 * a * xv + b;
      const xCrit = p.x_crit !== undefined ? p.x_crit : (a3 !== 0 ? (a3 < 0 && b > 0 ? Math.sqrt(b / (-3 * a3)) : 6.0) : -b / (2 * a));
      const yCrit = p.y_crit !== undefined ? p.y_crit : evalY(xCrit);
      const isMin = p.is_min !== undefined ? p.is_min : (a3 !== 0 ? false : a > 0);
      const extremaType = p.extrema_type || (isMin ? "Global Minimum" : "Global Maximum");
      const funcLatex = p.func_latex || `${funcName}(x) = ${a === 1 ? "" : a === -1 ? "-" : a}x² ${b >= 0 ? "+" : "-"} ${Math.abs(b)}x`;
      const derivLatex = p.deriv_latex || `${funcName}'(x) = ${2 * a}x ${b >= 0 ? "+" : "-"} ${Math.abs(b)}`;

      // Coordinate Viewport Configuration
      const originX = width * 0.48;
      const originY = height * 0.54;
      const plotW = Math.min(width * 0.72, 640);
      const plotH = Math.min(height * 0.52, 270);

      const spanX = Math.max(7, Math.abs(xCrit) * 2.5);
      const xMin = xCrit - spanX;
      const xMax = xCrit + spanX;
      const spanY = Math.max(14, Math.abs(yCrit) * 1.8);

      // Coordinate transformation functions
      const toPxX = (x: number) => originX + ((x - xCrit) / spanX) * (plotW * 0.45);
      const toPxY = (y: number) => {
        const offset = isMin ? (plotH * 0.28) : -(plotH * 0.28);
        return originY - ((y - yCrit) / spanY) * (plotH * 0.45) + offset;
      };

      // 1. Grid Background & Numerical Axes
      ctx.save();
      ctx.strokeStyle = "rgba(148, 163, 184, 0.08)";
      ctx.lineWidth = 1;
      const stepX = Math.max(1, Math.round(spanX / 4));
      for (let gx = Math.floor(xMin); gx <= Math.ceil(xMax); gx += stepX) {
        const px = toPxX(gx);
        ctx.beginPath();
        ctx.moveTo(px, originY - plotH * 0.48);
        ctx.lineTo(px, originY + plotH * 0.48);
        ctx.stroke();

        ctx.fillStyle = "rgba(148, 163, 184, 0.4)";
        ctx.font = "9px monospace";
        ctx.textAlign = "center";
        ctx.fillText(`${gx}`, px, toPxY(0) + 12);
      }

      // X-Axis (y = 0)
      const zeroY = toPxY(0);
      ctx.strokeStyle = "rgba(148, 163, 184, 0.45)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(originX - plotW * 0.46, zeroY);
      ctx.lineTo(originX + plotW * 0.46, zeroY);
      ctx.stroke();
      // Arrow
      ctx.fillStyle = "rgba(148, 163, 184, 0.7)";
      ctx.beginPath();
      ctx.moveTo(originX + plotW * 0.46, zeroY);
      ctx.lineTo(originX + plotW * 0.46 - 8, zeroY - 4);
      ctx.lineTo(originX + plotW * 0.46 - 8, zeroY + 4);
      ctx.fill();
      ctx.font = "italic 11px sans-serif";
      ctx.fillText("x", originX + plotW * 0.46 + 10, zeroY + 4);

      // Y-Axis (x = 0)
      const zeroX = toPxX(0);
      ctx.beginPath();
      ctx.moveTo(zeroX, originY + plotH * 0.46);
      ctx.lineTo(zeroX, originY - plotH * 0.46);
      ctx.stroke();
      // Arrow
      ctx.beginPath();
      ctx.moveTo(zeroX, originY - plotH * 0.46);
      ctx.lineTo(zeroX - 4, originY - plotH * 0.46 + 8);
      ctx.lineTo(zeroX + 4, originY - plotH * 0.46 + 8);
      ctx.fill();
      ctx.fillText(`${funcName}(x)`, zeroX + 8, originY - plotH * 0.46 + 4);

      // 2b. Animated Dataset Projectile Sprite flying along the curve (ball/rocket)
      const isProjectileCurve = funcName === "h" || (pipelineResponse?.original_question || "").toLowerCase().includes("ball") || (pipelineResponse?.original_question || "").toLowerCase().includes("rocket");
      if (isProjectileCurve) {
        const projFile = (pipelineResponse?.original_question || "").toLowerCase().includes("rocket") ? "rocket.svg" : "ball.svg";
        const projImg = getDatasetSprite(projFile);
        if (projImg) {
          const tTravel = Math.max(0, Math.min(2 * xCrit, (globalProgress * 1.15) * (2 * Math.max(0.5, xCrit))));
          const curX = Math.min(xMax - 0.2, Math.max(0, tTravel));
          const curY = evalY(curX);
          const bx = toPxX(curX);
          const by = toPxY(curY);
          ctx.save();
          ctx.shadowColor = "#f97316";
          ctx.shadowBlur = 14;
          ctx.drawImage(projImg, bx - 18, by - 18, 36, 36);
          ctx.restore();
        }
      }

      // 3. Plot Objective Function Curve f(x)
      ctx.shadowColor = "#38bdf8";
      ctx.shadowBlur = 12;
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      const numPoints = 80;
      let first = true;
      for (let i = 0; i <= numPoints; i++) {
        const xVal = xMin + (i / numPoints) * (xMax - xMin);
        const yVal = evalY(xVal);
        const px = toPxX(xVal);
        const py = toPxY(yVal);
        if (first) {
          ctx.moveTo(px, py);
          first = false;
        } else {
          ctx.lineTo(px, py);
        }
      }
      ctx.stroke();
      ctx.shadowBlur = 0; // reset glow

      // Function Curve Callout Tag
      const tagX = toPxX(xCrit + spanX * 0.45);
      const tagY = toPxY(evalY(xCrit + spanX * 0.45));
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(tagX - 5, tagY - 24, 130, 24, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "center";
      ctx.fillText(funcLatex.slice(0, 16), tagX + 60, tagY - 8);

      // 3. Plot Derivative Curve f'(x) (Amber Line)
      if (p.show_derivative !== false) {
        ctx.save();
        ctx.strokeStyle = "#fbbf24";
        ctx.lineWidth = 2.5;
        ctx.setLineDash([6, 4]);

        ctx.beginPath();
        if (a3 !== 0) {
          const numDPts = 60;
          for (let di = 0; di <= numDPts; di++) {
            const dx = xMin + (di / numDPts) * (xMax - xMin);
            const dy = evalDeriv(dx);
            const dpx = toPxX(dx);
            const dpy = toPxY(dy);
            if (di === 0) ctx.moveTo(dpx, dpy);
            else ctx.lineTo(dpx, dpy);
          }
        } else {
          const dY1 = evalDeriv(xMin);
          const dY2 = evalDeriv(xMax);
          ctx.moveTo(toPxX(xMin), toPxY(dY1));
          ctx.lineTo(toPxX(xMax), toPxY(dY2));
        }
        ctx.stroke();
        ctx.setLineDash([]);

        // Stationary Point Indicator at zero crossing (xCrit, 0)
        const zeroPtX = toPxX(xCrit);
        const zeroPtY = toPxY(0);
        ctx.fillStyle = "#fbbf24";
        ctx.beginPath();
        ctx.arc(zeroPtX, zeroPtY, 5, 0, Math.PI * 2);
        ctx.fill();

        ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
        ctx.strokeStyle = "#fbbf24";
        ctx.beginPath();
        ctx.roundRect(zeroPtX - 65, zeroPtY - 32, 130, 22, 5);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#fbbf24";
        ctx.font = "bold 9px monospace";
        ctx.textAlign = "center";
        ctx.fillText(`${funcName}'(x) = 0 Stationary Point`, zeroPtX, zeroPtY - 18);
        ctx.restore();
      }

      // 4. Animated Tangent Scanner (Sweeping toward extremum)
      if (p.show_tangent !== false) {
        // Probe sweeps from left toward the critical point as scene plays
        const probeProgress = Math.min(1.0, sceneProgress * 1.3);
        const sweepStart = xCrit - spanX * 0.45;
        const currentProbeX = sweepStart + (xCrit - sweepStart) * probeProgress;
        const currentProbeY = evalY(currentProbeX);
        const currentSlope = evalDeriv(currentProbeX);

        const probePxX = toPxX(currentProbeX);
        const probePxY = toPxY(currentProbeY);

        // Instantaneous Tangent Line
        const isHorizontal = Math.abs(currentSlope) < 0.15;
        ctx.strokeStyle = isHorizontal ? "#4ade80" : "#f59e0b";
        ctx.lineWidth = 3;
        const tLen = 65;
        // Slope angle in canvas coordinates
        const scaleAspect = (plotH * 0.45 / spanY) / (plotW * 0.45 / spanX);
        const visualAngle = -Math.atan(currentSlope * scaleAspect);

        ctx.beginPath();
        ctx.moveTo(probePxX - Math.cos(visualAngle) * tLen, probePxY - Math.sin(visualAngle) * tLen);
        ctx.lineTo(probePxX + Math.cos(visualAngle) * tLen, probePxY + Math.sin(visualAngle) * tLen);
        ctx.stroke();

        // Tangent Probe Contact Dot
        ctx.fillStyle = isHorizontal ? "#4ade80" : "#ffffff";
        ctx.beginPath();
        ctx.arc(probePxX, probePxY, 5, 0, Math.PI * 2);
        ctx.fill();

        // Tangent Slope Readout HUD
        ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
        ctx.strokeStyle = isHorizontal ? "#4ade80" : "#f59e0b";
        ctx.beginPath();
        ctx.roundRect(probePxX - 70, probePxY + (isMin ? -46 : 24), 140, 24, 6);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = isHorizontal ? "#4ade80" : "#fef08a";
        ctx.font = "bold 9px monospace";
        ctx.textAlign = "center";
        ctx.fillText(
          isHorizontal ? "Slope m = 0 (Horizontal Tangent!)" : `Tangent Slope: m = ${currentSlope.toFixed(2)}`,
          probePxX,
          probePxY + (isMin ? -30 : 40)
        );
      }

      // 5. Critical Extremum Vertex Callout & Radar Pulse
      if (p.show_critical_point !== false) {
        const vPxX = toPxX(xCrit);
        const vPxY = toPxY(yCrit);

        // Animated Concentric Pulse
        const pulseR = 8 + (Math.sin(time * 5) + 1) * 7;
        ctx.strokeStyle = "rgba(74, 222, 128, 0.4)";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(vPxX, vPxY, pulseR, 0, Math.PI * 2);
        ctx.stroke();

        // Central Vertex Dot
        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(vPxX, vPxY, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#4ade80";
        ctx.lineWidth = 3;
        ctx.stroke();

        // Dashed Drop Lines to Axes
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = "rgba(74, 222, 128, 0.5)";
        ctx.lineWidth = 1.5;
        // Drop to X-Axis
        ctx.beginPath();
        ctx.moveTo(vPxX, vPxY);
        ctx.lineTo(vPxX, toPxY(0));
        ctx.stroke();
        // Drop to Y-Axis
        ctx.beginPath();
        ctx.moveTo(vPxX, vPxY);
        ctx.lineTo(toPxX(0), vPxY);
        ctx.stroke();
        ctx.restore();

        // Vertex Mathematical Badge
        const cardX = vPxX + (vPxX > width * 0.5 ? -180 : 25);
        const cardY = vPxY + (isMin ? -82 : 24);
        ctx.fillStyle = "rgba(10, 16, 32, 0.95)";
        ctx.strokeStyle = "#4ade80";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.roundRect(cardX, cardY, 170, 56, 8);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#4ade80";
        ctx.font = "bold 10px monospace";
        ctx.textAlign = "left";
        ctx.fillText(`★ ${extremaType.toUpperCase()}`, cardX + 10, cardY + 16);
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 10px monospace";
        ctx.fillText(`Vertex: (${xCrit}, ${yCrit})`, cardX + 10, cardY + 32);
        ctx.fillStyle = "#94a3b8";
        ctx.font = "9px monospace";
        ctx.fillText(`f'(${xCrit}) = 0 ➔ Slope Zero`, cardX + 10, cardY + 46);
      }

      // 6. Top Visual Explanation Header
      ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 190, 18, 380, 48, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`CALCULUS OPTIMIZATION: ${extremaType.toUpperCase()}`, width * 0.5, 36);
      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 10px monospace";
      ctx.fillText(`${funcLatex}  |  Stationary: ${derivLatex} = 0 ⟹ x = ${xCrit}`, width * 0.5, 52);

      ctx.restore();
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: MIXTURE & CHEMICAL CONCENTRATION
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "mixture_beakers") {
      const p = scene.visual_params;
      const c1 = p.c1 || 20;
      const v1 = p.v1 || 10;
      const c2 = p.c2 || 50;
      const v2 = p.v2 || 20;
      const cFinal = p.c_final || 40;
      const vTotal = p.v_total || 30;
      const unit = p.unit || "L";

      const beakerW = 90;
      const beakerH = 130;
      const beakerY = height * 0.44;

      // Beaker 1 (Left - Solution A)
      const b1X = width * 0.22 - beakerW / 2;
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 3.5;
      ctx.strokeRect(b1X, beakerY, beakerW, beakerH);
      // Graduations
      ctx.strokeStyle = "rgba(255, 255, 255, 0.3)";
      ctx.lineWidth = 1;
      for (let g = 1; g <= 4; g++) {
        ctx.beginPath();
        ctx.moveTo(b1X, beakerY + (g * beakerH) / 5);
        ctx.lineTo(b1X + 15, beakerY + (g * beakerH) / 5);
        ctx.stroke();
      }
      // Fluid 1 (Emerald)
      const fill1 = beakerH * 0.7;
      ctx.fillStyle = "rgba(16, 185, 129, 0.75)";
      ctx.fillRect(b1X + 3, beakerY + beakerH - fill1, beakerW - 6, fill1 - 3);

      // Bubbling Solute Particles
      ctx.fillStyle = "#ffffff";
      for (let i = 0; i < 4; i++) {
        const bx = b1X + 15 + ((i * 23 + time * 20) % (beakerW - 30));
        const by = beakerY + beakerH - ((i * 19 + time * 25) % fill1);
        ctx.beginPath();
        ctx.arc(bx, by, 2, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`Sol. A: ${c1}%`, b1X + beakerW / 2, beakerY - 12);
      ctx.fillStyle = "#ffffff";
      ctx.font = "10px monospace";
      ctx.fillText(`${v1} ${unit}`, b1X + beakerW / 2, beakerY + beakerH + 18);

      // Beaker 2 (Right - Solution B)
      const b2X = width * 0.78 - beakerW / 2;
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 3.5;
      ctx.strokeRect(b2X, beakerY, beakerW, beakerH);
      for (let g = 1; g <= 4; g++) {
        ctx.beginPath();
        ctx.moveTo(b2X + beakerW - 15, beakerY + (g * beakerH) / 5);
        ctx.lineTo(b2X + beakerW, beakerY + (g * beakerH) / 5);
        ctx.stroke();
      }
      // Fluid 2 (Violet)
      const fill2 = beakerH * 0.7;
      ctx.fillStyle = "rgba(168, 85, 247, 0.75)";
      ctx.fillRect(b2X + 3, beakerY + beakerH - fill2, beakerW - 6, fill2 - 3);

      for (let i = 0; i < 4; i++) {
        const bx = b2X + 15 + ((i * 29 + time * 18) % (beakerW - 30));
        const by = beakerY + beakerH - ((i * 21 + time * 22) % fill2);
        ctx.beginPath();
        ctx.arc(bx, by, 2, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.fillStyle = "#c084fc";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`Sol. B: ${c2}%`, b2X + beakerW / 2, beakerY - 12);
      ctx.fillStyle = "#ffffff";
      ctx.font = "10px monospace";
      ctx.fillText(`${v2} ${unit}`, b2X + beakerW / 2, beakerY + beakerH + 18);

      // Center Mixture Flask
      const flaskW = 140;
      const flaskH = 150;
      const flaskX = width * 0.5 - flaskW / 2;
      const flaskY = height * 0.42;

      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(flaskX + 45, flaskY);
      ctx.lineTo(flaskX + 45, flaskY + 35);
      ctx.lineTo(flaskX, flaskY + flaskH);
      ctx.lineTo(flaskX + flaskW, flaskY + flaskH);
      ctx.lineTo(flaskX + flaskW - 45, flaskY + 35);
      ctx.lineTo(flaskX + flaskW - 45, flaskY);
      ctx.stroke();

      // Fluid rising in center flask
      const mixPct = Math.min(1.0, sceneProgress * 1.2);
      const fluidH = (flaskH - 35) * 0.75 * mixPct;
      ctx.fillStyle = "rgba(6, 182, 212, 0.85)";
      ctx.beginPath();
      ctx.moveTo(flaskX + 5, flaskY + flaskH);
      ctx.lineTo(flaskX + flaskW - 5, flaskY + flaskH);
      ctx.lineTo(flaskX + flaskW - 25, flaskY + flaskH - fluidH);
      ctx.lineTo(flaskX + 25, flaskY + flaskH - fluidH);
      ctx.closePath();
      ctx.fill();

      // Pouring streams in Scene 2/3
      if (sceneProgress > 0.15 && sceneProgress < 0.95) {
        ctx.strokeStyle = "rgba(16, 185, 129, 0.6)";
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.moveTo(b1X + beakerW, beakerY + 10);
        ctx.quadraticCurveTo(flaskX + 20, beakerY + 20, flaskX + 40, flaskY + 50);
        ctx.stroke();

        ctx.strokeStyle = "rgba(168, 85, 247, 0.6)";
        ctx.beginPath();
        ctx.moveTo(b2X, beakerY + 10);
        ctx.quadraticCurveTo(flaskX + flaskW - 20, beakerY + 20, flaskX + flaskW - 40, flaskY + 50);
        ctx.stroke();
      }

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 12px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`Target Concentration: ${cFinal}%`, width * 0.5, flaskY + flaskH + 24);
      ctx.fillStyle = "#ffffff";
      ctx.font = "10px monospace";
      ctx.fillText(`Combined Volume: ${vTotal} ${unit}`, width * 0.5, flaskY + flaskH + 38);

      // Top Mass Conservation Bar
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 160, 20, 320, 46, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 11px monospace";
      ctx.fillText("ACTIVE CHEMICAL SOLUTE CONSERVATION", width * 0.5, 36);
      ctx.fillStyle = "#94a3b8";
      ctx.font = "10px monospace";
      ctx.fillText(`${c1}%(${v1}${unit}) + ${c2}%(${v2}${unit}) = ${cFinal}%(${vTotal}${unit})`, width * 0.5, 52);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: AGE TIMELINE RELATIONSHIP
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "age_timeline") {
      const p = scene.visual_params;
      const person1 = p.person1 || "Father";
      const age1 = p.age1 || 40;
      const person2 = p.person2 || "Son";
      const age2 = p.age2 || 10;
      const diff = p.diff || 30;
      const offsetK = p.offset_k || 5;
      const multiplier = p.multiplier || 3;

      const trackY = height * 0.52;
      const startX = width * 0.16;
      const endX = width * 0.84;
      const trackW = endX - startX;

      // Draw Timeline Axis Ruler
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(startX, trackY);
      ctx.lineTo(endX, trackY);
      ctx.stroke();

      // Timeline Marks: Past, Present, Future
      const pastX = startX + trackW * 0.18;
      const presentX = startX + trackW * 0.45;
      const futureX = startX + trackW * 0.82;

      [
        { x: pastX, label: `Past (-${offsetK}y)` },
        { x: presentX, label: "Present (Today)" },
        { x: futureX, label: `Future (+${offsetK}y)` }
      ].forEach((m) => {
        ctx.fillStyle = "#94a3b8";
        ctx.beginPath();
        ctx.arc(m.x, trackY, 5, 0, Math.PI * 2);
        ctx.fill();

        ctx.font = "bold 10px monospace";
        ctx.textAlign = "center";
        ctx.fillText(m.label, m.x, trackY + 22);
      });

      // Age Horizontal Comparison Bars
      const barY1 = trackY - 80;
      const barY2 = trackY - 35;
      const maxAge = Math.max(age1 + offsetK, 60);
      const scaleBar = (trackW * 0.6) / maxAge;

      // Bar 1 (Person 1)
      const b1W = age1 * scaleBar;
      ctx.fillStyle = "rgba(56, 189, 248, 0.75)";
      ctx.fillRect(presentX - b1W / 2, barY1, b1W, 24);
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "left";
      ctx.fillText(`${person1}: ${age1} yrs`, presentX - b1W / 2 + 10, barY1 + 16);

      // Bar 2 (Person 2)
      const b2W = age2 * scaleBar;
      ctx.fillStyle = "rgba(168, 85, 247, 0.75)";
      ctx.fillRect(presentX - b1W / 2, barY2, b2W, 24);
      ctx.fillText(`${person2}: ${age2} yrs`, presentX - b1W / 2 + 10, barY2 + 16);

      // Invariance Dimension Caliper (Difference Gap Δ)
      const gapX1 = presentX - b1W / 2 + b2W;
      const gapX2 = presentX + b1W / 2;
      ctx.strokeStyle = "#4ade80";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(gapX1, barY2 + 12);
      ctx.lineTo(gapX2, barY2 + 12);
      ctx.stroke();

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 10px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`Δ = ${diff} yrs (Constant Age Gap)`, (gapX1 + gapX2) / 2, barY2 - 8);

      // Future Ratio Callout Box
      ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 180, trackY + 50, 360, 48, 8);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`IN ${offsetK} YEARS: ${person1} (${age1 + offsetK}) = ${multiplier} × ${person2} (${age2 + offsetK})`, width * 0.5, trackY + 70);
      ctx.fillStyle = "#4ade80";
      ctx.font = "10px monospace";
      ctx.fillText(`(${age2} + ${diff} + ${offsetK}) = ${multiplier}(${age2} + ${offsetK}) ➔ Confirmed!`, width * 0.5, trackY + 86);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: MOTION CONVERGENCE (Head-to-Head Opposite Direction)
    // ──────────────────────────────────────────────────────────────────────────
    else if (scene.visual_type === "motion_convergence") {
      const p = scene.visual_params;
      const actor1 = p.actor1 || "Vehicle A";
      const v1 = p.speed1 || 60;
      const actor2 = p.actor2 || "Vehicle B";
      const v2 = p.speed2 || 90;
      const totDist = p.total_distance || 300;
      const meetTime = p.meet_time || 2.0;
      const distUnit = p.distance_unit || "miles";
      const speedUnit = p.speed_unit || "mph";
      const timeUnit = p.time_unit || "hours";

      const trackY = height * 0.58;
      const startX = width * 0.12;
      const endX = width * 0.88;
      const trackLen = endX - startX;

      // Track Bed
      ctx.strokeStyle = "#475569";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(startX, trackY);
      ctx.lineTo(endX, trackY);
      ctx.stroke();

      // Progress along track
      const simH = Math.min(meetTime, (time / (totalDuration * 0.75)) * meetTime);
      const meetFraction = (v1 / (v1 + v2));
      const meetPx = startX + trackLen * meetFraction;

      const p1Fraction = (simH / meetTime) * meetFraction;
      const p2Fraction = (simH / meetTime) * (1 - meetFraction);

      const p1X = startX + trackLen * p1Fraction;
      const p2X = endX - trackLen * p2Fraction;

      // Traveled Distance Rails
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(startX, trackY);
      ctx.lineTo(p1X, trackY);
      ctx.stroke();

      ctx.strokeStyle = "#a855f7";
      ctx.beginPath();
      ctx.moveTo(endX, trackY);
      ctx.lineTo(p2X, trackY);
      ctx.stroke();

      // Vehicle 1 (moving right) — SVG dataset sprite
      const convSprite1 = getDatasetSprite(pickVehicleSpriteFile(actor1, pipelineResponse?.original_question || "", "car.svg"));
      if (convSprite1) {
        ctx.drawImage(convSprite1, p1X - 36, trackY - 40, 72, 42);
      } else {
        ctx.fillStyle = "#38bdf8";
        ctx.fillRect(p1X - 25, trackY - 26, 40, 20);
      }
      ctx.fillStyle = "#e0f2fe";
      ctx.font = "bold 9px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`${actor1.slice(0, 10)} ➔ ${v1} ${speedUnit}`, p1X, trackY - 46);

      // Vehicle 2 (moving left) — horizontally flipped SVG dataset sprite
      const convSprite2 = getDatasetSprite(pickVehicleSpriteFile(actor2, pipelineResponse?.original_question || "", "train.svg"));
      if (convSprite2) {
        ctx.save();
        ctx.translate(p2X, trackY - 19);
        ctx.scale(-1, 1);
        ctx.drawImage(convSprite2, -36, -21, 72, 42);
        ctx.restore();
      } else {
        ctx.fillStyle = "#a855f7";
        ctx.fillRect(p2X - 15, trackY - 26, 40, 20);
      }
      ctx.fillStyle = "#f3e8ff";
      ctx.fillText(`${actor2.slice(0, 10)} ⬅ ${v2} ${speedUnit}`, p2X, trackY - 46);

      // Meeting Marker Flag
      ctx.strokeStyle = "rgba(74, 222, 128, 0.4)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(meetPx, trackY, 12, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 10px monospace";
      ctx.fillText(`Meeting Point (${v1 * meetTime} ${distUnit})`, meetPx, trackY + 28);

      // Top Status Banner
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.strokeStyle = "#38bdf8";
      ctx.beginPath();
      ctx.roundRect(width * 0.5 - 160, 20, 320, 48, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.fillText(`OPPOSITE DIRECTION CONVERGENCE`, width * 0.5, 36);
      ctx.fillStyle = "#4ade80";
      ctx.font = "bold 10px monospace";
      ctx.fillText(`Total: ${totDist} ${distUnit}  |  Meeting Time: t = ${meetTime} ${timeUnit}`, width * 0.5, 52);
    }

    // ──────────────────────────────────────────────────────────────────────────
    // VISUAL RENDERER: UNIVERSAL MATHEMATICAL WHITEBOARD (FOR ANY WORD PROBLEM)
    // ──────────────────────────────────────────────────────────────────────────
    else {
      const boxX = width * 0.08;
      const boxY = height * 0.15;
      const boxW = width * 0.84;
      const boxH = height * 0.62;

      // 1. Grid Background (Cartesian Whiteboard Grid)
      ctx.save();
      ctx.fillStyle = "rgba(10, 15, 29, 0.95)";
      ctx.beginPath();
      ctx.roundRect(boxX, boxY, boxW, boxH, 16);
      ctx.fill();

      // Glowing Neon Cyan/Emerald Border
      ctx.strokeStyle = scene.scene_id === "conclusion" ? "#10b981" : "#38bdf8";
      ctx.lineWidth = 2;
      ctx.stroke();

      // Subtle Whiteboard Grid Lines
      ctx.strokeStyle = "rgba(56, 189, 248, 0.07)";
      ctx.lineWidth = 1;
      const gridSize = 24;
      for (let gx = boxX + gridSize; gx < boxX + boxW; gx += gridSize) {
        ctx.beginPath();
        ctx.moveTo(gx, boxY + 4);
        ctx.lineTo(gx, boxY + boxH - 4);
        ctx.stroke();
      }
      for (let gy = boxY + gridSize; gy < boxY + boxH; gy += gridSize) {
        ctx.beginPath();
        ctx.moveTo(boxX + 4, gy);
        ctx.lineTo(boxX + boxW - 4, gy);
        ctx.stroke();
      }

      // 2. Whiteboard Header Bar
      const classificationObj = pipelineResponse.classification as any;
      const catLabel = (classificationObj?.display_name || pipelineResponse.structured_model?.category || "MATHEMATICAL FORMULATION").toUpperCase();
      ctx.fillStyle = "rgba(56, 189, 248, 0.15)";
      ctx.beginPath();
      ctx.roundRect(boxX, boxY, boxW, 36, [16, 16, 0, 0]);
      ctx.fill();

      ctx.fillStyle = scene.scene_id === "conclusion" ? "#34d399" : "#38bdf8";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "left";
      ctx.fillText(`❖ ${catLabel}`, boxX + 16, boxY + 23);

      ctx.fillStyle = "#94a3b8";
      ctx.font = "italic 10px sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(scene.title || "Universal Modeling Engine", boxX + boxW - 16, boxY + 23);

      // 3. Dynamic Phase-Specific Content (with animated SVG dataset illustrations!)
      const genericIllusts = Array.isArray((scene.visual_params as any)?.illustrations)
        ? (scene.visual_params as any).illustrations
        : [];
      if (scene.scene_id === "situation") {
        // Draw animated dataset illustrations prominently across the top of the stage
        if (genericIllusts.length > 0) {
          const shown = genericIllusts.slice(0, 3);
          const iconBox = 56;
          const gap = 18;
          const totalW = shown.length * iconBox + (shown.length - 1) * gap;
          const startIX = width * 0.5 - totalW / 2;
          shown.forEach((asset: any, i: number) => {
            const img = asset?.svg_url ? getDatasetSprite(asset.svg_url) : null;
            const ix = startIX + i * (iconBox + gap);
            const iy = boxY + 46 + Math.sin(time * 2.5 + i * 1.1) * 3.5;
            ctx.fillStyle = "rgba(15, 23, 42, 0.78)";
            ctx.strokeStyle = asset?.accent_color || "#38bdf8";
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.roundRect(ix, iy, iconBox, iconBox, 12);
            ctx.fill();
            ctx.stroke();
            if (img) {
              ctx.drawImage(img, ix + 6, iy + 6, iconBox - 12, iconBox - 12);
            }
          });
        }
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 12px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("PROBLEM QUANTITIES & VARIABLE MAPPING", width * 0.5, boxY + (genericIllusts.length > 0 ? 120 : 68));

        const vars = pipelineResponse.structured_model?.variables || [];
        const pillW = Math.min(boxW * 0.44, 230);
        const pillH = 44;
        const startY = boxY + (genericIllusts.length > 0 ? 132 : 86);

        vars.slice(0, 6).forEach((v: any, idx: number) => {
          const col = idx % 2;
          const row = Math.floor(idx / 2);
          const px = col === 0 ? width * 0.5 - pillW - 10 : width * 0.5 + 10;
          const py = startY + row * (pillH + 8);

          const isTarget = v.is_target;
          ctx.fillStyle = isTarget ? "rgba(245, 158, 11, 0.16)" : "rgba(56, 189, 248, 0.12)";
          ctx.strokeStyle = isTarget ? "#f59e0b" : "rgba(56, 189, 248, 0.4)";
          ctx.lineWidth = isTarget ? 1.5 : 1;
          ctx.beginPath();
          ctx.roundRect(px, py, pillW, pillH, 8);
          ctx.fill();
          ctx.stroke();

          // Symbol
          ctx.fillStyle = isTarget ? "#fbbf24" : "#38bdf8";
          ctx.font = "bold 12px monospace";
          ctx.textAlign = "left";
          const symTxt = v.symbol || "x";
          ctx.fillText(symTxt, px + 10, py + 20);

          // Name
          ctx.fillStyle = "#e2e8f0";
          ctx.font = "10px sans-serif";
          const maxNameChars = Math.floor(pillW / 11);
          const nameTxt = (v.name || "Variable").length > maxNameChars ? (v.name || "Variable").slice(0, maxNameChars - 2) + ".." : (v.name || "Variable");
          ctx.fillText(nameTxt, px + 10, py + 36);

          // Value or Target badge
          ctx.textAlign = "right";
          if (isTarget) {
            ctx.fillStyle = "#fbbf24";
            ctx.font = "bold 10px monospace";
            ctx.fillText("[TO SOLVE]", px + pillW - 10, py + 26);
          } else {
            ctx.fillStyle = "#a5f3fc";
            ctx.font = "bold 11px monospace";
            ctx.fillText(`${v.value ?? ""} ${v.unit ?? ""}`, px + pillW - 10, py + 26);
          }
        });

      } else if (scene.scene_id === "model_setup") {
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 13px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("FORMULATING MATHEMATICAL CONSTRAINTS", width * 0.5, boxY + 68);

        const primaryEq = pipelineResponse.mathematical_model?.primary_equation || "System of Constraints";
        ctx.fillStyle = "#38bdf8";
        ctx.font = "bold 14px monospace";
        ctx.fillText(`Governing System: ${primaryEq}`, width * 0.5, boxY + 100);

      } else if (scene.scene_id === "solving") {
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 13px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("STEP-BY-STEP ALGEBRAIC RESOLUTION", width * 0.5, boxY + 65);

        const steps = pipelineResponse.explanation_steps || [];
        const cardW = boxW * 0.88;
        const cardH = 44;
        const startY = boxY + 84;

        steps.slice(0, 3).forEach((st: any, idx: number) => {
          const sy = startY + idx * (cardH + 10);
          ctx.fillStyle = "rgba(30, 41, 59, 0.8)";
          ctx.strokeStyle = idx === 1 ? "#6366f1" : "rgba(255, 255, 255, 0.15)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.roundRect((width - cardW) / 2, sy, cardW, cardH, 8);
          ctx.fill();
          ctx.stroke();

          // Step index badge
          ctx.fillStyle = "#6366f1";
          ctx.beginPath();
          ctx.arc((width - cardW) / 2 + 20, sy + cardH * 0.5, 10, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = "#ffffff";
          ctx.font = "bold 10px monospace";
          ctx.textAlign = "center";
          ctx.fillText(`${idx + 1}`, (width - cardW) / 2 + 20, sy + cardH * 0.5 + 4);

          // Step Title & Rule
          ctx.fillStyle = "#38bdf8";
          ctx.font = "bold 11px monospace";
          ctx.textAlign = "left";
          const maxTitleChars = Math.floor(cardW / 12);
          const tText = (st.title || st.rule || "Algebraic Transformation").slice(0, maxTitleChars);
          ctx.fillText(tText, (width - cardW) / 2 + 40, sy + cardH * 0.42);

          // Step Explanation / LaTeX
          ctx.fillStyle = "#cbd5e1";
          ctx.font = "10px sans-serif";
          const explText = (st.explanation || st.latex || "").slice(0, Math.floor(cardW / 8));
          ctx.fillText(explText, (width - cardW) / 2 + 40, sy + cardH * 0.78);
        });

      } else {
        const pulse = Math.sin(Date.now() / 250) * 4;

        ctx.fillStyle = "rgba(16, 185, 129, 0.18)";
        ctx.strokeStyle = "#10b981";
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(width * 0.5, boxY + 75, 26 + pulse, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = "#10b981";
        ctx.font = "bold 22px monospace";
        ctx.textAlign = "center";
        ctx.fillText("✓", width * 0.5, boxY + 83);

        ctx.fillStyle = "#34d399";
        ctx.font = "bold 13px monospace";
        ctx.fillText("VERIFIED SOLUTION", width * 0.5, boxY + 120);

        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 14px sans-serif";
        const maxAns = Math.floor(boxW / 10);
        const ansTxt = pipelineResponse.final_answer.length > maxAns ? pipelineResponse.final_answer.slice(0, maxAns - 3) + "..." : pipelineResponse.final_answer;
        ctx.fillText(ansTxt, width * 0.5, boxY + 148);

        ctx.fillStyle = "#94a3b8";
        ctx.font = "italic 11px sans-serif";
        const maxConc = Math.floor(boxW / 7);
        const concTxt = (pipelineResponse.real_world_conclusion || "").length > maxConc ? (pipelineResponse.real_world_conclusion || "").slice(0, maxConc - 3) + "..." : (pipelineResponse.real_world_conclusion || "");
        ctx.fillText(concTxt, width * 0.5, boxY + 172);
      }

      ctx.restore();
    }

    // ──────────────────────────────────────────────────────────────────────────
    // SPECIAL ON-CANVAS EQUATION BUILDER OVERLAY FOR SCENE 2 (MODEL SETUP)
    // ──────────────────────────────────────────────────────────────────────────
    if (scene.scene_id === "model_setup" && (scene.equation_building_steps?.length || videoScript.equation_building_steps?.length)) {
      const eqSteps = (scene.equation_building_steps?.length ? scene.equation_building_steps : videoScript.equation_building_steps) || [];
      const cardW = Math.min(width * 0.88, 580);
      const cardH = Math.min(height * 0.56, 230);
      const cardX = (width - cardW) / 2;
      const cardY = height * 0.17;

      ctx.save();
      // Frosted Glassmorphism Card
      ctx.fillStyle = "rgba(10, 16, 32, 0.92)";
      ctx.strokeStyle = "#6366f1";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.roundRect(cardX, cardY, cardW, cardH, 16);
      ctx.fill();
      ctx.stroke();

      // Card Header
      ctx.fillStyle = "rgba(99, 102, 241, 0.25)";
      ctx.beginPath();
      ctx.roundRect(cardX, cardY, cardW, 36, [16, 16, 0, 0]);
      ctx.fill();

      ctx.fillStyle = "#818cf8";
      ctx.font = "bold 11px monospace";
      ctx.textAlign = "left";
      ctx.fillText("TRANSLATING QUESTION TEXT ➔ FORMAL EQUATION", cardX + 16, cardY + 23);

      // Render clause-by-clause steps
      const itemH = (cardH - 44) / Math.max(1, Math.min(3, eqSteps.length));
      eqSteps.slice(0, 3).forEach((st, idx) => {
        const iy = cardY + 44 + idx * itemH;

        // Step bullet
        ctx.fillStyle = "#6366f1";
        ctx.beginPath();
        ctx.arc(cardX + 24, iy + itemH * 0.45, 9, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 9px monospace";
        ctx.textAlign = "center";
        ctx.fillText(`${idx + 1}`, cardX + 24, iy + itemH * 0.45 + 3);

        // Phrase in quotes
        ctx.fillStyle = "#facc15";
        ctx.font = "italic 11px sans-serif";
        ctx.textAlign = "left";
        const maxChar = Math.floor(cardW / 14);
        const phraseTxt = st.source_phrase.length > maxChar ? st.source_phrase.slice(0, maxChar - 3) + "..." : st.source_phrase;
        ctx.fillText(`"${phraseTxt}"`, cardX + 42, iy + itemH * 0.35);

        // Concept & Math Translation
        ctx.fillStyle = "#38bdf8";
        ctx.font = "bold 11px monospace";
        ctx.fillText(`➔  ${st.concept} :  ${st.math_translation}`, cardX + 42, iy + itemH * 0.72);
      });
      ctx.restore();
    }

    // Top Right Phase Watermark Badge
    ctx.fillStyle = "rgba(15, 23, 42, 0.7)";

    ctx.strokeStyle = "rgba(255, 255, 255, 0.1)";
    ctx.beginPath();
    ctx.roundRect(width - 230, 16, 215, 28, 6);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#a5b4fc";
    ctx.font = "bold 10px monospace";
    ctx.textAlign = "left";
    ctx.fillText(scene.phase_label, width - 220, 34);

    // Dataset Illustration Badge (bottom-right floating vector icon animated gently with sine bob)
    const sceneIllusts = (scene.visual_params as any)?.illustrations;
    if (Array.isArray(sceneIllusts) && sceneIllusts.length > 0) {
      const primaryAsset = sceneIllusts[0];
      const img = primaryAsset?.svg_url ? illustrationImgCacheRef.current[primaryAsset.svg_url] : null;
      if (img && img.complete && img.naturalWidth > 0) {
        const iconSize = scene.visual_type === "generic" ? 62 : 48;
        const bobY = Math.sin(time * 2.6) * 3.5;
        const bx = width - iconSize - 24;
        const by = height - iconSize - 76 + bobY;
        ctx.save();
        ctx.fillStyle = "rgba(15, 23, 42, 0.82)";
        ctx.strokeStyle = primaryAsset.accent_color || "#38bdf8";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.roundRect(bx - 8, by - 8, iconSize + 16, iconSize + 16, 14);
        ctx.fill();
        ctx.stroke();
        ctx.drawImage(img, bx, by, iconSize, iconSize);
        ctx.restore();
      }
    }

    // ──────────────────────────────────────────────────────────────────────────
    // ON-CANVAS SUBTITLES / CAPTIONS BANNER (Burned into Canvas & Video Exports)
    // ──────────────────────────────────────────────────────────────────────────
    if (showSubtitlesRef.current || isRecordingRef.current) {
      let subText = "";
      if (scene.subtitles && scene.subtitles.length > 0) {
        const match = scene.subtitles.find(s => time >= s.start_sec && time <= s.end_sec);
        subText = match ? match.text : scene.narration;
      } else {
        subText = scene.narration || "";
      }

      if (subText && subText.trim()) {
        ctx.save();
        const maxTextWidth = Math.min(width * 0.82, 700);
        ctx.font = "bold 13px system-ui, -apple-system, sans-serif";
        const words = subText.split(" ");
        const lines: string[] = [];
        let curLine = "";
        for (const w of words) {
          const test = curLine ? `${curLine} ${w}` : w;
          if (ctx.measureText(test).width <= maxTextWidth) {
            curLine = test;
          } else {
            if (curLine) lines.push(curLine);
            curLine = w;
          }
        }
        if (curLine) lines.push(curLine);
        const displayLines = lines.slice(0, 2);
        const lineH = 19;
        const bannerH = displayLines.length * lineH + 16;
        const bannerW = Math.max(...displayLines.map(l => ctx.measureText(l).width), 160) + 48;
        const bannerX = (width - bannerW) / 2;
        const bannerY = height - bannerH - 20;

        // Backdrop rounded pill with soft cyan border
        const bgGrad = ctx.createLinearGradient(bannerX, bannerY, bannerX, bannerY + bannerH);
        bgGrad.addColorStop(0, "rgba(8, 14, 28, 0.90)");
        bgGrad.addColorStop(1, "rgba(15, 23, 42, 0.95)");
        ctx.fillStyle = bgGrad;
        ctx.strokeStyle = "rgba(56, 189, 248, 0.4)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.roundRect(bannerX, bannerY, bannerW, bannerH, 12);
        ctx.fill();
        ctx.stroke();

        // Subtitle badge
        ctx.fillStyle = "#38bdf8";
        ctx.font = "bold 9px monospace";
        ctx.textAlign = "left";
        ctx.fillText("CC", bannerX + 12, bannerY + 12);

        // Subtitle text lines
        ctx.fillStyle = "#ffffff";
        ctx.font = "bold 13px system-ui, -apple-system, sans-serif";
        ctx.textAlign = "center";
        displayLines.forEach((ln, li) => {
          ctx.fillText(ln, width / 2, bannerY + 18 + li * lineH);
        });

        ctx.restore();
      }
    }

  }, [videoScript, totalDuration, pipelineResponse, getDatasetSprite]);

  // Main 60FPS Animation Loop
  useEffect(() => {
    let animId: number;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const loop = (timestamp: number) => {
      if (lastTimestampRef.current !== null && isPlayingRef.current) {
        const delta = (timestamp - lastTimestampRef.current) / 1000.0;
        const newTime = currentTimeRef.current + delta * playbackSpeedRef.current;
        if (newTime >= totalDuration) {
          currentTimeRef.current = totalDuration;
          setCurrentTime(totalDuration);
          setIsPlaying(false);
          stopSpeech();
        } else {
          currentTimeRef.current = newTime;
          setCurrentTime(newTime);
        }
      }
      lastTimestampRef.current = timestamp;

      // Handle Device Pixel Ratio for High-DPI screens
      const dpr = window.devicePixelRatio || 1;
      const displayWidth = canvas.clientWidth;
      const displayHeight = canvas.clientHeight;
      if (displayWidth > 0 && displayHeight > 0 && (canvas.width !== displayWidth * dpr || canvas.height !== displayHeight * dpr)) {
        canvas.width = displayWidth * dpr;
        canvas.height = displayHeight * dpr;
      }

      if (displayWidth > 0 && displayHeight > 0) {
        ctx.save();
        ctx.scale(dpr, dpr);
        renderFrame(ctx, displayWidth, displayHeight, currentTimeRef.current);
        ctx.restore();
      }

      animId = requestAnimationFrame(loop);
    };

    animId = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(animId);
    };
  }, [totalDuration, renderFrame, stopSpeech]);

  // Handle Video Recording & Export with Voice Audio and Burned-in Captions (MediaRecorder)
  const handleExportWebm = async () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    setIsRecording(true);
    setRecordingProgress(0);

    let audioEl: HTMLAudioElement | null = null;
    let audioCtx: AudioContext | null = null;
    let combinedStream: MediaStream = canvas.captureStream(60);

    try {
      // Fetch server neural voiceover audio track
      const audioRes = await fetch("/api/word-problem/video/audio", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: videoScript.title,
          scenes: videoScript.scenes
        })
      });

      if (audioRes.ok) {
        const audioData = await audioRes.json();
        if (audioData.audio_url) {
          audioEl = new Audio(audioData.audio_url);
          audioEl.crossOrigin = "anonymous";
          audioCtx = new (window.AudioContext || (window as any).webkitAudioContext)();
          const source = audioCtx.createMediaElementSource(audioEl);
          const dest = audioCtx.createMediaStreamDestination();
          source.connect(dest);
          if (!isMuted) {
            source.connect(audioCtx.destination);
          }
          const audioTracks = dest.stream.getAudioTracks();
          if (audioTracks.length > 0) {
            combinedStream = new MediaStream([
              ...combinedStream.getVideoTracks(),
              audioTracks[0]
            ]);
          }
        }
      }
    } catch (e) {
      console.warn("Could not load backend neural voiceover track:", e);
    }

    seekTo(0);
    setIsPlaying(true);

    try {
      const mimeType = MediaRecorder.isTypeSupported("video/webm; codecs=vp9,opus")
        ? "video/webm; codecs=vp9,opus"
        : (MediaRecorder.isTypeSupported("video/webm; codecs=vp8,opus")
          ? "video/webm; codecs=vp8,opus"
          : "video/webm");

      const recorder = new MediaRecorder(combinedStream, { mimeType });
      mediaRecorderRef.current = recorder;
      recordedChunksRef.current = [];

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          recordedChunksRef.current.push(e.data);
        }
      };

      recorder.onstop = () => {
        const blob = new Blob(recordedChunksRef.current, { type: mimeType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${videoScript.title.replace(/[^a-zA-Z0-9_-]/g, "_")}_60fps.webm`;
        a.click();
        URL.revokeObjectURL(url);
        setIsRecording(false);
        if (audioEl) {
          audioEl.pause();
          audioEl = null;
        }
        if (audioCtx) {
          audioCtx.close().catch(() => { });
          audioCtx = null;
        }
      };

      recorder.start();
      if (audioEl) {
        audioEl.currentTime = 0;
        audioEl.play().catch(() => { });
      } else {
        speakCurrentScene(videoScript.scenes[0]);
      }

      // Monitor recording progress
      const checkInterval = setInterval(() => {
        if (currentTimeRef.current >= totalDuration - 0.2) {
          clearInterval(checkInterval);
          if (recorder.state === "recording") {
            recorder.stop();
          }
          setIsPlaying(false);
          stopSpeech();
        } else {
          setRecordingProgress(Math.round((currentTimeRef.current / totalDuration) * 100));
        }
      }, 200);

    } catch (err) {
      console.error("Recording error:", err);
      setIsRecording(false);
      if (audioEl) audioEl.pause();
      if (audioCtx) audioCtx.close().catch(() => { });
    }
  };

  // Handle High-Production Studio MP4 Export (Manim with LaTeX math, neural voiceover, and captions)
  const handleExportStudioManim = async () => {
    const qualityLabel = manimQuality === "low" ? "480p15" : manimQuality === "medium" ? "720p30" : "1080p";
    setIsManimRendering(true);
    setManimStatusMsg(`Compiling ${qualityLabel} Video with Neural Voiceover & LaTeX...`);
    try {
      const res = await fetch("/api/word-problem/video/render-manim", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: videoScript.title,
          scenes: videoScript.scenes,
          quality: manimQuality
        })
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Server failed to render Studio Manim video.");
      }

      const data = await res.json();
      setManimVideoUrl(data.video_url);
      setIsPlaying(false);
      stopSpeech();
      setManimStatusMsg("Studio MP4 Ready! Downloading & Playing Inline...");

      const vRes = await fetch(data.video_url);
      const blob = await vRes.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${videoScript.title.replace(/[^a-zA-Z0-9_-]/g, "_")}_studio_${qualityLabel}.mp4`;
      a.click();
      URL.revokeObjectURL(url);
      setManimStatusMsg("Studio MP4 Ready!");
      setTimeout(() => setManimStatusMsg(""), 4000);
    } catch (err: any) {
      console.error("Manim studio export error:", err);
      setManimStatusMsg(err.message || "Failed to render Studio MP4.");
      setTimeout(() => setManimStatusMsg(""), 5000);
    } finally {
      setIsManimRendering(false);
    }
  };

  // Format mm:ss
  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  return (
    <div
      ref={containerRef}
      className="w-full rounded-3xl border border-white/10 bg-[#070b14] overflow-hidden shadow-2xl relative select-none flex flex-col group transition-all"
    >
      {/* Top Video Header */}
      <div className="px-5 py-3.5 border-b border-white/10 bg-black/40 backdrop-blur-md flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center text-indigo-400">
            <Film className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold font-mono text-white tracking-wide">
                {videoScript.title}
              </h2>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                60 FPS Video Studio
              </span>
            </div>
            <p className="text-[11px] text-slate-400 font-sans">
              Dynamic physical scenario simulation and step-by-step mathematical proof
            </p>
          </div>
        </div>

        {/* Quick Chapter Tabs */}
        <div className="hidden md:flex items-center gap-1.5">
          {videoScript.scenes.map((sc, idx) => (
            <button
              key={sc.scene_id}
              onClick={() => seekTo(sc.start_time_sec)}
              className={`px-3 py-1 rounded-xl text-xs font-mono font-medium transition-all cursor-pointer flex items-center gap-1.5 ${currentScene.scene_id === sc.scene_id
                  ? "bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 border border-indigo-400/40"
                  : "bg-white/5 hover:bg-white/10 text-slate-300 border border-white/5"
                }`}
            >
              <span>{idx + 1}.</span>
              <span>{sc.scene_id === "situation" ? "Situation" : sc.scene_id === "model_setup" ? "Equation" : sc.scene_id === "solving" ? "Solving" : "Conclusion"}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Main Video Viewport (Studio MP4 Player OR Live 60FPS Canvas + Floating Math Overlay) */}
      <div className="relative w-full aspect-video min-h-[360px] sm:min-h-[460px] bg-black flex items-center justify-center overflow-hidden">
        {manimVideoUrl ? (
          <div className="relative w-full h-full flex items-center justify-center bg-black">
            <video
              key={manimVideoUrl}
              src={manimVideoUrl}
              controls
              autoPlay
              className="w-full h-full object-contain"
            />
            <button
              onClick={() => setManimVideoUrl(null)}
              className="absolute top-4 right-4 z-30 px-3 py-1.5 rounded-xl bg-black/80 hover:bg-indigo-600 text-white border border-white/20 text-xs font-mono font-bold transition-all cursor-pointer shadow-lg"
            >
              Back to Live 60FPS Canvas
            </button>
          </div>
        ) : (
          <>
            <canvas
              ref={canvasRef}
              className="w-full h-full block cursor-pointer"
              onClick={togglePlay}
            />

            {/* Large Play Overlay on Pause */}
            {!isPlaying && (
              <button
                onClick={togglePlay}
                className="absolute inset-0 m-auto w-20 h-20 rounded-full bg-indigo-600/90 hover:bg-indigo-500 text-white flex items-center justify-center shadow-2xl shadow-indigo-500/50 backdrop-blur-sm transition-all transform hover:scale-110 cursor-pointer border border-indigo-400/40 z-20"
              >
                <Play className="w-9 h-9 fill-white ml-1" />
              </button>
            )}

            {/* Floating Mathematical HUD Overlay (Upper Left) */}
            {currentScene.latex_callout && (
              <div className="absolute top-4 left-4 z-10 max-w-sm p-3.5 rounded-2xl bg-black/75 border border-indigo-500/30 backdrop-blur-md shadow-2xl animate-fade-in space-y-1.5 pointer-events-none">
                <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold uppercase tracking-wider text-indigo-400">
                  <Sparkles className="w-3 h-3 text-amber-400" />
                  <span>Governing Mathematical Model</span>
                </div>
                <div className="font-mono text-cyan-200 text-sm overflow-x-auto">
                  <KatexMath math={currentScene.latex_callout} block={false} />
                </div>
              </div>
            )}

            {/* Floating Step Details Card in Scene 3 (Solving) */}
            {currentScene.scene_id === "solving" && currentScene.step_details && (
              <div className="absolute top-4 right-4 z-10 max-w-xs p-3.5 rounded-2xl bg-black/80 border border-emerald-500/30 backdrop-blur-md shadow-2xl space-y-2 pointer-events-none hidden sm:block">
                <span className="text-[10px] font-mono font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  Algebraic Derivation
                </span>
                <div className="space-y-1.5">
                  {currentScene.step_details.slice(0, 3).map((st, i) => (
                    <div key={i} className="text-[11px] font-mono p-1.5 rounded-lg bg-white/5 border border-white/5">
                      <div className="text-cyan-300">
                        <KatexMath math={st.latex} block={false} />
                      </div>
                      <span className="text-[9px] text-slate-400 block">{st.rule}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}

        {/* Studio Export Notification Toast */}
        {manimStatusMsg && (
          <div className="absolute top-6 left-1/2 -translate-x-1/2 z-30 px-5 py-2.5 rounded-2xl bg-indigo-950/95 border border-indigo-400/50 text-indigo-100 text-xs font-mono shadow-2xl backdrop-blur-md flex items-center gap-2.5 animate-fade-in pointer-events-none">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-400 animate-ping" />
            <span className="font-semibold">{manimStatusMsg}</span>
          </div>
        )}
      </div>

      {/* Video Scrubber & Playback Controls Bar */}
      <div className="px-5 py-3.5 bg-black/60 border-t border-white/10 backdrop-blur-md space-y-2.5">
        {/* Timeline Scrubber Bar with Chapter Notches */}
        <div className="relative group/scrubber cursor-pointer py-1.5">
          <div className="w-full h-1.5 bg-white/20 rounded-full overflow-hidden relative">
            {/* Played progress */}
            <div
              className="h-full bg-gradient-to-r from-blue-500 via-indigo-500 to-cyan-400 rounded-full"
              style={{ width: `${(currentTime / totalDuration) * 100}%` }}
            />
          </div>

          {/* Chapter Notch Pins */}
          {videoScript.scenes.map((sc, i) => (
            <div
              key={i}
              title={sc.title}
              onClick={(e) => {
                e.stopPropagation();
                seekTo(sc.start_time_sec);
              }}
              className="absolute top-1 w-1.5 h-2.5 bg-white/60 hover:bg-amber-400 rounded-full transition-all"
              style={{ left: `${(sc.start_time_sec / totalDuration) * 100}%` }}
            />
          ))}

          {/* Interactive Range Input */}
          <input
            type="range"
            min={0}
            max={totalDuration}
            step={0.05}
            value={currentTime}
            onChange={(e) => seekTo(parseFloat(e.target.value))}
            className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
          />
        </div>

        {/* Controls Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-4 text-xs font-mono">
          {/* Left: Playback Controls */}
          <div className="flex items-center gap-2">
            <button
              onClick={togglePlay}
              className="p-2 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-all cursor-pointer"
              title={isPlaying ? "Pause (Space)" : "Play (Space)"}
            >
              {isPlaying ? <Pause className="w-4 h-4 fill-white" /> : <Play className="w-4 h-4 fill-white" />}
            </button>

            <button
              onClick={() => handleSkip(-5)}
              className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-white/80 transition-all cursor-pointer"
              title="Rewind 5 seconds"
            >
              <Rewind className="w-4 h-4" />
            </button>

            <button
              onClick={() => handleSkip(5)}
              className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-white/80 transition-all cursor-pointer"
              title="Forward 5 seconds"
            >
              <FastForward className="w-4 h-4" />
            </button>

            <button
              onClick={() => seekTo(0)}
              className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-white/80 transition-all cursor-pointer"
              title="Restart Video"
            >
              <RotateCcw className="w-4 h-4" />
            </button>

            {/* Time Indicator */}
            <div className="text-slate-300 font-mono text-[11px] ml-2">
              <span className="text-white font-bold">{formatTime(currentTime)}</span>
              <span className="opacity-50"> / {formatTime(totalDuration)}</span>
            </div>
          </div>

          {/* Right: Audio, Speed, Subtitles, Export, Fullscreen */}
          <div className="flex items-center gap-2">
            {/* Speed Selector */}
            <select
              value={playbackSpeed}
              onChange={(e) => setPlaybackSpeed(parseFloat(e.target.value))}
              className="bg-white/10 text-white px-2 py-1 rounded-lg text-[11px] font-mono border border-white/10 focus:outline-none cursor-pointer"
            >
              <option value="0.5" className="bg-slate-900">0.5x</option>
              <option value="1.0" className="bg-slate-900">1.0x</option>
              <option value="1.25" className="bg-slate-900">1.25x</option>
              <option value="1.5" className="bg-slate-900">1.5x</option>
              <option value="2.0" className="bg-slate-900">2.0x</option>
            </select>

            {/* Audio Voice Narration Toggle */}
            <button
              onClick={() => {
                setIsMuted(!isMuted);
                if (!isMuted) stopSpeech();
                else speakCurrentScene(currentScene);
              }}
              className={`p-2 rounded-xl transition-all cursor-pointer ${isMuted ? "bg-red-500/20 text-red-400 border border-red-500/30" : "bg-white/10 hover:bg-white/20 text-white"
                }`}
              title={isMuted ? "Unmute Voice Narration" : "Mute Voice Narration"}
            >
              {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
            </button>

            {/* Subtitles CC Toggle */}
            <button
              onClick={() => setShowSubtitles(!showSubtitles)}
              className={`p-2 rounded-xl transition-all cursor-pointer ${showSubtitles ? "bg-indigo-600 text-white" : "bg-white/10 text-slate-400"
                }`}
              title="Toggle Subtitles / Captions"
            >
              <Subtitles className="w-4 h-4" />
            </button>

            {/* Export WebM Video Button */}
            <button
              onClick={handleExportWebm}
              disabled={isRecording || isManimRendering}
              className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-[11px] font-mono flex items-center gap-1.5 shadow-lg transition-all cursor-pointer disabled:opacity-50"
              title="Export 60FPS Video File with Voice & Captions (.webm)"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{isRecording ? `Recording (${recordingProgress}%)` : "Export WebM"}</span>
            </button>

            {/* Export Studio MP4 Quality + Button (LaTeX & Neural Voice) */}
            <div className="flex items-center gap-1.5">
              <select
                value={manimQuality}
                onChange={(e) => setManimQuality(e.target.value as "low" | "medium" | "high")}
                disabled={isManimRendering || isRecording}
                aria-label="Studio MP4 Quality"
                title="Choose MP4 resolution (480p is fastest, 720p balanced, 1080p HD)"
                className="px-2 py-1.5 rounded-xl bg-white/10 hover:bg-white/15 text-slate-200 border border-white/15 text-[11px] font-mono cursor-pointer disabled:opacity-50 outline-none"
              >
                <option value="low" className="bg-slate-900">480p (Fast)</option>
                <option value="medium" className="bg-slate-900">720p</option>
                <option value="high" className="bg-slate-900">1080p (HD)</option>
              </select>
              <button
                onClick={handleExportStudioManim}
                disabled={isManimRendering || isRecording}
                className="px-3 py-1.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-bold text-[11px] font-mono flex items-center gap-1.5 shadow-lg transition-all cursor-pointer disabled:opacity-50"
                title="Export Studio MP4 with LaTeX & Neural Voiceover"
              >
                {isManimRendering ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-300" />
                ) : (
                  <Sparkles className="w-3.5 h-3.5 text-amber-300" />
                )}
                <span>{isManimRendering ? "Rendering MP4..." : "Export Studio MP4"}</span>
              </button>
            </div>

            {/* Fullscreen Button */}
            <button
              onClick={toggleFullscreen}
              className="p-2 rounded-xl bg-white/10 hover:bg-white/20 text-white transition-all cursor-pointer"
              title="Toggle Fullscreen"
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>

      {/* Interactive Sentence-by-Sentence Equation Translation Section */}
      {videoScript.equation_building_steps && videoScript.equation_building_steps.length > 0 && (
        <div className="p-5 sm:p-6 bg-[#090d18] border-t border-white/10 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/10 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-xl bg-indigo-500/20 text-indigo-400 border border-indigo-400/30 flex items-center justify-center">
                <FileText className="w-4 h-4" />
              </div>
              <div>
                <h3 className="text-xs sm:text-sm font-bold font-mono text-white tracking-wide uppercase flex flex-wrap items-center gap-2">
                  <span>How from the Question We Build the Equation</span>
                  <span className="px-2 py-0.2 rounded-full text-[9px] bg-indigo-500/20 text-indigo-300 font-mono border border-indigo-400/30">
                    Direct English ➔ Math Translation
                  </span>
                </h3>
                <p className="text-[11px] text-slate-400 font-sans">
                  Tracing how every clause in the problem directly transforms into formal algebraic terms
                </p>
              </div>
            </div>

            <button
              onClick={() => {
                const setupScene = videoScript.scenes.find(s => s.scene_id === "model_setup");
                if (setupScene) {
                  seekTo(setupScene.start_time_sec);
                  if (!isPlaying) togglePlay();
                }
              }}
              className="px-3 py-1.5 rounded-xl bg-indigo-600/30 hover:bg-indigo-600/50 border border-indigo-500/40 text-indigo-200 text-xs font-mono font-bold flex items-center gap-1.5 transition-all cursor-pointer self-start sm:self-auto"
            >
              <span>Watch Formulation Phase</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
            {videoScript.equation_building_steps.map((st, idx) => (
              <div
                key={idx}
                className="p-4 rounded-2xl bg-white/5 border border-white/10 space-y-2.5 hover:border-indigo-400/40 transition-all text-xs flex flex-col justify-between"
              >
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                      Step {idx + 1}
                    </span>
                    <span className="text-[10px] font-mono text-cyan-300 font-semibold">
                      {st.concept}
                    </span>
                  </div>

                  <div className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-200 font-serif italic text-[11px] leading-relaxed">
                    "{st.source_phrase}"
                  </div>

                  <div className="p-2 rounded-xl bg-black/60 border border-white/5 font-mono text-cyan-200 text-xs overflow-x-auto">
                    <KatexMath math={st.latex} block={false} />
                  </div>

                  <p className="text-[11px] text-slate-300 font-sans leading-relaxed">
                    {st.explanation}
                  </p>
                </div>

                <div className="pt-2 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-400">
                  <span>Translation:</span>
                  <span className="text-white font-bold">{st.math_translation}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

