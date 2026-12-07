import React, { useEffect, useRef } from "react";

interface DottedOrbCanvasProps {
  /** Pixel diameter of the canvas (orb fills ~65% of canvas). */
  size?: number;
  /** Faster luminous spin + emerald shimmer when actively thinking. */
  thinking?: boolean;
  /** Sweeps emerald green when resolved/ready. */
  resolved?: boolean;
  className?: string;
}

const RINGS = 16;
const TAU = Math.PI * 2;

function mulberry32(seed: number) {
  let a = seed;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const DOTS = (() => {
  const rand = mulberry32(7);
  const out: { x: number; y: number; z: number; u: number; seed: number }[] = [];
  for (let k = 0; k < RINGS; k++) {
    const y = 1 - ((k + 0.5) / RINGS) * 2;
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    const m = Math.max(4, Math.round(30 * r));
    for (let j = 0; j < m; j++) {
      const a = (j / m) * TAU + k * 0.35;
      out.push({
        x: Math.cos(a) * r,
        y,
        z: Math.sin(a) * r,
        u: (1 - y) / 2,
        seed: rand() * 6.283,
      });
    }
  }
  return out;
})();

/**
 * Reusable 3D dotted particle sphere matching MorphOrb (`ai-thiking-orb-and-input.tsx`)
 * pixel-for-pixel in geometry, shading, and white-to-emerald shimmer palette.
 */
export const DottedOrbCanvas: React.FC<DottedOrbCanvasProps> = ({
  size = 132,
  thinking = false,
  resolved = false,
  className = "",
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stateRef = useRef({ thinking, resolved });
  stateRef.current = { thinking, resolved };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(size * dpr);
    canvas.height = Math.round(size * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    let raf = 0;
    let last = performance.now();
    let rot = 0;
    let time = 0;
    let emeraldBlend = resolved ? 1 : 0;

    const radius = size * 0.36;
    const cx = size / 2;
    const cy = size / 2;
    const baseDotR = Math.max(0.95, size / 88);

    const draw = (now: number) => {
      const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
      last = now;

      const { thinking: isThink, resolved: isRes } = stateRef.current;
      const spinSpeed = reduced ? 0.12 : isThink ? 1.15 : 0.38;
      rot += dt * spinSpeed;
      time += dt * (isThink ? 2.4 : 1.0);
      const targetEmerald = isRes ? 1 : isThink ? 0.38 : 0.14;
      emeraldBlend += (targetEmerald - emeraldBlend) * Math.min(1, dt * 4);

      ctx.clearRect(0, 0, size, size);

      const cosY = Math.cos(rot);
      const sinY = Math.sin(rot);
      const tilt = 0.24;
      const cosX = Math.cos(tilt);
      const sinX = Math.sin(tilt);

      for (let i = 0; i < DOTS.length; i++) {
        const d = DOTS[i];
        // Rotate around Y then slight X tilt
        const x1 = d.x * cosY + d.z * sinY;
        const z1 = -d.x * sinY + d.z * cosY;
        const y2 = d.y * cosX - z1 * sinX;
        const z2 = d.y * sinX + z1 * cosX;

        const depth = (z2 + 1) * 0.5; // 0 (back) -> 1 (front)
        const persp = 0.78 + 0.28 * depth;
        const px = cx + x1 * radius * persp;
        const py = cy + y2 * radius * persp;

        const pulse = 0.5 + 0.5 * Math.sin(time * 2.2 + d.seed + d.u * 4.0);
        const g = Math.min(1, emeraldBlend + (isThink ? pulse * 0.45 : pulse * 0.16));
        const rCol = Math.round(235 + (52 - 235) * g);
        const gCol = Math.round(235 + (211 - 235) * g);
        const bCol = Math.round(235 + (153 - 235) * g);
        const alpha = (0.14 + 0.84 * depth) * (0.72 + 0.28 * pulse);

        const dotR = baseDotR * (0.65 + 0.65 * depth) * (isThink ? 0.92 + 0.22 * pulse : 1);

        ctx.fillStyle = `rgba(${rCol},${gCol},${bCol},${alpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(px, py, dotR, 0, TAU);
        ctx.fill();
      }

      raf = window.requestAnimationFrame(draw);
    };

    raf = window.requestAnimationFrame(draw);
    return () => window.cancelAnimationFrame(raf);
  }, [size]);

  return (
    <canvas
      ref={canvasRef}
      style={{ width: size, height: size }}
      className={`pointer-events-none select-none ${className}`}
      aria-hidden="true"
    />
  );
};

export default DottedOrbCanvas;
