import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type {
  EquationElement,
  RemotionSceneProps,
  SceneElement,
  TextElement,
  TimelineElement,
} from "./dslTypes";

function formatLatexFallback(latex: string): string {
  return latex
    .replace(/\\quad|\\qquad/g, "   ")
    .replace(/\\text\{([^}]+)\}/g, "$1")
    .replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, "($1)/($2)")
    .replace(/\\sqrt\{([^}]+)\}/g, "√($1)")
    .replace(/\\cdot|\\times/g, " · ")
    .replace(/\\pm/g, " ± ")
    .replace(/\\implies/g, " ⇒ ")
    .replace(/\^2\b/g, "²")
    .replace(/\^3\b/g, "³")
    .replace(/[{}]/g, "")
    .trim();
}

export const ThetaWiseSceneComposition: React.FC<RemotionSceneProps> = ({
  scene,
  totalScenes,
  language,
  style,
  brandTitle = "QED Solve",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();
  const isVertical = height > width;
  const isRtl = Boolean(scene.layout?.rtl || language === "he");
  const currentSec = frame / fps;

  // Smooth fade-in and fade-out transitions
  const fadeInFrames = Math.max(1, Math.round((scene.transition_in?.duration ?? 0.35) * fps));
  const fadeOutFrames = Math.max(1, Math.round((scene.transition_out?.duration ?? 0.35) * fps));
  const sceneOpacity = interpolate(
    frame,
    [0, fadeInFrames, Math.max(fadeInFrames + 1, durationInFrames - fadeOutFrames), durationInFrames],
    [0, 1, 1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // Subtle ambient background glow motion
  const orbShiftX = Math.sin(frame / (fps * 2.5)) * 40;
  const orbShiftY = Math.cos(frame / (fps * 3.0)) * 25;

  const progressRatio = Math.max(0.06, Math.min(1, scene.order / Math.max(1, totalScenes)));

  // Active synchronized caption for current frame
  const activeCaption = (scene.subtitles || []).find(
    (s) => currentSec >= s.start_sec - scene.start_time_sec && currentSec <= s.end_sec - scene.start_time_sec
  );

  const renderElement = (el: SceneElement, idx: number) => {
    const enterSpring = spring({
      frame: Math.max(0, frame - idx * 6),
      fps,
      config: { damping: 16, stiffness: 120, mass: 0.9 },
    });
    const translateY = interpolate(enterSpring, [0, 1], [28, 0]);
    const scale = interpolate(enterSpring, [0, 1], [0.95, el.scale ?? 1]);

    if (el.kind === "Text") {
      const t = el as TextElement;
      const fs = Math.round((t.font_size ?? 28) * (isVertical ? 1.1 : 1.15));
      return (
        <div
          key={t.id}
          dir={t.rtl || isRtl ? "rtl" : "ltr"}
          style={{
            opacity: enterSpring * (t.opacity ?? 1),
            transform: `translateY(${translateY}px) scale(${scale})`,
            fontSize: fs,
            fontWeight: t.weight === "bold" ? 700 : t.weight === "semibold" ? 600 : 400,
            color: t.color || style.text_primary,
            textAlign: t.align || "center",
            maxWidth: isVertical ? "86%" : "76%",
            lineHeight: 1.4,
            ...(t.badge_style
              ? {
                  backgroundColor: `${style.surface}E8`,
                  border: `1.5px solid ${t.color || style.primary}66`,
                  borderRadius: 16,
                  padding: isVertical ? "18px 26px" : "16px 32px",
                  boxShadow: `0 12px 36px rgba(0,0,0,0.45)`,
                }
              : {}),
          }}
        >
          {t.content}
        </div>
      );
    }

    if (el.kind === "Equation") {
      const eq = el as EquationElement;
      const borderCol = eq.frame_color || style.primary;
      const fs = Math.round((eq.font_size ?? 44) * (isVertical ? 1.05 : 1.25));
      return (
        <div
          key={eq.id}
          dir="ltr"
          style={{
            opacity: enterSpring,
            transform: `translateY(${translateY}px) scale(${scale})`,
            padding: eq.framed ? (isVertical ? "28px 36px" : "30px 56px") : "12px 20px",
            borderRadius: 20,
            backgroundColor: eq.framed ? `${style.surface}F0` : "transparent",
            border: eq.framed ? `2.5px solid ${borderCol}` : "none",
            boxShadow: eq.framed ? `0 0 38px ${borderCol}38, 0 14px 40px rgba(0,0,0,0.5)` : "none",
            fontFamily: "'Cambria Math', 'Times New Roman', serif",
            fontSize: fs,
            fontWeight: 600,
            color: eq.color || style.text_primary,
            letterSpacing: "0.02em",
            textAlign: "center",
            maxWidth: "88%",
          }}
        >
          {eq.label && (
            <div
              style={{
                fontSize: Math.round(fs * 0.36),
                fontFamily: style.font_family,
                color: style.accent,
                marginBottom: 10,
                textTransform: "uppercase",
                letterSpacing: "0.1em",
              }}
            >
              {eq.label}
            </div>
          )}
          {formatLatexFallback(eq.latex)}
        </div>
      );
    }

    if (el.kind === "Timeline") {
      const tl = el as TimelineElement;
      return (
        <div
          key={tl.id}
          style={{
            display: "flex",
            flexDirection: tl.orientation === "vertical" ? "column" : "row",
            gap: 28,
            alignItems: "center",
            justifyContent: "center",
            opacity: enterSpring,
          }}
        >
          {tl.entries.map((entry, eIdx) => {
            const dotCol = entry.completed
              ? style.success
              : entry.active
              ? style.accent
              : style.text_muted;
            return (
              <div key={eIdx} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                <div
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: 999,
                    backgroundColor: dotCol,
                    boxShadow: entry.active ? `0 0 18px ${dotCol}` : "none",
                  }}
                />
                <span style={{ fontSize: 18, color: style.text_primary, fontWeight: entry.active ? 700 : 400 }}>
                  {entry.label}
                </span>
              </div>
            );
          })}
        </div>
      );
    }

    if (el.kind === "VisualProp") {
      const vp = el as any;
      const ptype = String(vp.prop_type || "");
      const iconSvg =
        ptype === "apple" ? (
          <svg width="72" height="72" viewBox="0 0 64 64">
            <ellipse cx="26" cy="36" rx="14" ry="17" fill="#DC2626" stroke="#991B1B" strokeWidth="2" />
            <ellipse cx="38" cy="36" rx="14" ry="17" fill="#EF4444" stroke="#991B1B" strokeWidth="2" />
            <path d="M32 20 Q34 10 38 8" stroke="#78350F" strokeWidth="4" fill="none" strokeLinecap="round" />
            <ellipse cx="42" cy="14" rx="8" ry="4" transform="rotate(-24 42 14)" fill="#22C55E" />
          </svg>
        ) : ptype === "orange" ? (
          <svg width="72" height="72" viewBox="0 0 64 64">
            <circle cx="32" cy="35" r="19" fill="#F97316" stroke="#C2410C" strokeWidth="2.5" />
            <circle cx="32" cy="16" r="3" fill="#15803D" />
            <ellipse cx="22" cy="14" rx="8" ry="4" transform="rotate(20 22 14)" fill="#22C55E" />
          </svg>
        ) : ptype === "car" ? (
          <svg width="96" height="58" viewBox="0 0 96 58">
            <rect x="10" y="24" width="76" height="18" rx="6" fill={style.primary} />
            <polygon points="24,24 34,10 62,10 72,24" fill="#1E3A8A" />
            <circle cx="26" cy="44" r="8" fill="#111827" stroke="#94A3B8" strokeWidth="2.5" />
            <circle cx="70" cy="44" r="8" fill="#111827" stroke="#94A3B8" strokeWidth="2.5" />
          </svg>
        ) : (
          <div
            style={{
              padding: "16px 26px",
              borderRadius: 14,
              backgroundColor: `${style.surface}F2`,
              border: `2px solid ${vp.crossed_out ? style.danger : style.primary}`,
              fontWeight: 700,
              fontSize: 22,
              textDecoration: vp.crossed_out ? "line-through" : "none",
            }}
          >
            {vp.label || ptype}
          </div>
        );

      return (
        <div
          key={vp.id}
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 8,
            opacity: enterSpring,
            transform: `translateY(${translateY}px) scale(${scale})`,
          }}
        >
          {iconSvg}
          {vp.label && (ptype === "apple" || ptype === "orange" || ptype === "car") && (
            <span style={{ fontSize: 18, fontWeight: 700, color: style.text_primary }}>{vp.label}</span>
          )}
          {vp.badge && (
            <span
              style={{
                fontSize: 14,
                fontWeight: 700,
                color: vp.badge_color || style.accent,
                border: `1.5px solid ${vp.badge_color || style.accent}`,
                borderRadius: 999,
                padding: "4px 12px",
                backgroundColor: `${style.surface}E8`,
              }}
            >
              {vp.badge}
            </span>
          )}
        </div>
      );
    }

    return null;
  };

  return (
    <AbsoluteFill
      style={{
        backgroundColor: style.background,
        fontFamily: `${style.font_family}, system-ui, -apple-system, sans-serif`,
        color: style.text_primary,
        opacity: sceneOpacity,
        overflow: "hidden",
      }}
    >
      {/* Subtle Blueprint Grid */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `linear-gradient(${style.surface_border}44 1px, transparent 1px), linear-gradient(90deg, ${style.surface_border}44 1px, transparent 1px)`,
          backgroundSize: "64px 64px",
        }}
      />

      {/* Ambient Glow Orbs */}
      <div
        style={{
          position: "absolute",
          width: width * 0.55,
          height: width * 0.55,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${style.primary}22 0%, transparent 70%)`,
          top: -height * 0.15 + orbShiftY,
          left: -width * 0.1 + orbShiftX,
        }}
      />
      <div
        style={{
          position: "absolute",
          width: width * 0.45,
          height: width * 0.45,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${style.secondary}1E 0%, transparent 70%)`,
          bottom: -height * 0.15 - orbShiftY,
          right: -width * 0.1 - orbShiftX,
        }}
      />

      {/* Progress Bar */}
      {scene.layout?.show_progress_bar !== false && (
        <div
          style={{
            position: "absolute",
            top: 24,
            left: "6%",
            width: "88%",
            height: 6,
            borderRadius: 999,
            backgroundColor: `${style.surface_border}99`,
            overflow: "hidden",
          }}
        >
          <div
            style={{
              width: `${progressRatio * 100}%`,
              height: "100%",
              background: `linear-gradient(90deg, ${style.primary}, ${style.secondary})`,
              borderRadius: 999,
            }}
          />
        </div>
      )}

      {/* Top Brand & Step Badge */}
      <div
        style={{
          position: "absolute",
          top: 48,
          left: "6%",
          right: "6%",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          direction: isRtl ? "rtl" : "ltr",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 12,
              height: 12,
              borderRadius: 999,
              backgroundColor: style.primary,
              boxShadow: `0 0 12px ${style.primary}`,
            }}
          />
          <span style={{ fontSize: isVertical ? 22 : 24, fontWeight: 700, letterSpacing: "0.06em", color: style.primary }}>
            {brandTitle}
          </span>
        </div>

        {scene.layout?.show_step_badge !== false && (
          <div
            style={{
              padding: "8px 20px",
              borderRadius: 999,
              backgroundColor: `${style.surface}E0`,
              border: `1.5px solid ${style.primary}88`,
              fontSize: isVertical ? 18 : 20,
              fontWeight: 600,
              color: style.primary,
            }}
          >
            {scene.phase_label || `${scene.order} / ${totalScenes}`}
          </div>
        )}
      </div>

      {/* Main Content Stage */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: isVertical ? 36 : 28,
          padding: isVertical ? "140px 56px 180px" : "120px 96px 140px",
        }}
      >
        <h1
          dir={isRtl ? "rtl" : "ltr"}
          style={{
            margin: 0,
            fontSize: isVertical ? 44 : 52,
            fontWeight: 800,
            textAlign: "center",
            color: style.text_primary,
            letterSpacing: "-0.02em",
            textShadow: "0 4px 24px rgba(0,0,0,0.4)",
          }}
        >
          {scene.title}
        </h1>

        {scene.elements.map((el, idx) => renderElement(el, idx))}
      </div>

      {/* Animated Caption Overlay (if captions embedded) */}
      {activeCaption && (
        <div
          dir={activeCaption.rtl || isRtl ? "rtl" : "ltr"}
          style={{
            position: "absolute",
            bottom: isVertical ? 90 : 44,
            left: "8%",
            right: "8%",
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(11, 15, 23, 0.88)",
              border: `1px solid ${style.surface_border}`,
              borderRadius: 12,
              padding: "12px 24px",
              fontSize: isVertical ? 26 : 28,
              color: style.text_primary,
              textAlign: "center",
              maxWidth: "90%",
            }}
          >
            {activeCaption.text}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
