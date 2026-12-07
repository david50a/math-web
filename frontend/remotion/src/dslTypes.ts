/**
 * TypeScript mirror of the Python Pydantic ThetaWise Scene DSL
 * (`backend/engine/video/models/scene_schema.py`).
 */

export interface Position2D {
  x: number;
  y: number;
}

export interface StylePalette {
  theme_name: string;
  background: string;
  surface: string;
  surface_border: string;
  primary: string;
  secondary: string;
  accent: string;
  success: string;
  warning: string;
  danger: string;
  text_primary: string;
  text_muted: string;
  font_family: string;
  mono_font_family: string;
}

export interface SubtitleEntry {
  start_sec: number;
  end_sec: number;
  text: string;
  rtl?: boolean;
}

export interface SceneElementBase {
  id: string;
  kind: string;
  position?: Position2D;
  zone?: string;
  z_index?: number;
  opacity?: number;
  scale?: number;
  color?: string | null;
}

export interface TextElement extends SceneElementBase {
  kind: "Text";
  content: string;
  font_size?: number;
  weight?: "normal" | "medium" | "semibold" | "bold";
  align?: "left" | "center" | "right";
  rtl?: boolean;
  badge_style?: boolean;
}

export interface EquationElement extends SceneElementBase {
  kind: "Equation";
  latex: string;
  font_size?: number;
  framed?: boolean;
  frame_color?: string | null;
  label?: string | null;
}

export interface TimelineElement extends SceneElementBase {
  kind: "Timeline";
  entries: Array<{ label: string; description?: string; active?: boolean; completed?: boolean }>;
  orientation?: "horizontal" | "vertical";
}

export type SceneElement = TextElement | EquationElement | TimelineElement | (SceneElementBase & Record<string, unknown>);

export interface SceneDefinition {
  scene_id: string;
  order: number;
  title: string;
  phase_label?: string;
  duration_sec: number;
  start_time_sec: number;
  elements: SceneElement[];
  subtitles?: SubtitleEntry[];
  layout?: {
    template?: string;
    show_header?: boolean;
    show_progress_bar?: boolean;
    show_step_badge?: boolean;
    rtl?: boolean;
  };
  transition_in?: { type: string; duration: number };
  transition_out?: { type: string; duration: number };
}

export interface RemotionSceneProps {
  scene: SceneDefinition;
  totalScenes: number;
  width: number;
  height: number;
  fps: number;
  language: "en" | "he";
  style: StylePalette;
  brandTitle?: string;
}
