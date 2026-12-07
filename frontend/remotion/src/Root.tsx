import React from "react";
import { Composition } from "remotion";
import { ThetaWiseSceneComposition } from "./ThetaWiseSceneComposition";
import type { RemotionSceneProps } from "./dslTypes";

const DEFAULT_PROPS: RemotionSceneProps = {
  scene: {
    scene_id: "preview_intro",
    order: 1,
    title: "Quadratic Factoring",
    phase_label: "1 / 5",
    duration_sec: 4,
    start_time_sec: 0,
    elements: [
      {
        id: "eq_1",
        kind: "Equation",
        latex: "x^2 - 5x + 6 = 0",
        framed: true,
      },
    ],
  },
  totalScenes: 5,
  width: 1920,
  height: 1080,
  fps: 30,
  language: "en",
  style: {
    theme_name: "thetawise_dark",
    background: "#0B0F17",
    surface: "#131A26",
    surface_border: "#243044",
    primary: "#38BDF8",
    secondary: "#A78BFA",
    accent: "#FDE047",
    success: "#4ADE80",
    warning: "#FB923C",
    danger: "#FB7185",
    text_primary: "#F8FAFC",
    text_muted: "#94A3B8",
    font_family: "Inter",
    mono_font_family: "JetBrains Mono",
  },
  brandTitle: "QED Solve",
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ThetaWiseScene"
      component={ThetaWiseSceneComposition}
      durationInFrames={120}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={DEFAULT_PROPS}
      calculateMetadata={({ props }) => {
        const fps = props.fps || 30;
        const durationSec = Math.max(1, props.scene?.duration_sec || 4);
        return {
          width: props.width || 1920,
          height: props.height || 1080,
          fps,
          durationInFrames: Math.max(15, Math.round(durationSec * fps)),
        };
      }}
    />
  );
};
