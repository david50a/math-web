import React from "react";
import type { ThemeType } from "../types";

interface QEDLogoProps {
  size?: number;
  theme?: ThemeType;
  className?: string;
}

export const QEDLogo: React.FC<QEDLogoProps> = ({
  size = 36,
  theme = "executive",
  className = "",
}) => {
  const isLight = theme === "lightAcademic" || theme === "notebook";
  const isChalk = theme === "chalkboard";
  const isCosmos = theme === "cosmos";
  const isBlueprint = theme === "blueprint";

  const bgStart = isLight
    ? "#1E293B"
    : isChalk
      ? "#15261D"
      : isCosmos
        ? "#160B33"
        : isBlueprint
          ? "#061C38"
          : "#141923";

  const bgEnd = isLight
    ? "#0F172A"
    : isChalk
      ? "#0A140F"
      : isCosmos
        ? "#080416"
        : isBlueprint
          ? "#030E1F"
          : "#090B10";

  const borderCol = isChalk
    ? "#78581F"
    : isCosmos
      ? "#6D28D9"
      : isBlueprint
        ? "#0284C7"
        : isLight
          ? "#334155"
          : "#263145";

  const strokeStart = isChalk
    ? "#FDE047"
    : isCosmos
      ? "#C084FC"
      : isBlueprint
        ? "#38BDF8"
        : "#60A5FA";

  const strokeEnd = isChalk
    ? "#F59E0B"
    : isCosmos
      ? "#818CF8"
      : isBlueprint
        ? "#22D3EE"
        : "#38BDF8";

  const gradId = React.useId();

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="QED Solve logo"
    >
      <defs>
        <linearGradient id={`${gradId}-bg`} x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={bgStart} />
          <stop offset="100%" stopColor={bgEnd} />
        </linearGradient>
        <linearGradient id={`${gradId}-stroke`} x1="12" y1="12" x2="52" y2="52" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor={strokeStart} />
          <stop offset="100%" stopColor={strokeEnd} />
        </linearGradient>
      </defs>

      <rect
        x="2"
        y="2"
        width="60"
        height="60"
        rx="15"
        fill={`url(#${gradId}-bg)`}
        stroke={borderCol}
        strokeWidth="2"
      />
      <path
        d="M16 3.5H48"
        stroke="#FFFFFF"
        strokeOpacity="0.16"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
      <rect
        x="14.5"
        y="14.5"
        width="33"
        height="33"
        rx="9"
        stroke={`url(#${gradId}-stroke)`}
        strokeWidth="4.5"
      />
      <rect
        x="25.5"
        y="25.5"
        width="11"
        height="11"
        rx="2.2"
        fill="#F8FAFC"
      />
      <path
        d="M38.5 38.5L50.5 50.5"
        stroke={`url(#${gradId}-stroke)`}
        strokeWidth="4.5"
        strokeLinecap="round"
      />
      <circle cx="50.5" cy="50.5" r="2.2" fill={strokeEnd} />
    </svg>
  );
};

export default QEDLogo;
