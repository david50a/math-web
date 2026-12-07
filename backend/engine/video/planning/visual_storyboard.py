"""
Universal Visual Storyboard Planner
===================================

Automatically detects real-world objects, physical scenarios, data structures,
and puzzle setups from ANY `NormalizedSolution` (Logic puzzles, Physics/Motion,
Coding/Algorithms, Word Problems, Algebra) and builds choreographed
`VisualPropPrimitive` animations + concise "Show-Don't-Tell" narration cues.

Result: Instead of repeating words like "apples and oranges" over and over on
text slides, students SEE animated apples, oranges, mislabeled boxes, moving
cars, falling balls, force blocks, circuits, waves, array pointers, hash maps,
and balance scales directly inside the video.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..models.lesson_schema import LanguageCode, LessonBeat, PedagogicalBeatType
from ..models.scene_schema import (
    AnimationConfig,
    AnimationType,
    ArrowPrimitive,
    LayoutZone,
    Position2D,
    SceneElement,
    StylePalette,
    VisualPropPrimitive,
)
from ..models.solution_schema import NormalizedSolution, VerifiedStep


@dataclass
class StoryboardBeatVisuals:
    """Visual props + optional concise show-don't-tell narration for one scene beat."""

    elements: List[SceneElement] = field(default_factory=list)
    narration_override: Optional[str] = None
    replaces_default_visual: bool = True


def _extract_array_items(solution: NormalizedSolution) -> List[str]:
    """Pulls concrete array elements from test inputs or the problem text."""
    vdiag = solution.metadata.get("visual_diagram")
    if isinstance(vdiag, dict):
        # Try parsing from problem text first for exact prompt fidelity
        pass
    m_arr = re.search(r"\[([^\[\]]+)\]", solution.problem_input)
    if m_arr:
        try:
            parsed = ast.literal_eval("[" + m_arr.group(1) + "]")
            if isinstance(parsed, list) and parsed:
                return [str(x) for x in parsed[:7]]
        except Exception:
            pass
    nums = re.findall(r"-?\d+", solution.problem_input)
    if len(nums) >= 3:
        return nums[:6]
    return ["2", "7", "11", "15"]


def _extract_physics_known_str(solution: NormalizedSolution, keys: Tuple[str, ...], fallback: str = "") -> str:
    knowns = solution.metadata.get("knowns") or {}
    for k in keys:
        entry = knowns.get(k)
        if isinstance(entry, dict) and entry.get("value") is not None:
            u = str(entry.get("unit") or "").strip()
            return f"{k}={entry['value']:g}{(' ' + u) if u else ''}"
    return fallback


class VisualStoryboardPlanner:
    """Generates animated VisualProp storyboards for any problem domain."""

    def detect_archetype(self, solution: NormalizedSolution) -> Optional[str]:
        low = solution.problem_input.lower()
        dom = solution.domain.value

        # 1. Mislabeled Boxes / Apples & Oranges classic puzzle (and variants)
        if (
            ("box" in low or "crate" in low or "jar" in low)
            and ("apple" in low or "orange" in low)
            and ("label" in low or "mislabeled" in low or "wrong" in low)
        ):
            return "mislabeled_fruit_boxes"

        # 2. Knights & Knaves / Truth-tellers & Liars
        if any(k in low for k in ("knight", "knave", "truth-teller", "always tells the truth", "always lies")):
            return "logic_knights_knaves"

        # 3. Physics archetypes
        if dom == "physics" or any(k in low for k in ("m/s^2", "m/s", "newton", "kinetic energy", "ohm", "wavelength")):
            if any(k in low for k in ("rocket", "launch", "thrust")):
                return "physics_rocket"
            if any(k in low for k in ("dropped", "free fall", "falls", "falling", "thrown", "ball", "stone", "cliff")):
                return "physics_freefall"
            if any(k in low for k in ("circuit", "voltage", "current", "resistance", "ohm", "volt", "amp")):
                return "physics_circuit"
            if any(k in low for k in ("wave", "wavelength", "frequency", "hz")):
                return "physics_wave"
            if "spring" in low or "hooke" in low:
                return "physics_spring"
            if "pendulum" in low:
                return "physics_pendulum"
            if any(k in low for k in ("car", "train", "bike", "bicycle", "bus", "runner", "plane", "starts from rest", "acceler")):
                return "physics_motion_vehicle"
            if any(k in low for k in ("force", "mass", "kg", "newton", "kinetic", "momentum", "friction", "block", "object")):
                return "physics_force_energy"
            return "physics_motion_vehicle"

        # 4. Coding / Computer Science archetypes
        if dom == "computer_science":
            if any(k in low for k in ("parenthes", "bracket", "stack")):
                return "coding_stack"
            if any(k in low for k in ("binary search", "sorted")):
                return "coding_binary_search"
            return "coding_array_hashmap"

        # 5. Math / Word Problem archetypes
        if any(k in low for k in ("ladder", "wall", "hypotenuse", "right triangle", "pythagor")):
            return "word_ladder_pythagorean"
        if any(k in low for k in ("discount", "sale price", "jacket", "cost", "price", "$", "dollar", "coin")):
            return "word_discount_finance"
        if any(k in low for k in ("paint a room", "fill a tank", "together", "work rate", "pipes")):
            return "word_work_rate_tank"
        if dom == "algebra" and "=" in solution.problem_input and "^2" not in low and "**2" not in low:
            return "algebra_balance"

        # 6. Generic entity detection for any other problem containing concrete visual nouns
        if self._extract_generic_entities(low):
            return "generic_entities"

        return None

    @staticmethod
    def _extract_generic_entities(low: str) -> List[Tuple[str, str]]:
        catalog = [
            ("apple", "apple", "Apple"),
            ("orange", "orange", "Orange"),
            ("box", "box", "Box"),
            ("car", "car", "Car"),
            ("train", "car", "Train"),
            ("rocket", "rocket", "Rocket"),
            ("ball", "ball", "Ball"),
            ("coin", "coin", "Coin"),
            ("clock", "clock", "Time"),
            ("hour", "clock", "Time"),
            ("tank", "tank", "Tank"),
            ("array", "array_cells", "Array"),
            ("stack", "stack", "Stack"),
        ]
        found: List[Tuple[str, str]] = []
        seen_types = set()
        for kw, ptype, lbl in catalog:
            if re.search(rf"\b{kw}s?\b", low) and ptype not in seen_types:
                seen_types.add(ptype)
                found.append((ptype, lbl))
            if len(found) >= 3:
                break
        return found

    def build_beat_visuals(
        self,
        beat: LessonBeat,
        step_order_in_steps: int,
        solution: NormalizedSolution,
        primary_step: Optional[VerifiedStep],
        style: StylePalette,
        language: LanguageCode,
        is_vertical: bool,
    ) -> Optional[StoryboardBeatVisuals]:
        """Returns animated VisualProp elements (and optional concise narration) for a beat, or None."""
        archetype = self.detect_archetype(solution)
        if archetype is None:
            return None

        is_he = language == LanguageCode.HE
        step_ref = primary_step.step_id if primary_step else None
        bid = beat.beat_id

        if archetype == "mislabeled_fruit_boxes":
            return self._storyboard_mislabeled_boxes(beat, step_order_in_steps, style, is_he, is_vertical, step_ref)

        if archetype == "physics_motion_vehicle":
            return self._storyboard_physics_vehicle(beat, step_order_in_steps, solution, style, is_he, step_ref)

        if archetype == "physics_freefall":
            return self._storyboard_physics_freefall(beat, step_order_in_steps, solution, style, is_he, step_ref)

        if archetype == "physics_rocket":
            return self._storyboard_physics_rocket(beat, step_order_in_steps, solution, style, is_he, step_ref)

        if archetype == "physics_force_energy":
            return self._storyboard_physics_force(beat, step_order_in_steps, solution, style, is_he, step_ref)

        if archetype == "physics_circuit":
            return self._storyboard_physics_circuit(beat, solution, style, step_ref)

        if archetype == "physics_wave":
            return self._storyboard_physics_wave(beat, solution, style, step_ref)

        if archetype in ("physics_spring", "physics_pendulum"):
            if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
                ptype = "spring" if archetype == "physics_spring" else "pendulum"
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_{ptype}",
                            prop_type=ptype,  # type: ignore[arg-type]
                            label=solution.final_answer[:18] if beat.beat_type == PedagogicalBeatType.VISUAL_INTUITION else "System",
                            position=Position2D(x=0.0, y=0.06),
                            size=1.15,
                            step_ref=step_ref,
                            animations=[
                                AnimationConfig(type=AnimationType.DRAW, duration=0.8),
                                AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.accent),
                            ],
                        )
                    ]
                )
            return None

        if archetype in ("coding_array_hashmap", "coding_binary_search", "coding_stack"):
            return self._storyboard_coding(archetype, beat, step_order_in_steps, solution, primary_step, style, is_he, step_ref)

        if archetype == "logic_knights_knaves":
            return self._storyboard_knights(beat, style, step_ref)

        if archetype == "word_ladder_pythagorean":
            if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_ladder",
                            prop_type="ladder_wall",
                            label=solution.final_answer[:20],
                            position=Position2D(x=0.0, y=0.06),
                            size=1.15,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.9)],
                        )
                    ]
                )
            return None

        if archetype == "word_discount_finance":
            if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.CONCLUSION):
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_tag",
                            prop_type="price_tag",
                            label=solution.final_answer[:14] if beat.beat_type == PedagogicalBeatType.CONCLUSION else "DISCOUNT",
                            position=Position2D(x=-0.26, y=0.06),
                            size=1.05,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.6)],
                        ),
                        VisualPropPrimitive(
                            id=f"{bid}_coin",
                            prop_type="coin",
                            label="Price",
                            position=Position2D(x=0.34, y=0.06),
                            size=1.05,
                            step_ref=step_ref,
                            animations=[
                                AnimationConfig(type=AnimationType.FADE_IN, duration=0.5),
                                AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.accent),
                            ],
                        ),
                    ]
                )
            return None

        if archetype == "word_work_rate_tank":
            if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_tank",
                            prop_type="tank",
                            label="Combined",
                            position=Position2D(x=-0.25, y=0.06),
                            size=1.05,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.7)],
                        ),
                        VisualPropPrimitive(
                            id=f"{bid}_clock",
                            prop_type="clock",
                            label=solution.final_answer[:16],
                            position=Position2D(x=0.35, y=0.06),
                            size=1.05,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.6)],
                        ),
                    ]
                )
            return None

        if archetype == "algebra_balance":
            if beat.beat_type == PedagogicalBeatType.CONCEPT_RECALL:
                parts = solution.problem_input.split("=", 1)
                lhs = re.sub(r"^solve\s+", "", parts[0], flags=re.IGNORECASE).strip()[:14]
                rhs = parts[1].strip()[:14] if len(parts) > 1 else "0"
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_scale",
                            prop_type="balance_scale",
                            items=[lhs, rhs],
                            position=Position2D(x=0.0, y=0.06),
                            size=1.1,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.8)],
                        )
                    ]
                )
            return None

        if archetype == "generic_entities" and beat.beat_type == PedagogicalBeatType.INTRO:
            entities = self._extract_generic_entities(solution.problem_input.lower())
            if entities:
                xs = [0.0] if len(entities) == 1 else ([-0.36, 0.36] if len(entities) == 2 else [-0.52, 0.0, 0.52])
                els: List[SceneElement] = []
                for idx, (ptype, lbl) in enumerate(entities):
                    els.append(
                        VisualPropPrimitive(
                            id=f"{bid}_ent_{idx}",
                            prop_type=ptype,  # type: ignore[arg-type]
                            label=lbl,
                            position=Position2D(x=xs[idx], y=0.06),
                            size=0.95,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
                        )
                    )
                return StoryboardBeatVisuals(elements=els, replaces_default_visual=False)

        return None

    # ─────────────────────────────────────────────────────────────────────────
    # Domain Storyboard Choreographies
    # ─────────────────────────────────────────────────────────────────────────

    def _storyboard_mislabeled_boxes(
        self,
        beat: LessonBeat,
        step_idx: int,
        style: StylePalette,
        is_he: bool,
        is_vertical: bool,
        step_ref: Optional[str],
    ) -> StoryboardBeatVisuals:
        """
        Visual-first choreography for the 3 Mislabeled Fruit Boxes puzzle:
        Shows real vector Apple & Orange pictures + 3 crates + animated pull-out,
        eliminating repetitive "apples and oranges" narration.
        """
        bid = beat.beat_id
        xs = [-0.56, 0.0, 0.56] if not is_vertical else [-0.46, 0.0, 0.46]
        box_sz = 0.88 if not is_vertical else 0.72

        # INTRO: 3 crates with crossed-out labels + Apple & Orange icons above
        if beat.beat_type == PedagogicalBeatType.INTRO:
            els: List[SceneElement] = [
                VisualPropPrimitive(
                    id=f"{bid}_apple_icon",
                    prop_type="apple",
                    position=Position2D(x=-0.22, y=0.46),
                    size=0.72,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.45)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_orange_icon",
                    prop_type="orange",
                    position=Position2D(x=0.22, y=0.46),
                    size=0.72,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.45)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_box_a",
                    prop_type="box_mislabeled",
                    label="Apples",
                    crossed_out=True,
                    badge="WRONG",
                    badge_color=style.danger,
                    position=Position2D(x=xs[0], y=-0.06),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_box_o",
                    prop_type="box_mislabeled",
                    label="Oranges",
                    crossed_out=True,
                    badge="WRONG",
                    badge_color=style.danger,
                    position=Position2D(x=xs[1], y=-0.06),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_box_both",
                    prop_type="box_mislabeled",
                    label="Both",
                    crossed_out=True,
                    badge="WRONG",
                    badge_color=style.danger,
                    position=Position2D(x=xs[2], y=-0.06),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                ),
            ]
            narr = (
                "לפנינו שלוש תיבות שכל התוויות שלהן שגויות. מותר לשלוף פרי אחד בלבד מתיבה אחת — איך נזהה את כולן?"
                if is_he
                else "Three crates sit on the table, and every single label is wrong. You can pull just one fruit from one crate — which one solves the whole puzzle?"
            )
            return StoryboardBeatVisuals(elements=els, narration_override=narr)

        # CONCLUSION: All 3 crates showing their true verified fruit pictures!
        if beat.beat_type == PedagogicalBeatType.CONCLUSION:
            els = [
                VisualPropPrimitive(
                    id=f"{bid}_true_1",
                    prop_type="box",
                    label="Labeled: Both",
                    items=["apple", "apple"],
                    badge="ONLY APPLES ✓",
                    badge_color=style.success,
                    position=Position2D(x=xs[0], y=0.05),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.55),
                        AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.success),
                    ],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_true_2",
                    prop_type="box",
                    label="Labeled: Oranges",
                    items=["both"],
                    badge="MIXED ✓",
                    badge_color=style.accent,
                    position=Position2D(x=xs[1], y=0.05),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_true_3",
                    prop_type="box",
                    label="Labeled: Apples",
                    items=["orange", "orange"],
                    badge="ONLY ORANGES ✓",
                    badge_color=style.success,
                    position=Position2D(x=xs[2], y=0.05),
                    size=box_sz,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
                ),
            ]
            narr = (
                "שליפה אחת מתיבת התערובת פתחה את כל החידה! כפי שרואים על המסך, כל שלוש התיבות מזוהות בוודאות מוחלטת."
                if is_he
                else "One single draw from the mixed crate unlocks all three! Look at the screen — every crate is now uniquely identified."
            )
            return StoryboardBeatVisuals(elements=els, narration_override=narr)

        # STEP 1 (or VISUAL_INTUITION): Reach into the "Both" crate & animate an Apple rising out!
        if step_idx <= 1 or beat.beat_type == PedagogicalBeatType.VISUAL_INTUITION:
            els = [
                VisualPropPrimitive(
                    id=f"{bid}_box_both_focus",
                    prop_type="box_mislabeled",
                    label="Both",
                    crossed_out=True,
                    badge="PICK HERE!",
                    badge_color=style.accent,
                    position=Position2D(x=-0.26, y=-0.06),
                    size=1.05,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.5),
                        AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.accent),
                    ],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_pulled_apple",
                    prop_type="apple",
                    label="Pulled Fruit",
                    badge="NOT A MIX!",
                    badge_color=style.success,
                    position=Position2D(x=-0.26, y=0.06),
                    size=0.95,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.35),
                        AnimationConfig(
                            type=AnimationType.MOVE,
                            duration=0.95,
                            target_position=Position2D(x=0.36, y=0.14),
                        ),
                        AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.65, highlight_color=style.success),
                    ],
                ),
            ]
            narr = (
                "תמיד שולפים מתיבת התערובת. מכיוון שהתווית שגויה, אין בה תערובת! אם שלפנו תפוח — התיבה הזו מכילה רק תפוחים."
                if is_he
                else "Always reach into the crate labeled Both. Since its label is wrong, it cannot be mixed — so pulling out this apple proves the whole crate holds only apples!"
            )
            return StoryboardBeatVisuals(elements=els, narration_override=narr)

        # STEP 2: Chain deduction — remaining two crates swap into place visually!
        if step_idx == 2:
            els = [
                VisualPropPrimitive(
                    id=f"{bid}_crate_oranges",
                    prop_type="box_mislabeled",
                    label="Oranges",
                    crossed_out=True,
                    items=["both"],
                    badge="MUST BE MIXED ✓",
                    badge_color=style.accent,
                    position=Position2D(x=-0.34, y=0.04),
                    size=0.95,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.5),
                        AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.65, highlight_color=style.accent),
                    ],
                ),
                ArrowPrimitive(
                    id=f"{bid}_deduce_arrow",
                    start=Position2D(x=-0.04, y=0.04),
                    end=Position2D(x=0.14, y=0.04),
                    label="Leaves",
                    color=style.success,
                    step_ref=step_ref,
                ),
                VisualPropPrimitive(
                    id=f"{bid}_crate_apples",
                    prop_type="box_mislabeled",
                    label="Apples",
                    crossed_out=True,
                    items=["orange"],
                    badge="ONLY ORANGES ✓",
                    badge_color=style.success,
                    position=Position2D(x=0.40, y=0.04),
                    size=0.95,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
                ),
            ]
            narr = (
                "עכשיו נותרו שתי תיבות: התיבה עם התווית השגויה משמאל לא יכולה להכיל תפוזים, והתפוחים כבר תפוסים — לכן היא התערובת, והתיבה האחרונה היא התפוזים."
                if is_he
                else "Now look at the crate labeled Oranges: it can't hold oranges, and pure apples are already taken — so it must be the mix, leaving pure oranges for the last crate."
            )
            return StoryboardBeatVisuals(elements=els, narration_override=narr)

        # STEP 3+ (symmetry check when an orange is pulled instead)
        els = [
            VisualPropPrimitive(
                id=f"{bid}_sym_orange",
                prop_type="orange",
                label="If Orange Pulled",
                badge="EXACT SYMMETRY",
                badge_color=style.accent,
                position=Position2D(x=-0.34, y=0.06),
                size=0.95,
                step_ref=step_ref,
                animations=[
                    AnimationConfig(type=AnimationType.FADE_IN, duration=0.45),
                    AnimationConfig(type=AnimationType.MOVE, duration=0.8, target_position=Position2D(x=-0.12, y=0.12)),
                ],
            ),
            VisualPropPrimitive(
                id=f"{bid}_sym_mix",
                prop_type="fruit_mix",
                label="Every Case Solved",
                badge="100% GUARANTEED ✓",
                badge_color=style.success,
                position=Position2D(x=0.34, y=0.06),
                size=0.95,
                step_ref=step_ref,
                animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
            ),
        ]
        narr = (
            "ובסימטריה מושלמת — אם הייתם שולפים תפוז, אותה שרשרת היסק בדיוק פותרת מיד את כל שלוש התיבות."
            if is_he
            else "By exact symmetry, pulling an orange works the exact same way — guaranteeing a solution in just one pick."
        )
        return StoryboardBeatVisuals(elements=els, narration_override=narr)

    def _storyboard_physics_vehicle(
        self,
        beat: LessonBeat,
        step_idx: int,
        solution: NormalizedSolution,
        style: StylePalette,
        is_he: bool,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        a_lbl = _extract_physics_known_str(solution, ("a", "acceleration"), "a")
        t_lbl = _extract_physics_known_str(solution, ("t", "time"), "t")

        if beat.beat_type == PedagogicalBeatType.INTRO:
            els: List[SceneElement] = [
                VisualPropPrimitive(
                    id=f"{bid}_track",
                    prop_type="track",
                    label=f"{a_lbl}  •  {t_lbl}" if (a_lbl or t_lbl) else "Motion Track",
                    position=Position2D(x=0.0, y=-0.22),
                    size=1.0,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.5)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_car",
                    prop_type="car",
                    vector_arrows=[{"dir": "right", "label": a_lbl or "v ->", "color": style.accent}],
                    position=Position2D(x=-0.52, y=0.02),
                    size=0.92,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.4),
                        AnimationConfig(
                            type=AnimationType.MOVE,
                            duration=1.4,
                            target_position=Position2D(x=0.42, y=0.02),
                        ),
                    ],
                ),
            ]
            return StoryboardBeatVisuals(elements=els, replaces_default_visual=True)

        if step_idx == 1 and beat.beat_type == PedagogicalBeatType.STEP_EXPLANATION:
            els = [
                VisualPropPrimitive(
                    id=f"{bid}_track_s1",
                    prop_type="track",
                    label="SI Units Verified",
                    position=Position2D(x=0.0, y=-0.24),
                    size=0.95,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.4)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_car_s1",
                    prop_type="car",
                    badge=solution.final_answer[:22],
                    badge_color=style.success,
                    vector_arrows=[{"dir": "right", "label": a_lbl or "a", "color": style.accent}],
                    position=Position2D(x=-0.46, y=0.04),
                    size=0.88,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.35),
                        AnimationConfig(type=AnimationType.MOVE, duration=1.2, target_position=Position2D(x=0.35, y=0.04)),
                    ],
                ),
            ]
            return StoryboardBeatVisuals(elements=els, replaces_default_visual=True)
        return None

    def _storyboard_physics_freefall(
        self,
        beat: LessonBeat,
        step_idx: int,
        solution: NormalizedSolution,
        style: StylePalette,
        is_he: bool,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type == PedagogicalBeatType.INTRO or (step_idx == 1 and beat.beat_type == PedagogicalBeatType.STEP_EXPLANATION):
            els: List[SceneElement] = [
                VisualPropPrimitive(
                    id=f"{bid}_ground",
                    prop_type="track",
                    label="Ground Level (h = 0)",
                    position=Position2D(x=0.0, y=-0.38),
                    size=0.95,
                    step_ref=step_ref,
                    animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.4)],
                ),
                VisualPropPrimitive(
                    id=f"{bid}_ball",
                    prop_type="ball",
                    vector_arrows=[{"dir": "down", "label": "g = 9.8 m/s²", "color": style.danger}],
                    position=Position2D(x=0.0, y=0.38),
                    size=0.92,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.35),
                        AnimationConfig(type=AnimationType.MOVE, duration=1.25, target_position=Position2D(x=0.0, y=-0.12)),
                    ],
                ),
            ]
            return StoryboardBeatVisuals(elements=els, replaces_default_visual=True)
        return None

    def _storyboard_physics_rocket(
        self,
        beat: LessonBeat,
        step_idx: int,
        solution: NormalizedSolution,
        style: StylePalette,
        is_he: bool,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type == PedagogicalBeatType.INTRO or step_idx == 1:
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_rocket",
                        prop_type="rocket",
                        vector_arrows=[{"dir": "up", "label": "Thrust", "color": style.accent}],
                        position=Position2D(x=0.0, y=-0.26),
                        size=0.95,
                        step_ref=step_ref,
                        animations=[
                            AnimationConfig(type=AnimationType.FADE_IN, duration=0.35),
                            AnimationConfig(type=AnimationType.MOVE, duration=1.3, target_position=Position2D(x=0.0, y=0.28)),
                        ],
                    )
                ]
            )
        return None

    def _storyboard_physics_force(
        self,
        beat: LessonBeat,
        step_idx: int,
        solution: NormalizedSolution,
        style: StylePalette,
        is_he: bool,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type == PedagogicalBeatType.INTRO or (step_idx == 1 and beat.beat_type == PedagogicalBeatType.STEP_EXPLANATION):
            m_lbl = _extract_physics_known_str(solution, ("m", "mass"), "m")
            v_lbl = _extract_physics_known_str(solution, ("v", "velocity", "a", "F"), "F")
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_block",
                        prop_type="block_force",
                        label=m_lbl or "m",
                        vector_arrows=[
                            {"dir": "right", "label": v_lbl or "F", "color": style.accent},
                            {"dir": "down", "label": "mg", "color": style.danger},
                            {"dir": "up", "label": "N", "color": style.success},
                        ],
                        position=Position2D(x=-0.24, y=0.04),
                        size=1.0,
                        step_ref=step_ref,
                        animations=[
                            AnimationConfig(type=AnimationType.DRAW, duration=0.6),
                            AnimationConfig(type=AnimationType.MOVE, duration=1.0, target_position=Position2D(x=0.22, y=0.04)),
                        ],
                    )
                ]
            )
        return None

    def _storyboard_physics_circuit(
        self,
        beat: LessonBeat,
        solution: NormalizedSolution,
        style: StylePalette,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
            v_lbl = _extract_physics_known_str(solution, ("V", "voltage"), "V")
            r_lbl = _extract_physics_known_str(solution, ("R", "resistance"), "R")
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_bat",
                        prop_type="battery",
                        label=v_lbl,
                        position=Position2D(x=-0.42, y=0.06),
                        size=1.0,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.6)],
                    ),
                    ArrowPrimitive(
                        id=f"{bid}_curr",
                        start=Position2D(x=-0.16, y=0.06),
                        end=Position2D(x=0.14, y=0.06),
                        label="I (Current)",
                        color=style.accent,
                        step_ref=step_ref,
                    ),
                    VisualPropPrimitive(
                        id=f"{bid}_res",
                        prop_type="resistor",
                        label=r_lbl,
                        position=Position2D(x=0.42, y=0.06),
                        size=1.0,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.6)],
                    ),
                ]
            )
        return None

    def _storyboard_physics_wave(
        self,
        beat: LessonBeat,
        solution: NormalizedSolution,
        style: StylePalette,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_wave",
                        prop_type="wave",
                        label=solution.final_answer[:20],
                        position=Position2D(x=0.0, y=0.06),
                        size=1.1,
                        step_ref=step_ref,
                        animations=[
                            AnimationConfig(type=AnimationType.DRAW, duration=1.0),
                            AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.accent),
                        ],
                    )
                ]
            )
        return None

    def _storyboard_coding(
        self,
        archetype: str,
        beat: LessonBeat,
        step_idx: int,
        solution: NormalizedSolution,
        primary_step: Optional[VerifiedStep],
        style: StylePalette,
        is_he: bool,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        """Animated array cells, moving pointers, hash map lookups, and stacks for Coding videos."""
        bid = beat.beat_id
        # Never override an actual code_snippet step — let students see the Python code!
        if primary_step and primary_step.code_snippet:
            return None

        if archetype == "coding_stack":
            if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
                return StoryboardBeatVisuals(
                    elements=[
                        VisualPropPrimitive(
                            id=f"{bid}_stack",
                            prop_type="stack",
                            label="Call / Bracket Stack",
                            items=["(", "[", "{"],
                            highlight_indices=[2],
                            position=Position2D(x=0.0, y=0.06),
                            size=1.1,
                            step_ref=step_ref,
                            animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.8)],
                        )
                    ]
                )
            return None

        arr_items = _extract_array_items(solution)
        n = len(arr_items)

        if beat.beat_type == PedagogicalBeatType.INTRO:
            ptrs = {"low": 0, "mid": n // 2, "high": n - 1} if archetype == "coding_binary_search" else {"i": 0}
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_arr_intro",
                        prop_type="array_cells",
                        label="Input Array",
                        items=arr_items,
                        highlight_indices=[0],
                        pointer_labels=ptrs,
                        position=Position2D(x=0.0, y=0.08),
                        size=1.05,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.DRAW, duration=0.85)],
                    )
                ]
            )

        if beat.beat_type == PedagogicalBeatType.STEP_EXPLANATION and step_idx in (1, 2):
            hi = min(step_idx - 1, max(0, n - 1))
            hi2 = min(hi + 1, max(0, n - 1))
            ptrs = (
                {"low": 0, "mid": n // 2, "high": n - 1}
                if archetype == "coding_binary_search"
                else ({"i": hi, "j": hi2} if step_idx == 2 and hi2 != hi else {"i": hi})
            )
            els: List[SceneElement] = [
                VisualPropPrimitive(
                    id=f"{bid}_arr_trace",
                    prop_type="array_cells",
                    label="Live Array Scan",
                    items=arr_items,
                    highlight_indices=[hi, hi2] if step_idx == 2 else [hi],
                    pointer_labels=ptrs,
                    position=Position2D(x=-0.18 if step_idx == 2 else 0.0, y=0.10),
                    size=0.95 if step_idx == 2 else 1.05,
                    step_ref=step_ref,
                    animations=[
                        AnimationConfig(type=AnimationType.FADE_IN, duration=0.5),
                        AnimationConfig(type=AnimationType.HIGHLIGHT, duration=0.6, highlight_color=style.accent),
                    ],
                )
            ]
            if step_idx == 2 and archetype == "coding_array_hashmap":
                map_entries = [f"{arr_items[k]} -> idx {k}" for k in range(min(2, n))]
                els.append(
                    VisualPropPrimitive(
                        id=f"{bid}_hashmap",
                        prop_type="hash_map",
                        label="Seen Map O(1)",
                        items=map_entries,
                        highlight_indices=[len(map_entries) - 1],
                        position=Position2D(x=0.54, y=0.10),
                        size=0.92,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.55)],
                    )
                )
            return StoryboardBeatVisuals(elements=els, replaces_default_visual=True)

        return None

    def _storyboard_knights(
        self,
        beat: LessonBeat,
        style: StylePalette,
        step_ref: Optional[str],
    ) -> Optional[StoryboardBeatVisuals]:
        bid = beat.beat_id
        if beat.beat_type in (PedagogicalBeatType.INTRO, PedagogicalBeatType.VISUAL_INTUITION):
            return StoryboardBeatVisuals(
                elements=[
                    VisualPropPrimitive(
                        id=f"{bid}_k1",
                        prop_type="knight",
                        label="Person A",
                        badge="TRUTH?",
                        badge_color=style.success,
                        position=Position2D(x=-0.34, y=0.06),
                        size=1.05,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                    ),
                    VisualPropPrimitive(
                        id=f"{bid}_k2",
                        prop_type="knight",
                        label="Person B",
                        badge="LIE?",
                        badge_color=style.danger,
                        position=Position2D(x=0.34, y=0.06),
                        size=1.05,
                        step_ref=step_ref,
                        animations=[AnimationConfig(type=AnimationType.FADE_IN, duration=0.5)],
                    ),
                ]
            )
        return None
