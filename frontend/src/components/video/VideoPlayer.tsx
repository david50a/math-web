import React, { useEffect, useRef, useState } from "react";
import {
  Download,
  HelpCircle,
  Maximize2,
  Pause,
  Play,
  Subtitles,
  Volume2,
  VolumeX,
} from "lucide-react";
import type { VideoFormat, VideoSceneSummary } from "./types";

interface VideoPlayerProps {
  videoBlobUrl: string | null;
  vttBlobUrl?: string | null;
  format: VideoFormat;
  language: "en" | "he";
  scenes: VideoSceneSummary[];
  currentTime: number;
  onTimeUpdate: (sec: number) => void;
  seekTargetSec?: number | null;
  onAskCurrentScene?: (scene: VideoSceneSummary) => void;
}

const SPEEDS = [0.75, 1, 1.25, 1.5, 2];

function formatTime(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}

export const VideoPlayer: React.FC<VideoPlayerProps> = ({
  videoBlobUrl,
  vttBlobUrl,
  format,
  language,
  scenes,
  currentTime,
  onTimeUpdate,
  seekTargetSec,
  onAskCurrentScene,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [duration, setDuration] = useState(0);
  const [isMuted, setIsMuted] = useState(false);
  const [playbackRate, setPlaybackRate] = useState(1);
  const [showCaptions, setShowCaptions] = useState(true);

  useEffect(() => {
    if (seekTargetSec !== null && seekTargetSec !== undefined && videoRef.current) {
      videoRef.current.currentTime = Math.max(0, seekTargetSec);
      onTimeUpdate(seekTargetSec);
    }
  }, [seekTargetSec]);

  useEffect(() => {
    const vid = videoRef.current;
    if (!vid || !vid.textTracks || vid.textTracks.length === 0) return;
    vid.textTracks[0].mode = showCaptions ? "showing" : "hidden";
  }, [showCaptions, vttBlobUrl]);

  const activeScene = React.useMemo(() => {
    if (!scenes.length) return null;
    for (let i = scenes.length - 1; i >= 0; i--) {
      if (currentTime >= scenes[i].start_time_sec - 0.08) {
        return scenes[i];
      }
    }
    return scenes[0];
  }, [scenes, currentTime]);

  const togglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.paused) {
      vid.play().catch(() => {});
    } else {
      vid.pause();
    }
  };

  const cycleSpeed = () => {
    const idx = SPEEDS.indexOf(playbackRate);
    const next = SPEEDS[(idx + 1) % SPEEDS.length];
    setPlaybackRate(next);
    if (videoRef.current) videoRef.current.playbackRate = next;
  };

  const handleFullscreen = () => {
    videoRef.current?.requestFullscreen?.().catch(() => {});
  };

  const isVertical = format === "vertical";

  return (
    <div className="rounded-2xl overflow-hidden border border-white/15 bg-[#070B12] shadow-2xl">
      <div
        className={`relative bg-black flex items-center justify-center ${
          isVertical ? "max-h-[620px] aspect-[9/16] mx-auto" : "aspect-video w-full"
        }`}
      >
        {videoBlobUrl ? (
          <video
            ref={videoRef}
            src={videoBlobUrl}
            playsInline
            muted={isMuted}
            onClick={togglePlay}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
            onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
            onTimeUpdate={(e) => onTimeUpdate(e.currentTarget.currentTime)}
            className="w-full h-full object-contain cursor-pointer"
          >
            {vttBlobUrl && (
              <track
                kind="subtitles"
                src={vttBlobUrl}
                srcLang={language}
                label={language === "he" ? "עברית" : "English"}
                default={showCaptions}
              />
            )}
          </video>
        ) : (
          <div className="text-xs font-mono text-white/50 p-10 text-center">
            Loading authenticated video stream...
          </div>
        )}

        {/* Contextual "Ask about this step" floating pill */}
        {activeScene && onAskCurrentScene && (
          <button
            type="button"
            onClick={() => {
              videoRef.current?.pause();
              onAskCurrentScene(activeScene);
            }}
            className="absolute top-3 right-3 px-3 py-1.5 rounded-full bg-slate-950/85 hover:bg-sky-500 hover:text-slate-950 text-sky-300 border border-sky-400/50 text-xs font-semibold flex items-center gap-1.5 backdrop-blur-md transition-all cursor-pointer shadow-lg"
          >
            <HelpCircle className="w-3.5 h-3.5" />
            Why did we do this?
          </button>
        )}
      </div>

      {/* Custom Seek Bar with Scene Markers */}
      <div className="px-4 pt-3 pb-3 bg-[#0B111C] border-t border-white/10 space-y-2.5">
        <div className="relative flex items-center">
          <input
            type="range"
            min={0}
            max={Math.max(duration, 0.1)}
            step={0.05}
            value={Math.min(currentTime, duration || 0.1)}
            onChange={(e) => {
              const val = parseFloat(e.target.value);
              if (videoRef.current) videoRef.current.currentTime = val;
              onTimeUpdate(val);
            }}
            className="w-full accent-sky-400 cursor-pointer h-1.5"
          />
          {/* Scene boundary tick markers */}
          {duration > 0 &&
            scenes.map((sc) => (
              <div
                key={sc.scene_id}
                title={`${sc.order}. ${sc.title}`}
                style={{ left: `${Math.min(99, (sc.start_time_sec / duration) * 100)}%` }}
                className="pointer-events-none absolute top-1/2 -translate-y-1/2 w-1 h-3 rounded-full bg-amber-300/75"
              />
            ))}
        </div>

        {/* Transport Controls */}
        <div className="flex items-center justify-between gap-2 text-xs text-white/85">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={togglePlay}
              className="p-2 rounded-lg bg-sky-500/20 hover:bg-sky-500/30 text-sky-300 cursor-pointer"
              aria-label={isPlaying ? "Pause" : "Play"}
            >
              {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
            </button>

            <button
              type="button"
              onClick={() => setIsMuted(!isMuted)}
              className="p-2 rounded-lg hover:bg-white/10 cursor-pointer"
              aria-label="Mute"
            >
              {isMuted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4" />}
            </button>

            <span className="font-mono text-[11px] opacity-75">
              {formatTime(currentTime)} / {formatTime(duration)}
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={cycleSpeed}
              className="px-2 py-1 rounded-lg bg-white/5 hover:bg-white/15 font-mono text-[11px] cursor-pointer"
            >
              {playbackRate}x
            </button>

            {vttBlobUrl && (
              <button
                type="button"
                onClick={() => setShowCaptions(!showCaptions)}
                className={`p-2 rounded-lg cursor-pointer ${
                  showCaptions ? "bg-sky-500/20 text-sky-300" : "hover:bg-white/10 opacity-60"
                }`}
                title="Toggle Subtitles"
              >
                <Subtitles className="w-4 h-4" />
              </button>
            )}

            {videoBlobUrl && (
              <a
                href={videoBlobUrl}
                download="qed_solve_lesson.mp4"
                className="p-2 rounded-lg hover:bg-white/10 text-white/80 hover:text-white"
                title="Download MP4"
              >
                <Download className="w-4 h-4" />
              </a>
            )}

            <button
              type="button"
              onClick={handleFullscreen}
              className="p-2 rounded-lg hover:bg-white/10 cursor-pointer"
              title="Fullscreen"
            >
              <Maximize2 className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default VideoPlayer;
