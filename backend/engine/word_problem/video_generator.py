import math
from typing import List, Dict, Any, Optional
from .models import (
    StructuredProblemModel,
    MathematicalModel,
    EngineExecutionResult,
    VerificationResult,
    MathStepDetail,
    VideoScript,
    VideoScene,
    SubtitleItem,
    EquationBuildingStep
)


def _fmt_num(val: float, decimals: int = 4) -> str:
    """Formats a float cleanly (e.g. 12.0 -> '12', 5.3613 -> '5.3613')."""
    if val is None or not math.isfinite(val):
        return "0"
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{round(val, decimals):g}"


def _clean_length_unit(model: StructuredProblemModel, default: str = "cm") -> str:
    """Extracts a clean linear unit from model variables, ignoring angle/area units."""
    for v in model.variables:
        u = (v.unit or "").strip()
        if not u:
            continue
        ul = u.lower()
        if ul in ("deg", "degree", "degrees", "rad", "radians"):
            continue
        if ul.startswith("sq ") or "²" in ul or "^2" in ul:
            continue
        return u
    return default

def _build_subtitles(text: str, start_time: float, duration: float) -> List[SubtitleItem]:
    """Splits narration into roughly 3-5 word subtitle chunks spread across duration."""
    words = text.split()
    if not words:
        return []
    
    chunk_size = 7
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        return [SubtitleItem(start_sec=start_time, end_sec=start_time + duration, text=text)]
    
    step_duration = duration / len(chunks)
    subtitles = []
    curr = start_time
    for chunk in chunks:
        end = min(start_time + duration, curr + step_duration)
        subtitles.append(SubtitleItem(
            start_sec=round(curr, 2),
            end_sec=round(end, 2),
            text=chunk
        ))
        curr = end
    return subtitles


def generate_video_script(
    model: StructuredProblemModel,
    math_model: MathematicalModel,
    engine_res: EngineExecutionResult,
    verification: VerificationResult,
    explanation_steps: List[MathStepDetail],
    conclusion: str,
    question: str
) -> VideoScript:
    """
    Constructs a comprehensive 4-phase pedagogical video storyboard:
      Phase 1: The Physical Situation (visual animation of vehicles, geometry, tank/pipes, scales)
      Phase 2: Mathematical Model Framing & Equation Building (sentence-by-sentence derivation from question text)
      Phase 3: Step-by-Step Algebraic Solution (dynamic transformation of the equation)
      Phase 4: Verification & Real-World Conclusion (back-substitution and final physical outcome)
    """
    cat = model.category.lower()
    sub = model.subcategory.lower()
    vals = engine_res.solution_values

    scenes: List[VideoScene] = []
    all_equation_building_steps: List[EquationBuildingStep] = []
    curr_time = 0.0

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 1: Motion / Kinematics (Two-Vehicle Catch-Up or Opposite-Direction Convergence)
    # ══════════════════════════════════════════════════════════════════════════════
    _is_two_vehicle_motion = (
        sub in ["catch_up", "head_to_head", "relative_speed", "opposite_direction", "convergence"]
        or (
            "motion" in cat
            and sub != "speed_distance_time"
            and (
                any(v.symbol in ["v_2", "v2"] for v in model.variables)
                or any(w in question.lower() for w in ["catch up", "catches up", "opposite direction", "towards each other", "toward each other", "head to head", "converge", "apart"])
            )
        )
    )
    if _is_two_vehicle_motion:
        v1 = next((float(v.value) for v in model.variables if v.symbol in ["v_1", "v1"] and v.value is not None), None)
        v2 = next((float(v.value) for v in model.variables if v.symbol in ["v_2", "v2"] and v.value is not None), None)
        delay = next((float(v.value) for v in model.variables if v.symbol in ["t_{delay}", "delay", "t_delay"] and v.value is not None), 0.0)
        if v1 is None or v2 is None:
            for v in model.variables:
                name_lower = v.name.lower()
                sym_lower = v.symbol.lower()
                if ("speed" in name_lower or "velocity" in name_lower or "v" in sym_lower) and v.value is not None:
                    if v1 is None:
                        v1 = float(v.value)
                    elif v2 is None:
                        v2 = float(v.value)
        v1 = v1 or 1.0
        v2 = v2 or 2.0

        speed_unit = next((v.unit for v in model.variables if v.symbol in ["v_1", "v1"] and v.unit), "mph")
        dist_unit = next((v.unit for v in model.variables if v.symbol in ["d", "dist"] and v.unit), "miles")
        time_unit = next((v.unit for v in model.variables if v.symbol in ["t", "time"] and v.unit), "hours")

        is_convergence = (
            sub in ["opposite_direction", "convergence", "head_to_head"]
            or any(w in question.lower() for w in ["opposite direction", "towards each other", "head to head", "converge", "apart", "between them", "toward each other", "two cities"])
        )

        actor1 = model.entities[0].name if len(model.entities) >= 1 else "Vehicle A"
        actor2 = model.entities[1].name if len(model.entities) >= 2 else "Vehicle B"

        if is_convergence:
            tot_dist = next((float(v.value) for v in model.variables if v.symbol in ["d", "D", "dist"] and v.value), 300.0)
            t_val = float(vals.get("t", vals.get("time", tot_dist / max(1.0, (v1 + v2)))))
            d1_val = v1 * t_val
            d2_val = v2 * t_val

            motion_conv_steps = [
                EquationBuildingStep(
                    source_phrase=f"two travelers start toward each other at {v1:g} and {v2:g} {speed_unit}",
                    concept="Opposite-Direction Convergence Law",
                    math_translation=f"d_1 = {v1:g}t, \\quad d_2 = {v2:g}t",
                    latex=rf"d_1 = {v1:g}t, \quad d_2 = {v2:g}t",
                    explanation="Each traveler covers distance proportional to its speed during time t."
                ),
                EquationBuildingStep(
                    source_phrase=f"distance between them is {tot_dist:g} {dist_unit}",
                    concept="Distance Sum Conservation",
                    math_translation=f"d_1 + d_2 = {tot_dist:g}",
                    latex=rf"{v1:g}t + {v2:g}t = {tot_dist:g}",
                    explanation="Because they start at opposite ends and move toward each other, their combined distances equal the total span."
                ),
                EquationBuildingStep(
                    source_phrase="When will they meet?",
                    concept="Combined Speed Resolution",
                    math_translation=f"t = {tot_dist:g} / ({v1:g} + {v2:g})",
                    latex=rf"({v1:g} + {v2:g})t = {tot_dist:g} \implies t = {t_val:g}\text{{ {time_unit}}}",
                    explanation="Dividing total distance by relative convergence velocity yields the exact collision or meeting time."
                )
            ]
            all_equation_building_steps = motion_conv_steps

            # Scene 1: Situation
            dur1 = 8.5
            narr1 = (
                f"{actor1} and {actor2} start {tot_dist:g} {dist_unit} apart, traveling directly toward each other "
                f"at {v1:g} {speed_unit} and {v2:g} {speed_unit}. When and where will they pass each other?"
            )
            scenes.append(VideoScene(
                scene_id="situation",
                title="The Real-World Situation: Two Converging Travelers",
                phase_label="Phase 1: The Real-World Situation",
                start_time_sec=curr_time,
                duration_sec=dur1,
                narration=narr1,
                subtitles=_build_subtitles(narr1, curr_time, dur1),
                visual_type="motion_convergence",
                visual_params={
                    "actor1": actor1, "speed1": v1, "actor2": actor2, "speed2": v2,
                    "total_distance": tot_dist, "meet_time": t_val, "dist1": d1_val, "dist2": d2_val,
                    "speed_unit": speed_unit, "distance_unit": dist_unit, "time_unit": time_unit
                },
                latex_callout=rf"D = {tot_dist:g}\text{{ {dist_unit}}}, \quad v_1 = {v1:g}, \quad v_2 = {v2:g}"
            ))
            curr_time += dur1

            # Scene 2: Equation Building
            dur2 = 8.0
            narr2 = (
                f"Setting up our convergence relation: distance sum equals total separation: "
                f"{v1:g}t plus {v2:g}t equals {tot_dist:g} {dist_unit}."
            )
            scenes.append(VideoScene(
                scene_id="model_setup",
                title="Building the Convergence Equation",
                phase_label="Phase 2: Building the Equation from the Question",
                start_time_sec=curr_time,
                duration_sec=dur2,
                narration=narr2,
                subtitles=_build_subtitles(narr2, curr_time, dur2),
                visual_type="motion_convergence",
                visual_params={
                    "actor1": actor1, "speed1": v1, "actor2": actor2, "speed2": v2,
                    "total_distance": tot_dist, "meet_time": t_val, "dist1": d1_val, "dist2": d2_val,
                    "speed_unit": speed_unit, "distance_unit": dist_unit, "time_unit": time_unit,
                    "show_equation_builder": True
                },
                latex_callout=rf"{v1:g}t + {v2:g}t = {tot_dist:g}",
                equation_building_steps=motion_conv_steps
            ))
            curr_time += dur2

            # Scene 3: Solving
            dur3 = 9.0
            narr3 = (
                f"Combining like terms gives ({v1 + v2:g})t equals {tot_dist:g}. "
                f"Dividing by {v1 + v2:g}, we find they meet in exactly t = {t_val:g} {time_unit}."
            )
            scenes.append(VideoScene(
                scene_id="solving",
                title="Solving for Convergence Time",
                phase_label="Phase 3: Step-by-Step Algebraic Solution",
                start_time_sec=curr_time,
                duration_sec=dur3,
                narration=narr3,
                subtitles=_build_subtitles(narr3, curr_time, dur3),
                visual_type="motion_convergence",
                visual_params={
                    "actor1": actor1, "speed1": v1, "actor2": actor2, "speed2": v2,
                    "total_distance": tot_dist, "meet_time": t_val, "dist1": d1_val, "dist2": d2_val,
                    "speed_unit": speed_unit, "distance_unit": dist_unit, "time_unit": time_unit,
                    "solve_progress": 1.0
                },
                latex_callout=rf"t = \frac{{{tot_dist:g}}}{{{v1 + v2:g}}} = {t_val:g}\text{{ {time_unit}}}",
                step_details=[
                    {"latex": rf"{v1:g}t + {v2:g}t = {tot_dist:g}", "rule": "Distance Sum"},
                    {"latex": rf"({v1 + v2:g})t = {tot_dist:g}", "rule": "Combine Speeds"},
                    {"latex": rf"t = {t_val:g}\text{{ {time_unit}}}", "rule": "Solve"}
                ]
            ))
            curr_time += dur3

            # Scene 4: Conclusion
            dur4 = 7.5
            narr4 = (
                f"In {t_val:g} {time_unit}, {actor1} covers {d1_val:g} {dist_unit} and {actor2} covers {d2_val:g} {dist_unit}, "
                f"summing to exactly {tot_dist:g} {dist_unit}! Meeting confirmed at t = {t_val:g} {time_unit}."
            )
            scenes.append(VideoScene(
                scene_id="conclusion",
                title="Physical Convergence & Verification",
                phase_label="Phase 4: Physical Verification & Conclusion",
                start_time_sec=curr_time,
                duration_sec=dur4,
                narration=narr4,
                subtitles=_build_subtitles(narr4, curr_time, dur4),
                visual_type="motion_convergence",
                visual_params={
                    "actor1": actor1, "speed1": v1, "actor2": actor2, "speed2": v2,
                    "total_distance": tot_dist, "meet_time": t_val, "dist1": d1_val, "dist2": d2_val,
                    "speed_unit": speed_unit, "distance_unit": dist_unit, "time_unit": time_unit,
                    "celebrate": True
                },
                latex_callout=rf"t = {t_val:g}\text{{ {time_unit}}}, \quad d_1 = {d1_val:g}, \quad d_2 = {d2_val:g}"
            ))
            curr_time += dur4

        else:
            t_val = float(vals.get("t", vals.get("time", 4.0)))
            d_val = float(vals.get("d", vals.get("distance", v2 * t_val)))

            # Define Sentence-by-Sentence Equation Building Steps
            motion_eq_steps = [
                EquationBuildingStep(
                    source_phrase=f"traveling at {v1:g} {speed_unit} ... traveling at {v2:g} {speed_unit}",
                    concept="Distance Law: d = v · t",
                    math_translation="Distance equals speed multiplied by time",
                    latex=rf"d_1 = {v1:g} \cdot t_1, \quad d_2 = {v2:g} \cdot t_2",
                    explanation=f"Each traveler's distance is its speed times the time it has been moving."
                ),
                EquationBuildingStep(
                    source_phrase=f"{delay:g} {time_unit} later another traveler leaves",
                    concept="Time Offset / Head Start",
                    math_translation=f"t_A = t_B + {delay:g}",
                    latex=rf"t_1 = t + {delay:g}, \quad t_2 = t",
                    explanation=f"Because {actor2} departs {delay:g} {time_unit} after {actor1}, {actor1} travels for t + {delay:g} {time_unit} while {actor2} travels for t {time_unit}."
                ),
                EquationBuildingStep(
                    source_phrase="When will the second traveler catch up?",
                    concept="Equal Distance Catch-up Condition",
                    math_translation="d_1 = d_2",
                    latex=rf"d_1 = d_2 \implies {v1:g}(t + {delay:g}) = {v2:g}t",
                    explanation="Catching up means reaching the exact same point, setting traveled distances equal."
                )
            ]
            all_equation_building_steps = motion_eq_steps

            # Scene 1: Physical Situation
            dur1 = 8.5
            narr1 = (
                f"Here is the situation: {actor1} departs traveling steadily at {v1:g} {speed_unit}. "
                f"{delay:g} {time_unit} later, {actor2} departs from the same point at {v2:g} {speed_unit} in the same direction. "
                f"When and where will {actor2} catch up with {actor1}?"
            )
            scenes.append(VideoScene(
                scene_id="situation",
                title="The Real-World Situation: Two Moving Vehicles",
                phase_label="Phase 1: The Real-World Situation",
                start_time_sec=curr_time,
                duration_sec=dur1,
                narration=narr1,
                subtitles=_build_subtitles(narr1, curr_time, dur1),
                visual_type="motion_race",
                visual_params={
                    "actor1": actor1,
                    "speed1": v1,
                    "actor2": actor2,
                    "speed2": v2,
                    "delay": delay,
                    "meet_time": t_val,
                    "meet_distance": d_val,
                    "speed_unit": speed_unit,
                    "distance_unit": dist_unit,
                    "time_unit": time_unit,
                    "station_name": "Start"
                },
                latex_callout=f"v_1 = {v1:g}\\text{{ {speed_unit}}}, \\quad v_2 = {v2:g}\\text{{ {speed_unit}}}, \\quad \\Delta t = {delay:g}\\text{{ {time_unit}}}"
            ))
            curr_time += dur1

            # Scene 2: Mathematical Formulation & Equation Construction
            dur2 = 8.0
            narr2 = (
                f"Now, let's build the equation directly from the question words. "
                f"First, speeds of {v1:g} and {v2:g} {speed_unit} give distance equals speed times time. "
                f"Second, a {delay:g} {time_unit} head start means {actor1} travels for t plus {delay:g} {time_unit} while {actor2} travels for t {time_unit}. "
                f"Third, catching up means their distances are equal. "
                f"Equating them yields: {v1:g} times (t + {delay:g}) equals {v2:g}t!"
            )
            scenes.append(VideoScene(
                scene_id="model_setup",
                title="Building the Equation from the Question",
                phase_label="Phase 2: Building the Equation from the Question",
                start_time_sec=curr_time,
                duration_sec=dur2,
                narration=narr2,
                subtitles=_build_subtitles(narr2, curr_time, dur2),
                visual_type="motion_race",
                visual_params={
                    "actor1": actor1,
                    "speed1": v1,
                    "actor2": actor2,
                    "speed2": v2,
                    "delay": delay,
                    "meet_time": t_val,
                    "meet_distance": d_val,
                    "speed_unit": speed_unit,
                    "distance_unit": dist_unit,
                    "time_unit": time_unit,
                    "show_equations": True,
                    "show_equation_builder": True
                },
                latex_callout=f"d_1 = d_2 \\implies {v1:g}(t + {delay:g}) = {v2:g}t",
                equation_building_steps=motion_eq_steps
            ))
            curr_time += dur2

            # Scene 3: Step-by-Step Solving
            dur3 = 9.0
            delta_v = v2 - v1
            lead_dist = v1 * delay
            narr3 = (
                f"Now we solve for time t. We expand the left side to get {v1:g}t plus {lead_dist:g} equals {v2:g}t. "
                f"Subtracting {v1:g}t from both sides leaves {lead_dist:g} equals {delta_v:g}t. "
                f"Dividing by {delta_v:g}, we find t equals {t_val:g} {time_unit}."
            )
            scenes.append(VideoScene(
                scene_id="solving",
                title="Step-by-Step Algebraic Resolution",
                phase_label="Phase 3: Step-by-Step Algebraic Solution",
                start_time_sec=curr_time,
                duration_sec=dur3,
                narration=narr3,
                subtitles=_build_subtitles(narr3, curr_time, dur3),
                visual_type="motion_race",
                visual_params={
                    "meet_time": t_val,
                    "meet_distance": d_val,
                    "actor1": actor1,
                    "actor2": actor2,
                    "speed1": v1,
                    "speed2": v2,
                    "delay": delay,
                    "speed_unit": speed_unit,
                    "distance_unit": dist_unit,
                    "time_unit": time_unit,
                    "solve_progress": 1.0
                },
                latex_callout=f"t = \\frac{{{lead_dist:g}}}{{{delta_v:g}}} = {t_val:g} \\text{{ {time_unit}}}",
                step_details=[
                    {"latex": f"{v1:g}(t + {delay:g}) = {v2:g}t", "rule": "Governing Equation"},
                    {"latex": f"{v1:g}t + {lead_dist:g} = {v2:g}t", "rule": "Distributive Property"},
                    {"latex": f"{lead_dist:g} = {delta_v:g}t", "rule": f"Subtract {v1:g}t"},
                    {"latex": f"t = {t_val:g} \\text{{ {time_unit}}}", "rule": f"Divide by {delta_v:g}"}
                ]
            ))
            curr_time += dur3

            # Scene 4: Verification & Real-World Conclusion
            dur4 = 7.5
            t_min_str = f" ({int(round(t_val * 60))} minutes)" if t_val != 1.0 else ""
            narr4 = (
                f"Plugging back into our equations: in {t_val:g} {time_unit}, {actor2} travels {v2:g} times {t_val:g}, which is {d_val:g} {dist_unit}. "
                f"{actor1} traveled for {t_val + delay:g} {time_unit} at {v1:g} {speed_unit}, also reaching {d_val:g} {dist_unit}! "
                f"The verification confirms {actor2} catches up after {t_val:g} {time_unit}{t_min_str}, at {d_val:g} {dist_unit}."
            )
            scenes.append(VideoScene(
                scene_id="conclusion",
                title="Physical Verification & Real-World Conclusion",
                phase_label="Phase 4: Physical Verification & Conclusion",
                start_time_sec=curr_time,
                duration_sec=dur4,
                narration=narr4,
                subtitles=_build_subtitles(narr4, curr_time, dur4),
                visual_type="motion_race",
                visual_params={
                    "actor1": actor1,
                    "speed1": v1,
                    "actor2": actor2,
                    "speed2": v2,
                    "meet_time": t_val,
                    "meet_distance": d_val,
                    "speed_unit": speed_unit,
                    "distance_unit": dist_unit,
                    "time_unit": time_unit,
                    "celebrate": True
                },
                latex_callout=f"\\text{{Catch-Up: }} t = {t_val:g}\\text{{ {time_unit}}}, \\quad d = {d_val:g}\\text{{ {dist_unit}}}"
            ))
            curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 2: Geometry - Right Triangle Trigonometry (Angles & Ladders)
    # ══════════════════════════════════════════════════════════════════════════════
    elif "geometry" in cat and "right_triangle_trig" in sub:
        d = float(vals.get("d", vals.get("base", vals.get("a", 2.5))))
        h = float(vals.get("h", vals.get("height", vals.get("b", 5.3613))))
        L = float(vals.get("L", vals.get("hypotenuse", vals.get("c", 5.9155))))
        theta = float(vals.get("theta", 65.0))
        area = float(vals.get("A", 0.5 * d * h))
        unit = next((v.unit for v in model.variables if v.unit and v.unit not in ["deg", "degrees"]), "meters")

        trig_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"forming a {int(theta)}° angle with the ground",
                concept="Angle of Elevation / Incline",
                math_translation=rf"\theta = {int(theta)}^\circ",
                latex=rf"\theta = {int(theta)}^\circ",
                explanation=f"The angle between the horizontal ground and the ladder is {int(theta)} degrees."
            ),
            EquationBuildingStep(
                source_phrase=f"base is {d:g} {unit} away from the wall",
                concept="Adjacent Side Length",
                math_translation=rf"d = {d:g} \text{{ {unit}}}",
                latex=rf"d = {d:g} \text{{ {unit}}}",
                explanation=f"The distance along the ground from the wall to the foot of the ladder is {d:g} {unit}."
            ),
            EquationBuildingStep(
                source_phrase="How high up the wall does the ladder reach?",
                concept="Trigonometric Tangent Ratio",
                math_translation=r"\tan(\theta) = \frac{\text{opposite}}{\text{adjacent}} \implies h = d \cdot \tan(\theta)",
                latex=rf"h = {d:g} \cdot \tan({int(theta)}^\circ)",
                explanation="In a right triangle, the opposite vertical side equals the adjacent base times the tangent of the angle."
            )
        ]
        all_equation_building_steps = trig_eq_steps

        # Scene 1: Situation
        dur1 = 8.0
        narr1 = (
            f"Consider a ladder leaning against a vertical wall: it forms a {int(theta)} degree angle with the ground, "
            f"and its base is situated {d:g} {unit} away from the wall. We must find how high up the wall the ladder reaches."
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Geometric Situation: Ladder Against Wall",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="geometry_pythagorean",
            visual_params={"a": d, "b": h, "c": L, "area": area, "unit": unit, "stage": "intro"},
            latex_callout=rf"\theta = {int(theta)}^\circ, \quad d = {d:g} \text{{ {unit}}}, \quad h = \, ?"
        ))
        curr_time += dur1

        # Scene 2: Setup
        dur2 = 8.0
        narr2 = (
            f"The vertical wall and horizontal ground meet at a ninety degree angle, forming a right-angled triangle. "
            f"Using trigonometry, the tangent of {int(theta)} degrees equals opposite height over adjacent distance, so h equals {d:g} times tangent of {int(theta)} degrees."
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Building the Trigonometric Equation",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="geometry_pythagorean",
            visual_params={"a": d, "b": h, "c": L, "area": area, "unit": unit, "stage": "theorem_squares", "show_equation_builder": True},
            latex_callout=rf"\tan({int(theta)}^\circ) = \frac{{h}}{{{d:g}}} \implies h = {d:g} \cdot \tan({int(theta)}^\circ)",
            equation_building_steps=trig_eq_steps
        ))
        curr_time += dur2

        # Scene 3: Solving
        dur3 = 8.5
        narr3 = (
            f"Evaluating the trigonometric tangent, tangent of {int(theta)} degrees is approximately {math.tan(math.radians(theta)):.4f}. "
            f"Multiplying by {d:g} gives the height h equals {h:.4f} {unit}. "
            f"Using cosine, the length of the ladder itself is {L:.4f} {unit}."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Trigonometric Evaluation",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="geometry_pythagorean",
            visual_params={"a": d, "b": h, "c": L, "area": area, "unit": unit, "stage": "solved"},
            latex_callout=rf"h = {d:g} \cdot {math.tan(math.radians(theta)):.4f} = {h:.4f} \text{{ {unit}}}",
            step_details=[
                {"latex": rf"\tan({int(theta)}^\circ) \approx {math.tan(math.radians(theta)):.4f}", "rule": "Trigonometric Tangent"},
                {"latex": rf"h = {d:g} \times {math.tan(math.radians(theta)):.4f} = {h:.4f} \text{{ {unit}}}", "rule": "Compute Height"},
                {"latex": rf"L = \frac{{{d:g}}}{{\cos({int(theta)}^\circ)}} = {L:.4f} \text{{ {unit}}}", "rule": "Ladder Length"},
                {"latex": rf"\sqrt{{{d:.2f}^2 + {h:.2f}^2}} = {L:.4f} \text{{ {unit}}}", "rule": "Pythagorean Verification"}
            ]
        ))
        curr_time += dur3

        # Scene 4: Conclusion
        dur4 = 7.0
        narr4 = (
            f"The ladder reaches {h:.2f} {unit} up the wall. "
            f"The full ladder measures {L:.2f} {unit}, and the right triangle's area is {area:.2f} square {unit}."
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Real-World Conclusion & Verification",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="geometry_pythagorean",
            visual_params={"a": d, "b": h, "c": L, "area": area, "unit": unit, "stage": "conclusion"},
            latex_callout=rf"h = {h:.4f} \text{{ {unit}}}, \quad L = {L:.4f} \text{{ {unit}}}, \quad A = {area:.4f} \text{{ {unit}}}^2"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 2: Geometry - Pythagorean Theorem
    # ══════════════════════════════════════════════════════════════════════════════
    elif "geometry" in cat and "pythagorean" in sub:
        a = next((float(v.value) for v in model.variables if v.symbol == "a" and v.value is not None), None)
        b_known = next((float(v.value) for v in model.variables if v.symbol == "b" and v.value is not None), None)
        c_known = next((float(v.value) for v in model.variables if v.symbol == "c" and v.value is not None), None)

        if a is None:
            a = float(vals.get("a", 0.0))
        asking_for_hyp = ("c" in model.target_variables) or (c_known is None and b_known is not None)

        if asking_for_hyp:
            b = b_known if b_known is not None else float(vals.get("b", 0.0))
            c = float(vals.get("c", math.sqrt(max(0.0, a * a + b * b))))
        else:
            c = c_known if c_known is not None else float(vals.get("c", 0.0))
            b = float(vals.get("b", b_known if b_known is not None else math.sqrt(max(0.0, c * c - a * a))))
            if a == 0.0 and c > 0.0 and b > 0.0:
                a = math.sqrt(max(0.0, c * c - b * b))

        area = float(vals.get("A", 0.5 * a * b))
        unit = _clean_length_unit(model, default="cm")
        a_s, b_s, c_s = _fmt_num(a), _fmt_num(b), _fmt_num(c)
        a2_s, b2_s, c2_s = _fmt_num(a * a), _fmt_num(b * b), _fmt_num(c * c)
        area_s = _fmt_num(area, decimals=2)

        if asking_for_hyp:
            pyth_eq_steps = [
                EquationBuildingStep(
                    source_phrase="right triangle",
                    concept="Right Angle Geometric Law",
                    math_translation="Pythagorean Theorem",
                    latex=r"a^2 + b^2 = c^2",
                    explanation="In any right triangle, the sum of the squares of the two legs equals the square of the hypotenuse."
                ),
                EquationBuildingStep(
                    source_phrase=f"legs are {a_s} {unit} and {b_s} {unit}",
                    concept="Assign Variables from Problem",
                    math_translation=f"a = {a_s}, b = {b_s}",
                    latex=rf"a = {a_s} \text{{ {unit}}}, \quad b = {b_s} \text{{ {unit}}}",
                    explanation="We assign the two perpendicular legs to variables a and b."
                ),
                EquationBuildingStep(
                    source_phrase="Find the hypotenuse",
                    concept="Formulate Equation for Hypotenuse",
                    math_translation="Substitute into c^2 = a^2 + b^2",
                    latex=rf"c^2 = {a_s}^2 + {b_s}^2 = {a2_s} + {b2_s} = {c2_s}",
                    explanation="Substituting both leg lengths directly determines the squared hypotenuse."
                )
            ]
            narr1 = (
                f"Consider this right triangle with perpendicular legs measuring {a_s} {unit} and {b_s} {unit}. "
                f"We want to determine the length of the hypotenuse c and the triangle's area."
            )
            callout1 = rf"a = {a_s}\text{{ {unit}}}, \quad b = {b_s}\text{{ {unit}}}, \quad c = \, ?"
            narr2 = (
                f"Applying the Pythagorean theorem, a squared plus b squared equals c squared. "
                f"Plugging in legs {a_s} and {b_s} gives {a_s} squared plus {b_s} squared equals c squared."
            )
            callout2 = rf"a^2 + b^2 = c^2 \implies {a_s}^2 + {b_s}^2 = c^2"
            narr3 = (
                f"Squaring the legs gives {a2_s} plus {b2_s}, which equals {c2_s}. "
                f"Taking the positive square root yields hypotenuse c equals {c_s} {unit}."
            )
            callout3 = rf"c = \sqrt{{{a2_s} + {b2_s}}} = \sqrt{{{c2_s}}} = {c_s}\text{{ {unit}}}"
            steps3 = [
                {"latex": rf"c^2 = {a_s}^2 + {b_s}^2", "rule": "Substitute Knowns"},
                {"latex": rf"c^2 = {a2_s} + {b2_s} = {c2_s}", "rule": "Compute Powers & Sum"},
                {"latex": rf"c = \sqrt{{{c2_s}}} = {c_s}\text{{ {unit}}}", "rule": "Principal Square Root"},
            ]
            callout4 = rf"c = {c_s}\text{{ {unit}}}, \quad A = \frac{{1}}{{2}}({a_s})({b_s}) = {area_s}\text{{ {unit}}}^2"
        else:
            pyth_eq_steps = [
                EquationBuildingStep(
                    source_phrase="right triangle",
                    concept="Right Angle Geometric Law",
                    math_translation="Pythagorean Theorem",
                    latex=r"a^2 + b^2 = c^2",
                    explanation="Any right triangle in Euclidean geometry obeys the relation that the sum of leg squares equals the hypotenuse square."
                ),
                EquationBuildingStep(
                    source_phrase=f"hypotenuse is {c_s} {unit} and one leg is {a_s} {unit}",
                    concept="Assign Variables from Problem",
                    math_translation=f"c = {c_s}, a = {a_s}",
                    latex=rf"c = {c_s} \text{{ {unit}}}, \quad a = {a_s} \text{{ {unit}}}",
                    explanation="We match the problem's given numbers to the hypotenuse c and known leg a."
                ),
                EquationBuildingStep(
                    source_phrase="What is the length of the other leg?",
                    concept="Formulate Equation for Missing Leg",
                    math_translation="Substitute into a^2 + b^2 = c^2",
                    latex=rf"{a_s}^2 + b^2 = {c_s}^2 \implies {a2_s} + b^2 = {c2_s}",
                    explanation="Substituting known values establishes the algebraic equation to find leg b."
                )
            ]
            narr1 = (
                f"Consider this right triangle: the hypotenuse measures {c_s} {unit}, and one known leg measures {a_s} {unit}. "
                f"We must determine the length of the unknown perpendicular leg and the enclosed area."
            )
            callout1 = rf"c = {c_s}\text{{ {unit}}}, \quad a = {a_s}\text{{ {unit}}}, \quad b = \, ?"
            narr2 = (
                f"To build our equation from the question: 'right triangle' invokes the Pythagorean theorem, a squared plus b squared equals c squared. "
                f"We plug in the known hypotenuse of {c_s} and leg of {a_s} to get {a_s} squared plus b squared equals {c_s} squared."
            )
            callout2 = rf"a^2 + b^2 = c^2 \implies {a_s}^2 + b^2 = {c_s}^2"
            narr3 = (
                f"We square the known values: {a2_s} plus b squared equals {c2_s}. "
                f"Subtracting {a2_s} leaves b squared equals {b2_s}. "
                f"Taking the principal square root gives the missing leg b equals {b_s} {unit}."
            )
            callout3 = rf"b = \sqrt{{{c2_s} - {a2_s}}} = {b_s}\text{{ {unit}}}"
            steps3 = [
                {"latex": rf"{a_s}^2 + b^2 = {c_s}^2", "rule": "Substitute Knowns"},
                {"latex": rf"{a2_s} + b^2 = {c2_s}", "rule": "Compute Powers"},
                {"latex": rf"b^2 = {b2_s}", "rule": f"Subtract {a2_s}"},
                {"latex": rf"b = {b_s}\text{{ {unit}}}", "rule": "Square Root"}
            ]
            callout4 = rf"b = {b_s}\text{{ {unit}}}, \quad A = \frac{{1}}{{2}}({a_s})({b_s}) = {area_s}\text{{ {unit}}}^2"

        all_equation_building_steps = pyth_eq_steps
        base_vp = {"a": a, "b": b, "c": c, "area": area, "unit": unit, "asking_for_hyp": asking_for_hyp}

        # Scene 1: Situation
        dur1 = 8.0
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Geometric Situation: Right Triangle",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="geometry_pythagorean",
            visual_params={**base_vp, "stage": "intro"},
            latex_callout=callout1
        ))
        curr_time += dur1

        # Scene 2: Setup
        dur2 = 8.0
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Building the Equation from the Question",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="geometry_pythagorean",
            visual_params={**base_vp, "stage": "theorem_squares", "show_equation_builder": True},
            latex_callout=callout2,
            equation_building_steps=pyth_eq_steps
        ))
        curr_time += dur2

        # Scene 3: Solving
        dur3 = 8.5
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Algebraic Resolution",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="geometry_pythagorean",
            visual_params={**base_vp, "stage": "solved"},
            latex_callout=callout3,
            step_details=steps3
        ))
        curr_time += dur3

        # Scene 4: Conclusion
        dur4 = 7.0
        narr4 = (
            f"With both perpendicular legs known as {a_s} and {b_s} {unit} and hypotenuse {c_s} {unit}, "
            f"the triangle's area is one-half base times height, which equals exactly {area_s} square {unit}. "
            f"The geometric proof is complete and fully verified."
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Area Calculation & Real-World Conclusion",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="geometry_pythagorean",
            visual_params={**base_vp, "stage": "conclusion"},
            latex_callout=callout4
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 3: Geometry - Rectangle Perimeter & Area (strictly rectangles!)
    # ══════════════════════════════════════════════════════════════════════════════
    elif "geometry" in cat and (
        "rectangle" in sub
        or sub == "perimeter_and_area"
        or ("perimeter" in sub and not any(s in sub for s in ("cylinder", "circle", "sphere", "cone")))
    ):
        l_val = float(vals.get("l", 15.0))
        w_val = float(vals.get("w", 12.0))
        if w_val > l_val:
            l_val, w_val = w_val, l_val
        p_val = 2 * (l_val + w_val)
        a_val = l_val * w_val
        unit = next((v.unit for v in model.variables if v.symbol in ["l", "w", "P"] and v.unit), "meters")

        rect_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"perimeter of {int(p_val)} {unit}",
                concept="Perimeter Formula",
                math_translation=f"2(length + width) = {int(p_val)}",
                latex=rf"2(l + w) = {int(p_val)} \implies l + w = {int(p_val/2)}",
                explanation=f"Perimeter is the sum of all 4 outer border edges, giving 2 lengths plus 2 widths equals {int(p_val)} {unit}."
            ),
            EquationBuildingStep(
                source_phrase=f"area of {int(a_val)} square {unit}",
                concept="Area Formula",
                math_translation=f"length × width = {int(a_val)}",
                latex=rf"l \cdot w = {int(a_val)}",
                explanation=f"The enclosed area of any rectangle is the product of its length and width in square {unit}."
            ),
            EquationBuildingStep(
                source_phrase="Find its length and width",
                concept="Substitution into Quadratic",
                math_translation=f"Substitute l = {int(p_val/2)} - w into Area",
                latex=rf"({int(p_val/2)} - w)w = {int(a_val)} \implies w^2 - {int(p_val/2)}w + {int(a_val)} = 0",
                explanation="Substituting the perimeter expression into the area relationship yields a single-variable quadratic."
            )
        ]
        all_equation_building_steps = rect_eq_steps

        dur1 = 8.0
        narr1 = (
            f"We are analyzing a rectangular boundary with perimeter of {int(p_val)} {unit} "
            f"and an enclosed area of {int(a_val)} square {unit}. What are the exact length and width of the plot?"
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Geometric Situation: Rectangular Plot",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="geometry_rectangle",
            visual_params={"length": l_val, "width": w_val, "perimeter": p_val, "area": a_val, "unit": unit},
            latex_callout=f"P = {int(p_val)}\\text{{ {unit}}}, \\quad A = {int(a_val)}\\text{{ {unit}}}^2"
        ))
        curr_time += dur1

        dur2 = 8.0
        narr2 = (
            f"Let's see how each phrase builds an equation: "
            f"'Perimeter of {int(p_val)} {unit}' gives 2 times length plus width equals {int(p_val)}, so length plus width equals {int(p_val/2)}. "
            f"'Area of {int(a_val)}' gives length times width equals {int(a_val)}. "
            f"Substituting length as {int(p_val/2)} minus width builds the quadratic equation: w squared minus {int(p_val/2)}w plus {int(a_val)} equals 0!"
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Building the Equation from the Question",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="geometry_rectangle",
            visual_params={"length": l_val, "width": w_val, "perimeter": p_val, "area": a_val, "unit": unit, "show_equation_builder": True},
            latex_callout=f"l + w = {int(p_val/2)}, \\quad l \\times w = {int(a_val)}",
            equation_building_steps=rect_eq_steps
        ))
        curr_time += dur2

        dur3 = 9.0
        narr3 = (
            f"Expressing length as {int(p_val/2)} minus width, we substitute into the area equation to form a quadratic: "
            f"w squared minus {int(p_val/2)}w plus {int(a_val)} equals zero. "
            f"Factoring this yields width equals {int(w_val)} {unit} and length equals {int(l_val)} {unit}."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Quadratic Resolution",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="geometry_rectangle",
            visual_params={"length": l_val, "width": w_val, "perimeter": p_val, "area": a_val, "unit": unit, "solved": True},
            latex_callout=f"w = {int(w_val)} \\text{{ {unit}}}, \\quad l = {int(l_val)} \\text{{ {unit}}}",
            step_details=[
                {"latex": f"2(l + w) = {int(p_val)} \\implies l = {int(p_val/2)} - w", "rule": "Perimeter Isolation"},
                {"latex": f"({int(p_val/2)} - w)w = {int(a_val)}", "rule": "Area Substitution"},
                {"latex": f"w^2 - {int(p_val/2)}w + {int(a_val)} = 0", "rule": "Standard Quadratic Form"},
                {"latex": f"(w - {int(w_val)})(w - {int(l_val)}) = 0", "rule": "Factoring Solution"}
            ]
        ))
        curr_time += dur3

        dur4 = 7.0
        narr4 = (
            f"We verify the dimensions: length {int(l_val)} {unit} by width {int(w_val)} {unit} gives a perimeter of "
            f"2 times {int(l_val+w_val)}, which is {int(p_val)} {unit}, and an area of {int(l_val*w_val)} square {unit}. Verified!"
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Verification & Real-World Dimensions",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="geometry_rectangle",
            visual_params={"length": l_val, "width": w_val, "perimeter": p_val, "area": a_val, "unit": unit, "celebrate": True},
            latex_callout=f"\\text{{Dimensions: }} {int(l_val)}\\text{{ {unit}}} \\times {int(w_val)}\\text{{ {unit}}}"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 4: Work Rate / Pipes
    # ══════════════════════════════════════════════════════════════════════════════
    elif "work" in cat or "rate" in cat or sub in ["work_rate", "combined_work", "pipes_tank"]:
        t1 = 4.0
        t2 = 6.0
        for v in model.variables:
            if v.value and v.symbol in ["t_1", "t1", "a", "A", "w1"]:
                t1 = float(v.value)
            elif v.value and v.symbol in ["t_2", "t2", "b", "B", "w2"]:
                t2 = float(v.value)
        t_comb = float(vals.get("T", vals.get("t", (t1 * t2) / (t1 + t2))))
        unit = next((v.unit for v in model.variables if v.symbol in ["T", "t_1", "t_2"] and v.unit), "hours")
        rate_time_unit = unit[:-1] if unit.endswith('s') else unit

        work_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"Worker A can complete a job alone in {int(t1)} {unit}",
                concept="Worker A Production Rate",
                math_translation=f"Rate_A = 1/{int(t1)} job/{rate_time_unit}",
                latex=rf"R_A = \frac{{1}}{{{int(t1)}}}",
                explanation=f"Completing 1 entire job in {int(t1)} {unit} means completing 1/{int(t1)} of the job each {rate_time_unit}."
            ),
            EquationBuildingStep(
                source_phrase=f"Worker B can complete the same job alone in {int(t2)} {unit}",
                concept="Worker B Production Rate",
                math_translation=f"Rate_B = 1/{int(t2)} job/{rate_time_unit}",
                latex=rf"R_B = \frac{{1}}{{{int(t2)}}}",
                explanation=f"Worker B accomplishes 1/{int(t2)} of the entire job per {rate_time_unit}."
            ),
            EquationBuildingStep(
                source_phrase="How long will it take if they work together?",
                concept="Harmonic Rate Addition Law",
                math_translation="Rate_A + Rate_B = 1/T",
                latex=rf"\frac{{1}}{{{int(t1)}}} + \frac{{1}}{{{int(t2)}}} = \frac{{1}}{{T}}",
                explanation="When working together simultaneously, their outputs add up to finish 1 job in time T."
            )
        ]
        all_equation_building_steps = work_eq_steps

        dur1 = 8.0
        narr1 = (
            f"Imagine a job or water tank: Worker A completes the entire task alone in {int(t1)} {unit}, "
            f"while Worker B completes it alone in {int(t2)} {unit}. Working simultaneously, how long until the job is done?"
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Real-World Situation: Shared Task & Flow Rates",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="work_rate",
            visual_params={"t1": t1, "t2": t2, "t_comb": t_comb, "unit": unit, "actor1": "Worker A", "actor2": "Worker B"},
            latex_callout=f"t_1 = {int(t1)}\\text{{ {unit}}}, \\quad t_2 = {int(t2)}\\text{{ {unit}}}"
        ))
        curr_time += dur1

        dur2 = 8.0
        narr2 = (
            f"Here is how we build the work equation: "
            f"'Worker A alone in {int(t1)} {unit}' translates to a rate of 1/{int(t1)} per {rate_time_unit}. "
            f"'Worker B alone in {int(t2)} {unit}' gives a rate of 1/{int(t2)}. "
            f"'Working together' means their rates add directly: 1/{int(t1)} plus 1/{int(t2)} equals 1 over T, our combined time!"
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Building the Equation from the Question",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="work_rate",
            visual_params={"t1": t1, "t2": t2, "t_comb": t_comb, "unit": unit, "show_equation_builder": True},
            latex_callout=f"\\frac{{1}}{{{int(t1)}}} + \\frac{{1}}{{{int(t2)}}} = \\frac{{1}}{{T}}",
            equation_building_steps=work_eq_steps
        ))
        curr_time += dur2

        dur3 = 8.5
        narr3 = (
            f"Adding the rates together and solving gives T equals {t_comb:.2f} {unit}."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Harmonic Resolution",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="work_rate",
            visual_params={"t1": t1, "t2": t2, "t_comb": t_comb, "unit": unit, "solved": True},
            latex_callout=f"T = \\frac{{{int(t1*t2)}}}{{{int(t1+t2)}}} = {t_comb:.2f} \\text{{ {unit}}}",
            step_details=[
                {"latex": f"\\frac{{1}}{{{int(t1)}}} + \\frac{{1}}{{{int(t2)}}} = \\frac{{1}}{{T}}", "rule": "Work Rate Equation"},
                {"latex": f"T = {t_comb:.2f} \\text{{ {unit}}}", "rule": "Combined Solution"}
            ]
        ))
        curr_time += dur3

        dur4 = 7.0
        narr4 = (
            f"Working as a team, Worker A and Worker B finish the entire task in {t_comb:.2f} {unit}. All constraints are confirmed."
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Verification & Team Completion",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="work_rate",
            visual_params={"t1": t1, "t2": t2, "t_comb": t_comb, "unit": unit, "celebrate": True},
            latex_callout=f"T = {t_comb:.2f} \\text{{ {unit}}}"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 5: Linear Systems (Tickets, Balances, Mixtures)
    # ══════════════════════════════════════════════════════════════════════════════
    elif "linear" in cat or "system" in cat or sub in ["tickets", "two_variables", "mixture"]:
        x_val = float(vals.get("x", 0.0))
        y_val = float(vals.get("y", 0.0))
        total_items = int(next((float(v.value) for v in model.variables if v.symbol == "N_{tot}" and v.value is not None), x_val + y_val))
        total_cost = int(next((float(v.value) for v in model.variables if v.symbol == "V_{tot}" and v.value is not None), 0))
        c1 = float(model.entities[0].properties.get("unit_cost", 0.0)) if len(model.entities) >= 1 and "unit_cost" in model.entities[0].properties else 0.0
        c2 = float(model.entities[1].properties.get("unit_cost", 0.0)) if len(model.entities) >= 2 and "unit_cost" in model.entities[1].properties else 0.0

        item_unit = next((v.unit for v in model.variables if v.symbol in ["x", "y", "N_{tot}"] and v.unit), "tickets")
        currency_unit = next((v.unit for v in model.variables if v.symbol == "V_{tot}" and v.unit), "USD")
        currency_sym = "$" if currency_unit == "USD" else ("€" if currency_unit == "EUR" else ("£" if currency_unit == "GBP" else ("₪" if currency_unit == "ILS" else "$")))

        linear_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"sold {total_items} {item_unit}",
                concept="Quantity Conservation",
                math_translation=f"first_{item_unit} + second_{item_unit} = total",
                latex=rf"x + y = {total_items}",
                explanation=f"Assigning x for first type and y for second type gives x plus y equals {total_items} {item_unit}."
            ),
            EquationBuildingStep(
                source_phrase=f"First type costs {currency_sym}{int(c1)} and second type costs {currency_sym}{int(c2)}",
                concept="Monetary Contribution Rate",
                math_translation=f"{currency_sym}{int(c1)} each + {currency_sym}{int(c2)} each",
                latex=rf"\text{{Revenue}} = {int(c1)}x + {int(c2)}y",
                explanation=f"Each first item contributes {currency_sym}{int(c1)} and each second item contributes {currency_sym}{int(c2)}."
            ),
            EquationBuildingStep(
                source_phrase=f"total of {currency_sym}{total_cost}",
                concept="Total Budget Equation",
                math_translation=f"Combined value equals {currency_sym}{total_cost}",
                latex=rf"{int(c1)}x + {int(c2)}y = {total_cost}",
                explanation=f"Equating total earnings to recorded amount gives our second linear equation in {currency_unit}."
            )
        ]
        all_equation_building_steps = linear_eq_steps

        dur1 = 8.0
        narr1 = (
            f"Here is the scenario: a total of {total_items} {item_unit} were sold for a total value of {currency_sym}{total_cost}. "
            f"Type 1 costs {currency_sym}{int(c1)}, while Type 2 costs {currency_sym}{int(c2)}. How many of each were sold?"
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Real-World Scenario: Two Linear Classes",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="linear_balance",
            visual_params={"x": x_val, "y": y_val, "c1": c1, "c2": c2, "total_items": total_items, "total_cost": total_cost, "currency_sym": currency_sym, "currency_unit": currency_unit, "item_unit": item_unit},
            latex_callout=f"\\text{{Total: }} {total_items} \\text{{ {item_unit}}}, \\quad \\text{{Value: }} {currency_sym}{total_cost}"
        ))
        curr_time += dur1

        dur2 = 8.0
        narr2 = (
            f"To build the system of equations from the question text: "
            f"Total count of {item_unit} means x plus y equals {total_items}. "
            f"Individual costs give {int(c1)}x plus {int(c2)}y for total financial value. "
            f"Equating this to {currency_sym}{total_cost} gives our complete 2 by 2 linear system!"
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Building the Equations from the Question",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="linear_balance",
            visual_params={"x": x_val, "y": y_val, "c1": c1, "c2": c2, "total_items": total_items, "total_cost": total_cost, "currency_sym": currency_sym, "currency_unit": currency_unit, "item_unit": item_unit, "show_equation_builder": True},
            latex_callout=f"\\begin{{cases}} x + y = {total_items} \\\\ {int(c1)}x + {int(c2)}y = {total_cost} \\end{{cases}}",
            equation_building_steps=linear_eq_steps
        ))
        curr_time += dur2

        dur3 = 8.5
        narr3 = (
            f"Multiplying the first equation by {int(c1)} gives {int(c1)}x plus {int(c1)}y equals {int(c1*total_items)}. "
            f"Subtracting this from the second equation eliminates x, leaving {int(c2 - c1)}y equals {int(total_cost - c1*total_items)}, "
            f"so y equals {int(y_val)} {item_unit}, and x equals {int(x_val)} {item_unit}."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Elimination",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="linear_balance",
            visual_params={"x": x_val, "y": y_val, "c1": c1, "c2": c2, "total_items": total_items, "total_cost": total_cost, "currency_sym": currency_sym, "currency_unit": currency_unit, "item_unit": item_unit, "solved": True},
            latex_callout=f"x = {int(x_val)}, \\quad y = {int(y_val)}",
            step_details=[
                {"latex": f"{int(c1)}x + {int(c2)}y = {total_cost}", "rule": "Cost Equation"},
                {"latex": f"-({int(c1)}x + {int(c1)}y = {int(c1*total_items)})", "rule": f"Multiply 1st eq by {int(c1)}"},
                {"latex": f"{int(c2 - c1)}y = {int(total_cost - c1*total_items)} \\implies y = {int(y_val)}", "rule": "Elimination"},
                {"latex": f"x = {total_items} - {int(y_val)} = {int(x_val)}", "rule": "Back Substitution"}
            ]
        ))
        curr_time += dur3

        dur4 = 7.0
        narr4 = (
            f"Checking the solution: {int(x_val)} {item_unit} at {currency_sym}{int(c1)} plus {int(y_val)} at {currency_sym}{int(c2)} "
            f"equals exactly {currency_sym}{total_cost}. The linear system is uniquely resolved!"
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Verification & Final Count",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="linear_balance",
            visual_params={"x": x_val, "y": y_val, "c1": c1, "c2": c2, "total_items": total_items, "total_cost": total_cost, "currency_sym": currency_sym, "currency_unit": currency_unit, "item_unit": item_unit, "celebrate": True},
            latex_callout=f"{int(x_val)} \\text{{ Type 1}}, \\quad {int(y_val)} \\text{{ Type 2 {item_unit}}}"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 6: Optimization & Extremum Problems (Calculus, Function & Derivative)
    # ══════════════════════════════════════════════════════════════════════════════
    elif ("optimization" in cat or "quadratic" in cat or "calculus" in cat) and (
        "product" in sub or "number" in sub or "optimization" in sub or "extremum" in sub or "extrema" in sub
        or "box" in sub
        or any(w in question.lower() for w in ["extremum", "minimal", "maximal", "maximum", "minimum", "optimize", "least product", "greatest product", "box", "open-topped"])
    ):
        is_box = sub == "box_volume_optimization" or any(w in question.lower() for w in ["open-topped", "open top", "without a lid", "box with a square base", "box with square base"])
        diff = next((float(v.value) for v in model.variables if v.symbol in ["d", "diff"] and v.value is not None), 8.0)
        total_sum = next((float(v.value) for v in model.variables if v.symbol in ["s", "sum", "perimeter", "P"] and v.value is not None), None)

        is_min = not any(w in question.lower() for w in ["maximal", "maximum", "largest", "greatest", "maximize"])
        opt_term = "Minimal" if is_min else "Maximal"
        p_sub = r"\min" if is_min else r"\max"

        if is_box:
            S = float(vals.get("S", next((float(v.value) for v in model.variables if v.symbol == "S" and v.value is not None), 0.0)))
            is_open = not any(w in question.lower() for w in ["closed box", "with a lid", "top and bottom", "with lid"])
            div_factor = 3.0 if is_open else 6.0
            side_coeff = 3 if is_open else 6
            base_coeff = 1 if is_open else 2
            x_val = float(vals.get("x", (S / div_factor)**0.5))
            h_val = float(vals.get("h", (S - base_coeff * (x_val**2)) / (4.0 * x_val)))
            p_val = float(vals.get("V", (x_val**2) * h_val))
            y_val = h_val
            a3_coeff = -0.25 if is_open else -0.5
            a_coeff = 0.0
            b_coeff = S / 4.0
            c_coeff = 0.0
            func_name = "V"
            func_str = f"V(x) = {S/4:g}x - {abs(a3_coeff):g}x^3"
            deriv_str = f"V'(x) = {S/4:g} - {3*abs(a3_coeff):g}x^2"
            tangent_str = f"V'({x_val:g}) = 0"
            first_phrase = f"total surface area of material is limited to {S:g} cm²"
            first_math = f"x^2 + 4xh = {S:g}" if is_open else f"2x^2 + 4xh = {S:g}"
            obj_phrase = "maximize volume V(x) = x²h"
            obj_math = f"V(x) = x^2 \\cdot \\frac{{{S:g} - {'' if is_open else '2'}x^2}}{{4x}} = {S/4:g}x - {abs(a3_coeff):g}x^3"
            deriv_math = rf"\frac{{dV}}{{dx}} = {S/4:g} - {3*abs(a3_coeff):g}x^2 = 0 \implies x = {x_val:g}\text{{ cm}}"
            opt_term = "Maximal"
            is_min = False
        elif total_sum is not None and not is_min:
            a3_coeff = 0.0
            a_coeff = -1.0
            b_coeff = total_sum
            c_coeff = 0.0
            x_val = float(vals.get("x", total_sum / 2.0))
            y_val = float(vals.get("y", total_sum - x_val))
            p_val = float(vals.get("P", vals.get("A", x_val * y_val)))
            func_name = "P"
            func_str = f"P(x) = -x^2 + {b_coeff:g}x"
            deriv_str = f"P'(x) = -2x + {b_coeff:g}"
            tangent_str = f"P'({x_val:g}) = 0"
            first_phrase = f"two numbers whose sum is {total_sum:g}"
            first_math = f"y = {total_sum:g} - x"
            obj_phrase = "whose product is maximal"
            obj_math = f"P(x) = x({total_sum:g} - x) = -x^2 + {total_sum:g}x"
            deriv_math = rf"\frac{{dP}}{{dx}} = -2x + {total_sum:g} = 0 \implies x = {x_val:g}"
        else:
            a3_coeff = 0.0
            a_coeff = 1.0 if is_min else -1.0
            b_coeff = diff
            c_coeff = 0.0
            x_val = float(vals.get("x", -diff / 2.0))
            y_val = float(vals.get("y", x_val + diff))
            p_val = float(vals.get("P", x_val * y_val))
            func_name = "P"
            sign_str = "+" if b_coeff >= 0 else "-"
            func_str = f"P(x) = x^2 {sign_str} {abs(b_coeff):g}x" if a_coeff > 0 else f"P(x) = -x^2 {sign_str} {abs(b_coeff):g}x"
            deriv_sign = "+" if b_coeff >= 0 else "-"
            deriv_str = f"P'(x) = 2x {deriv_sign} {abs(b_coeff):g}" if a_coeff > 0 else f"P'(x) = -2x {deriv_sign} {abs(b_coeff):g}"
            tangent_str = f"P'({x_val:g}) = 0"
            first_phrase = f"one number is {diff:g} greater than the other"
            first_math = f"y = x + {diff:g}"
            obj_phrase = f"whose product is {opt_term.lower()}"
            obj_math = f"P(x) = x(x + {diff:g}) = x^2 + {diff:g}x"
            deriv_math = rf"\frac{{dP}}{{dx}} = 2x + {diff:g} = 0 \implies x = {x_val:g}"

        opt_eq_steps = [
            EquationBuildingStep(
                source_phrase=first_phrase,
                concept="Constraint Relationship",
                math_translation=first_math,
                latex=first_math,
                explanation="Expressing one variable in terms of the other establishes our constraint relation."
            ),
            EquationBuildingStep(
                source_phrase=obj_phrase,
                concept="Objective Function Formulation",
                math_translation=obj_math,
                latex=func_str,
                explanation="Substituting the constraint into the target quantity produces an objective function of a single independent variable x."
            ),
            EquationBuildingStep(
                source_phrase=f"Find the optimal value to make the quantity {opt_term.lower()}",
                concept="Calculus First Derivative Optimization",
                math_translation=f"{func_name}'(x) = 0",
                latex=deriv_math,
                explanation="The stationary point where the instantaneous derivative equals zero identifies the critical extremum."
            )
        ]
        all_equation_building_steps = opt_eq_steps

        # Scene 1: Physical Situation & Function Framing
        dur1 = 8.5
        if is_box:
            title1 = "Box Geometry & Surface Area Limit"
            narr1 = (
                f"We seek to build an {'open-topped' if is_open else 'closed'} box with a square base of side x and height h. "
                f"The material surface area is limited to exactly {S:g} square centimeters, and our mathematical goal is to find the dimensions that maximize volume."
            )
            latex1 = rf"{first_math}, \quad V = x^2 h"
        else:
            title1 = f"The Optimization Goal: {opt_term} Product"
            narr1 = (
                f"Here is the optimization problem: we seek two numbers constrained such that {first_phrase}. "
                f"Our mathematical goal is to find the exact pair of values that makes their product {opt_term.lower()}."
            )
            latex1 = rf"{first_math}, \quad P = x \cdot y"

        scenes.append(VideoScene(
            scene_id="situation",
            title=title1,
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="extremum_graph",
            visual_params={
                "func_name": func_name,
                "a3": a3_coeff,
                "a": a_coeff,
                "b": b_coeff,
                "c": c_coeff,
                "x_crit": x_val,
                "y_crit": p_val,
                "is_min": is_min,
                "diff": diff if not is_box else None,
                "func_latex": func_str,
                "deriv_latex": deriv_str,
                "tangent_slope_latex": tangent_str,
                "show_derivative": False,
                "show_tangent": False,
                "show_critical_point": False,
                "extrema_type": f"Global {opt_term}"
            },
            latex_callout=latex1
        ))
        curr_time += dur1

        # Scene 2: Objective Function Curve & Model Setup
        dur2 = 9.0
        if is_box:
            title2 = "Formulating Single-Variable Volume Function V(x)"
            narr2 = (
                f"Expressing height h in terms of base side x gives h = ({S:g} - {'x²' if is_open else '2x²'}) / 4x. "
                f"Substituting into volume gives the cubic function {func_str}. Plotting V(x) reveals a clear maximum peak."
            )
        else:
            title2 = "Plotting the Objective Function Parabola"
            narr2 = (
                f"Translating the question yields the single-variable objective function {func_str}. "
                f"Plotting this function generates a parabola whose vertex marks the absolute extremum of the problem."
            )

        scenes.append(VideoScene(
            scene_id="model_setup",
            title=title2,
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="extremum_graph",
            visual_params={
                "func_name": func_name,
                "a3": a3_coeff,
                "a": a_coeff,
                "b": b_coeff,
                "c": c_coeff,
                "x_crit": x_val,
                "y_crit": p_val,
                "is_min": is_min,
                "diff": diff if not is_box else None,
                "func_latex": func_str,
                "deriv_latex": deriv_str,
                "tangent_slope_latex": tangent_str,
                "show_derivative": True,
                "show_tangent": False,
                "show_critical_point": False,
                "show_equation_builder": True,
                "extrema_type": f"Global {opt_term}"
            },
            latex_callout=func_str,
            equation_building_steps=opt_eq_steps
        ))
        curr_time += dur2

        # Scene 3: Derivative & Tangent Line Optimization
        dur3 = 9.5
        if is_box:
            d2_val = -(side_coeff / 2.0) * x_val
            title3 = "Calculus First Derivative Optimization"
            narr3 = (
                f"To pinpoint the extremum, we differentiate: {deriv_str}. "
                f"Setting the derivative to zero locates the horizontal tangent at x = {x_val:g} cm. "
                f"The second derivative is {d2_val:g} < 0, confirming a strict global maximum."
            )
            step_details3 = [
                {"latex": func_str, "rule": "Objective Function"},
                {"latex": deriv_str, "rule": "First Derivative (Tangent Slope)"},
                {"latex": rf"\frac{{dV}}{{dx}} = 0 \implies x = {x_val:g}\text{{ cm}}", "rule": "Stationary Point (Slope = 0)"},
                {"latex": rf"\frac{{d^2V}}{{dx^2}} = {d2_val:g} < 0 \implies \text{{Global Maximum}}", "rule": "Second Derivative Test"}
            ]
            latex3 = rf"\frac{{dV}}{{dx}} = 0 \implies x = {x_val:g}\text{{ cm}}"
        else:
            second_deriv = 2 * a_coeff
            test_conclusion = "strictly positive, confirming a global minimum" if second_deriv > 0 else "strictly negative, confirming a global maximum"
            title3 = "Differentiating & Finding the Stationary Vertex"
            narr3 = (
                f"To pinpoint the extremum, we differentiate: {deriv_str}. "
                f"The derivative gives the slope of the tangent line. Setting the derivative to zero locates the horizontal tangent where slope equals zero, at x = {x_val:g}. "
                f"The second derivative is {second_deriv:g}, which is {test_conclusion}."
            )
            step_details3 = [
                {"latex": func_str, "rule": "Objective Function"},
                {"latex": deriv_str, "rule": "First Derivative (Tangent Slope)"},
                {"latex": rf"\frac{{dP}}{{dx}} = 0 \implies x = {x_val:g}", "rule": "Stationary Point (Slope = 0)"},
                {"latex": rf"\frac{{d^2P}}{{dx^2}} = {second_deriv:g} \implies \text{{{opt_term}}}", "rule": "Second Derivative Test"}
            ]
            latex3 = rf"\frac{{dP}}{{dx}} = 0 \implies x = {x_val:g}"

        scenes.append(VideoScene(
            scene_id="solving",
            title=title3,
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="extremum_graph",
            visual_params={
                "func_name": func_name,
                "a3": a3_coeff,
                "a": a_coeff,
                "b": b_coeff,
                "c": c_coeff,
                "x_crit": x_val,
                "y_crit": p_val,
                "is_min": is_min,
                "diff": diff if not is_box else None,
                "func_latex": func_str,
                "deriv_latex": deriv_str,
                "tangent_slope_latex": tangent_str,
                "show_derivative": True,
                "show_tangent": True,
                "show_critical_point": True,
                "animate_tangent": True,
                "extrema_type": f"Global {opt_term}"
            },
            latex_callout=latex3,
            step_details=step_details3
        ))
        curr_time += dur3

        # Scene 4: Verification & Extremum Conclusion
        dur4 = 8.5
        if is_box:
            title4 = "Optimal Dimensions & Maximum Volume"
            narr4 = (
                f"With base side length x = {x_val:g} cm and height h = {h_val:g} cm, "
                f"the maximum volume obtained is exactly {p_val:g} cubic centimeters. "
                f"The visual graph and horizontal tangent at the peak confirm the optimal mathematical solution!"
            )
            latex4 = rf"x = {x_val:g}\text{{ cm}}, \quad h = {h_val:g}\text{{ cm}}, \quad V_{{\max}} = {p_val:g}\text{{ cm}}^3"
        else:
            title4 = "Verified Optimal Extremum Solution"
            narr4 = (
                f"With x = {x_val:g}, our second value is y = {y_val:g}. "
                f"Their {opt_term.lower()} product is ({x_val:g}) × ({y_val:g}) = {p_val:g}. "
                f"The visual graph, derivative zero-intercept, and horizontal tangent all confirm the optimal mathematical solution!"
            )
            latex4 = rf"x = {x_val:g}, \quad y = {y_val:g}, \quad P_{{{p_sub}}} = {p_val:g}"

        scenes.append(VideoScene(
            scene_id="conclusion",
            title=title4,
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="extremum_graph",
            visual_params={
                "func_name": func_name,
                "a3": a3_coeff,
                "a": a_coeff,
                "b": b_coeff,
                "c": c_coeff,
                "x_crit": x_val,
                "y_crit": p_val,
                "is_min": is_min,
                "diff": diff if not is_box else None,
                "func_latex": func_str,
                "deriv_latex": deriv_str,
                "tangent_slope_latex": tangent_str,
                "show_derivative": True,
                "show_tangent": True,
                "show_critical_point": True,
                "celebrate": True,
                "extrema_type": f"Global {opt_term}"
            },
            latex_callout=latex4
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 7: Mixture & Chemical Concentration (Dual Solutions & Blending)
    # ══════════════════════════════════════════════════════════════════════════════
    elif "mixture" in cat or "concentration" in cat or sub in ["concentration_mix", "mixture", "alloy"]:
        c1 = 0.0
        c2 = 0.0
        c_final = 0.0
        v_total = 0.0
        for v in model.variables:
            sym = v.symbol.lower()
            name = v.name.lower()
            if "1" in sym or "first" in name:
                if "%" in (v.unit or "") or "concentration" in name:
                    c1 = float(v.value or c1)
            elif "2" in sym or "second" in name:
                if "%" in (v.unit or "") or "concentration" in name:
                    c2 = float(v.value or c2)
            elif "final" in name or "result" in name or "f" in sym:
                if "%" in (v.unit or "") or "concentration" in name:
                    c_final = float(v.value or c_final)
            if "total" in name or "volume" in name:
                v_total = float(v.value or v_total)

        v1 = float(vals.get("x", vals.get("v1", 0.0)))
        v2 = float(vals.get("y", vals.get("v2", max(0.0, v_total - v1))))
        unit = "L"

        mix_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"mix two solutions to obtain {v_total:g} {unit}",
                concept="Total Volume Conservation",
                math_translation=f"V_1 + V_2 = {v_total:g}",
                latex=rf"V_1 + V_2 = {v_total:g}",
                explanation="The total volume of the blended liquid is simply the sum of the two constituent volumes."
            ),
            EquationBuildingStep(
                source_phrase=f"{c1:g}% solution mixed with {c2:g}% to get {c_final:g}%",
                concept="Pure Solute Mass Conservation",
                math_translation=f"{c1/100:g} V_1 + {c2/100:g} V_2 = {c_final/100:g}({v_total:g})",
                latex=rf"{c1/100:g} V_1 + {c2/100:g} V_2 = {c_final/100:g} \cdot {v_total:g}",
                explanation="The pure active chemical mass in each beaker combines without loss into the final container."
            ),
            EquationBuildingStep(
                source_phrase="How much of each solution must be used?",
                concept="Linear System of Conservation Equations",
                math_translation="Solve for V1 and V2",
                latex=rf"V_1 = {v1:g} \text{{ {unit}}}, \quad V_2 = {v2:g} \text{{ {unit}}}",
                explanation="Solving by substitution determines the precise quantity needed from each stock solution."
            )
        ]
        all_equation_building_steps = mix_eq_steps

        # Scene 1: Situation
        dur1 = 8.0
        narr1 = (
            f"We need to mix two liquids: a {c1:g}% concentration solution and a {c2:g}% solution, "
            f"to produce {v_total:g} {unit} of a {c_final:g}% mixture. How much of each solution is required?"
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Real-World Situation: Two Chemical Solutions",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="mixture_beakers",
            visual_params={"c1": c1, "v1": v1, "c2": c2, "v2": v2, "c_final": c_final, "v_total": v_total, "unit": unit},
            latex_callout=rf"C_1 = {c1:g}\%, \quad C_2 = {c2:g}\%, \quad C_f = {c_final:g}\%"
        ))
        curr_time += dur1

        # Scene 2: Equation Building
        dur2 = 8.5
        narr2 = (
            f"Setting up our conservation laws: first, total volume is V1 plus V2 equals {v_total:g} {unit}. "
            f"Second, active solute conservation gives {c1/100:g}V1 plus {c2/100:g}V2 equals {c_final/100:g} times {v_total:g}."
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Translating Volume & Solute Conservation",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="mixture_beakers",
            visual_params={"c1": c1, "v1": v1, "c2": c2, "v2": v2, "c_final": c_final, "v_total": v_total, "unit": unit, "show_equation_builder": True},
            latex_callout=rf"V_1 + V_2 = {v_total:g}, \quad {c1/100:g}V_1 + {c2/100:g}V_2 = {c_final/100:g}({v_total:g})",
            equation_building_steps=mix_eq_steps
        ))
        curr_time += dur2

        # Scene 3: Solving
        dur3 = 9.0
        narr3 = (
            f"Substituting V2 = {v_total:g} - V1 into the solute equation and solving: "
            f"we determine that V1 equals {v1:g} {unit}, and V2 equals {v2:g} {unit}."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Algebraic Substitution",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="mixture_beakers",
            visual_params={"c1": c1, "v1": v1, "c2": c2, "v2": v2, "c_final": c_final, "v_total": v_total, "unit": unit, "pouring": True},
            latex_callout=rf"V_1 = {v1:g}\text{{ {unit}}}, \quad V_2 = {v2:g}\text{{ {unit}}}",
            step_details=[
                {"latex": rf"V_2 = {v_total:g} - V_1", "rule": "Substitution"},
                {"latex": rf"{c1/100:g}V_1 + {c2/100:g}({v_total:g} - V_1) = {c_final/100*v_total:g}", "rule": "Expand"},
                {"latex": rf"V_1 = {v1:g}\text{{ {unit}}}, \quad V_2 = {v2:g}\text{{ {unit}}}", "rule": "Solve"}
            ]
        ))
        curr_time += dur3

        # Scene 4: Conclusion
        dur4 = 8.0
        narr4 = (
            f"Mixing {v1:g} {unit} of the {c1:g}% liquid with {v2:g} {unit} of the {c2:g}% liquid "
            f"yields precisely {v_total:g} {unit} at {c_final:g}% concentration. Both volume and solute balances are verified!"
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Physical Verification & Chemical Balance",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="mixture_beakers",
            visual_params={"c1": c1, "v1": v1, "c2": c2, "v2": v2, "c_final": c_final, "v_total": v_total, "unit": unit, "celebrate": True},
            latex_callout=rf"\text{{Result: }} {v1:g}\text{{ {unit} of }}{c1:g}\% + {v2:g}\text{{ {unit} of }}{c2:g}\%"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # ARCHETYPE 8: Age Relationships & Timeline Comparison
    # ══════════════════════════════════════════════════════════════════════════════
    elif "age" in cat or sub in ["age_relationship", "age_difference"]:
        actor1 = model.entities[0].name if len(model.entities) >= 1 else "Father"
        actor2 = model.entities[1].name if len(model.entities) >= 2 else "Son"
        age1 = float(vals.get("F", vals.get("x", vals.get("a", 0.0))))
        age2 = float(vals.get("S", vals.get("y", vals.get("b", 0.0))))
        diff = abs(age1 - age2) if (age1 or age2) else 0.0
        k_offset = 0.0
        mult = 1.0
        for v in model.variables:
            sym = v.symbol.lower()
            name = v.name.lower()
            if "diff" in name or "older" in name or "d" in sym:
                diff = float(v.value or diff)
            elif "future" in name or "in" in name or "k" in sym or "years" in name:
                if v.value is not None and float(v.value) < 20:
                    k_offset = float(v.value)
            elif "times" in name or "mult" in name or "ratio" in name or "m" in sym:
                mult = float(v.value or mult)

        age_eq_steps = [
            EquationBuildingStep(
                source_phrase=f"{actor1} is {int(diff)} years older than {actor2}",
                concept="Constant Age Invariance Law",
                math_translation=f"A = B + {int(diff)}",
                latex=rf"A = B + {int(diff)}",
                explanation="The age difference between two individuals remains permanently fixed throughout their entire lives."
            ),
            EquationBuildingStep(
                source_phrase=f"In {int(k_offset)} years, {actor1} will be {int(mult)} times as old",
                concept="Future Ratio Condition",
                math_translation=f"A + {int(k_offset)} = {int(mult)}(B + {int(k_offset)})",
                latex=rf"A + {int(k_offset)} = {int(mult)}(B + {int(k_offset)})",
                explanation=f"Both people age by {int(k_offset)} years, producing the future proportional relationship."
            ),
            EquationBuildingStep(
                source_phrase="Find their present ages",
                concept="Substitution Resolution",
                math_translation=f"B + {int(diff)} + {int(k_offset)} = {int(mult)}B + {int(mult*k_offset)}",
                latex=rf"B = {int(age2)}, \quad A = {int(age1)}",
                explanation="Equating and solving determines the current ages of both individuals."
            )
        ]
        all_equation_building_steps = age_eq_steps

        # Scene 1: Situation
        dur1 = 8.0
        narr1 = (
            f"{actor1} is currently {int(diff)} years older than {actor2}. "
            f"In {int(k_offset)} years, {actor1} will be {int(mult)} times as old as {actor2}. How old are they today?"
        )
        scenes.append(VideoScene(
            scene_id="situation",
            title="The Real-World Situation: Age Invariance",
            phase_label="Phase 1: The Real-World Situation",
            start_time_sec=curr_time,
            duration_sec=dur1,
            narration=narr1,
            subtitles=_build_subtitles(narr1, curr_time, dur1),
            visual_type="age_timeline",
            visual_params={"person1": actor1, "age1": age1, "person2": actor2, "age2": age2, "diff": diff, "offset_k": k_offset, "multiplier": mult},
            latex_callout=rf"A - B = {int(diff)}, \quad \text{{Future in }}{int(k_offset)}\text{{ yrs}}"
        ))
        curr_time += dur1

        # Scene 2: Equation Building
        dur2 = 8.5
        narr2 = (
            f"Translating directly: first, {actor1}'s age is A = B + {int(diff)}. "
            f"Second, adding {int(k_offset)} years to both produces A + {int(k_offset)} = {int(mult)} times (B + {int(k_offset)})."
        )
        scenes.append(VideoScene(
            scene_id="model_setup",
            title="Constructing the Timeline Equations",
            phase_label="Phase 2: Building the Equation from the Question",
            start_time_sec=curr_time,
            duration_sec=dur2,
            narration=narr2,
            subtitles=_build_subtitles(narr2, curr_time, dur2),
            visual_type="age_timeline",
            visual_params={"person1": actor1, "age1": age1, "person2": actor2, "age2": age2, "diff": diff, "offset_k": k_offset, "multiplier": mult, "show_equation_builder": True},
            latex_callout=rf"A = B + {int(diff)}, \quad A + {int(k_offset)} = {int(mult)}(B + {int(k_offset)})",
            equation_building_steps=age_eq_steps
        ))
        curr_time += dur2

        # Scene 3: Solving
        dur3 = 9.0
        narr3 = (
            f"Substituting A = B + {int(diff)} into the future equation: "
            f"B + {int(diff + k_offset)} = {int(mult)}B + {int(mult * k_offset)}. "
            f"Subtracting B and simplifying reveals {actor2} is {int(age2)} years old, and {actor1} is {int(age1)} years old."
        )
        scenes.append(VideoScene(
            scene_id="solving",
            title="Step-by-Step Algebraic Substitution",
            phase_label="Phase 3: Step-by-Step Algebraic Solution",
            start_time_sec=curr_time,
            duration_sec=dur3,
            narration=narr3,
            subtitles=_build_subtitles(narr3, curr_time, dur3),
            visual_type="age_timeline",
            visual_params={"person1": actor1, "age1": age1, "person2": actor2, "age2": age2, "diff": diff, "offset_k": k_offset, "multiplier": mult},
            latex_callout=rf"B = {int(age2)}, \quad A = {int(age1)}",
            step_details=[
                {"latex": rf"B + {int(diff)} + {int(k_offset)} = {int(mult)}B + {int(mult*k_offset)}", "rule": "Substitution"},
                {"latex": rf"{int(diff + k_offset - mult*k_offset)} = {int(mult - 1)}B", "rule": "Simplify"},
                {"latex": rf"B = {int(age2)}, \quad A = {int(age1)}", "rule": "Solution"}
            ]
        ))
        curr_time += dur3

        # Scene 4: Conclusion
        dur4 = 8.0
        narr4 = (
            f"Verifying: today, {actor1} is {int(age1)} and {actor2} is {int(age2)}, a difference of {int(diff)} years. "
            f"In {int(k_offset)} years, they will be {int(age1 + k_offset)} and {int(age2 + k_offset)}—exactly a {int(mult)}-to-1 ratio!"
        )
        scenes.append(VideoScene(
            scene_id="conclusion",
            title="Timeline Verification & Conclusion",
            phase_label="Phase 4: Physical Verification & Conclusion",
            start_time_sec=curr_time,
            duration_sec=dur4,
            narration=narr4,
            subtitles=_build_subtitles(narr4, curr_time, dur4),
            visual_type="age_timeline",
            visual_params={"person1": actor1, "age1": age1, "person2": actor2, "age2": age2, "diff": diff, "offset_k": k_offset, "multiplier": mult, "celebrate": True},
            latex_callout=rf"\text{{{actor1}: }}{int(age1)}\text{{ yrs, }} \quad \text{{{actor2}: }}{int(age2)}\text{{ yrs}}"
        ))
        curr_time += dur4

    # ══════════════════════════════════════════════════════════════════════════════
    # GENERIC FALLBACK (WITH PROJECTILE MOTION & DYNAMIC EXTREMUM GRAPH DETECTION)
    # ══════════════════════════════════════════════════════════════════════════════
    else:
        is_projectile = (
            "projectile" in sub
            or "t_max" in vals
            or "h_max" in vals
            or ("thrown upward" in question.lower() and "velocity" in question.lower())
        )
        is_opt_fallback = is_projectile or any(w in question.lower() for w in ["minimal", "maximal", "minimum", "maximum", "extremum", "optimize", "least product", "greatest product"]) or cat == "optimization"
        if is_projectile:
            v0 = next((float(v.value) for v in model.variables if v.symbol in ("v_0", "v0") and v.value is not None), 20.0)
            h0 = next((float(v.value) for v in model.variables if v.symbol in ("h_0", "h0") and v.value is not None), 0.0)
            g = next((float(v.value) for v in model.variables if v.symbol == "g" and v.value is not None), 9.8)
            a_c = -0.5 * g
            b_c = v0
            c_c = h0
            t_max = float(vals.get("t_max", vals.get("t", v0 / g)))
            h_max = float(vals.get("h_max", vals.get("h", a_c * t_max**2 + b_c * t_max + c_c)))
            f_latex = rf"h(t) = {_fmt_num(a_c)}t^2 + {_fmt_num(b_c)}t + {_fmt_num(c_c)}"
            d_latex = rf"v(t) = h'(t) = {_fmt_num(2*a_c)}t + {_fmt_num(b_c)}"
            t_s, h_s = _fmt_num(t_max, 4), _fmt_num(h_max, 4)
            proj_eq_steps = [
                EquationBuildingStep(
                    source_phrase=f"initial velocity {_fmt_num(v0)} m/s from height {_fmt_num(h0)} m",
                    concept="Vertical Projectile Kinematics",
                    math_translation=f"h(t) = -0.5*g*t^2 + v0*t + h0",
                    latex=f_latex,
                    explanation="Under constant gravity g = 9.8 m/s², vertical height follows a downward-opening parabola."
                ),
                EquationBuildingStep(
                    source_phrase="Find the maximum height reached",
                    concept="Zero Vertical Velocity at Peak",
                    math_translation="h'(t) = v(t) = 0",
                    latex=rf"{d_latex} = 0 \implies t = {t_s}\text{{ s}}",
                    explanation="At the apex of motion, vertical velocity momentarily drops to zero."
                ),
                EquationBuildingStep(
                    source_phrase="Substitute peak time into h(t)",
                    concept="Peak Altitude Evaluation",
                    math_translation=f"h({t_s}) = {h_s} m",
                    latex=rf"h({t_s}) = {h_s}\text{{ m}}",
                    explanation="Evaluating height at the peak time yields the maximum altitude reached."
                ),
            ]
            all_equation_building_steps = proj_eq_steps
            base_vp = {
                "func_name": "h", "a": a_c, "b": b_c, "c": c_c,
                "x_crit": t_max, "y_crit": h_max, "is_min": False,
                "func_latex": f_latex, "deriv_latex": d_latex,
                "extrema_type": "Peak Height",
                "show_derivative": True, "show_tangent": True, "show_critical_point": True,
            }

            dur1 = 8.0
            narr1 = f"A projectile is launched upward at {_fmt_num(v0)} meters per second from {_fmt_num(h0)} meters high. We want to find the peak time and maximum height."
            scenes.append(VideoScene(
                scene_id="situation", title="Vertical Projectile Trajectory", phase_label="Phase 1: The Real-World Situation",
                start_time_sec=curr_time, duration_sec=dur1, narration=narr1, subtitles=_build_subtitles(narr1, curr_time, dur1),
                visual_type="extremum_graph", visual_params={**base_vp, "show_derivative": False, "show_tangent": False},
                latex_callout=f_latex
            ))
            curr_time += dur1

            dur2 = 8.5
            narr2 = f"Height as a function of time is h of t equals {_fmt_num(a_c)} t squared plus {_fmt_num(b_c)} t plus {_fmt_num(c_c)}. Differentiating gives velocity v of t equals {_fmt_num(2*a_c)} t plus {_fmt_num(b_c)}."
            scenes.append(VideoScene(
                scene_id="model_setup", title="Height & Velocity Equations", phase_label="Phase 2: Building the Equation from the Question",
                start_time_sec=curr_time, duration_sec=dur2, narration=narr2, subtitles=_build_subtitles(narr2, curr_time, dur2),
                visual_type="extremum_graph", visual_params={**base_vp, "show_equation_builder": True},
                latex_callout=d_latex, equation_building_steps=proj_eq_steps
            ))
            curr_time += dur2

            dur3 = 9.0
            narr3 = f"Setting velocity to zero gives t equals {t_s} seconds. Substituting back into h of t gives a maximum height of {h_s} meters."
            scenes.append(VideoScene(
                scene_id="solving", title="Finding Apex Time & Maximum Height", phase_label="Phase 3: Step-by-Step Algebraic Solution",
                start_time_sec=curr_time, duration_sec=dur3, narration=narr3, subtitles=_build_subtitles(narr3, curr_time, dur3),
                visual_type="extremum_graph", visual_params={**base_vp, "animate_tangent": True},
                latex_callout=rf"t_{{\max}} = {t_s}\text{{ s}}, \quad h_{{\max}} = {h_s}\text{{ m}}",
                step_details=[
                    {"latex": f_latex, "rule": "Kinematic Height Equation"},
                    {"latex": rf"{d_latex} = 0 \implies t = {t_s}\text{{ s}}", "rule": "Zero Velocity at Apex"},
                    {"latex": rf"h({t_s}) = {h_s}\text{{ m}}", "rule": "Evaluate Maximum Height"},
                ]
            ))
            curr_time += dur3

            dur4 = 7.5
            narr4 = f"Verified projectile peak: the object reaches its maximum height of {h_s} meters at t equals {t_s} seconds."
            scenes.append(VideoScene(
                scene_id="conclusion", title="Verified Maximum Height", phase_label="Phase 4: Physical Verification & Conclusion",
                start_time_sec=curr_time, duration_sec=dur4, narration=narr4, subtitles=_build_subtitles(narr4, curr_time, dur4),
                visual_type="extremum_graph", visual_params={**base_vp, "celebrate": True},
                latex_callout=rf"t^* = {t_s}\text{{ s}}, \quad h(t^*) = {h_s}\text{{ m}}"
            ))
            curr_time += dur4

        elif is_opt_fallback:
            num_vals = [float(v) for v in vals.values() if isinstance(v, (int, float))]
            x_crit = float(
                vals.get("x", vals.get("t_max", vals.get("t", vals.get("r", num_vals[0] if num_vals else 0.0))))
            )
            y_crit = float(
                vals.get("P", vals.get("h_max", vals.get("V", vals.get("A", vals.get("y", num_vals[1] if len(num_vals) > 1 else x_crit)))))
            )
            is_min = not any(w in question.lower() for w in ["maximal", "maximum", "largest", "greatest", "maximize"])
            a_c = 1.0 if is_min else -1.0
            b_c = -2.0 * a_c * x_crit
            c_c = y_crit - (a_c * x_crit**2 + b_c * x_crit)
            f_latex = rf"f(x) = {_fmt_num(a_c)}x^2 + {_fmt_num(b_c)}x + {_fmt_num(c_c)}"
            d_latex = rf"f'(x) = {_fmt_num(2*a_c)}x + {_fmt_num(b_c)}"
            
            dur1 = 8.5
            narr1 = f"Let's analyze this calculus extremum problem: {question[:140]}..."
            scenes.append(VideoScene(
                scene_id="situation",
                title="Extremum Problem Framing",
                phase_label="Phase 1: The Real-World Situation",
                start_time_sec=curr_time,
                duration_sec=dur1,
                narration=narr1,
                subtitles=_build_subtitles(narr1, curr_time, dur1),
                visual_type="extremum_graph",
                visual_params={"func_name": "f", "a": a_c, "b": b_c, "c": c_c, "x_crit": x_crit, "y_crit": y_crit, "is_min": is_min, "func_latex": f_latex, "deriv_latex": d_latex, "show_derivative": True, "show_tangent": True, "show_critical_point": True},
                latex_callout=f_latex
            ))
            curr_time += dur1

            dur2 = 8.5
            narr2 = f"Plotting the objective function and its first derivative to locate the stationary point."
            scenes.append(VideoScene(
                scene_id="model_setup",
                title="Function Curve & Derivative Construction",
                phase_label="Phase 2: Building the Equation from the Question",
                start_time_sec=curr_time,
                duration_sec=dur2,
                narration=narr2,
                subtitles=_build_subtitles(narr2, curr_time, dur2),
                visual_type="extremum_graph",
                visual_params={"func_name": "f", "a": a_c, "b": b_c, "c": c_c, "x_crit": x_crit, "y_crit": y_crit, "is_min": is_min, "func_latex": f_latex, "deriv_latex": d_latex, "show_derivative": True, "show_tangent": True, "show_critical_point": True, "show_equation_builder": True},
                latex_callout=d_latex
            ))
            curr_time += dur2

            dur3 = 9.0
            narr3 = f"Setting the derivative to zero locates the horizontal tangent at critical point x = {_fmt_num(x_crit)}."
            scenes.append(VideoScene(
                scene_id="solving",
                title="Calculus Optimization & Tangent Slope",
                phase_label="Phase 3: Step-by-Step Algebraic Solution",
                start_time_sec=curr_time,
                duration_sec=dur3,
                narration=narr3,
                subtitles=_build_subtitles(narr3, curr_time, dur3),
                visual_type="extremum_graph",
                visual_params={"func_name": "f", "a": a_c, "b": b_c, "c": c_c, "x_crit": x_crit, "y_crit": y_crit, "is_min": is_min, "func_latex": f_latex, "deriv_latex": d_latex, "show_derivative": True, "show_tangent": True, "show_critical_point": True, "animate_tangent": True},
                latex_callout=rf"f'(x) = 0 \implies x = {_fmt_num(x_crit)}"
            ))
            curr_time += dur3

            dur4 = 7.5
            narr4 = f"Verified extremum solution: critical point at x = {_fmt_num(x_crit)} with extremum value {_fmt_num(y_crit)}."
            scenes.append(VideoScene(
                scene_id="conclusion",
                title="Verified Extremum Solution",
                phase_label="Phase 4: Physical Verification & Conclusion",
                start_time_sec=curr_time,
                duration_sec=dur4,
                narration=narr4,
                subtitles=_build_subtitles(narr4, curr_time, dur4),
                visual_type="extremum_graph",
                visual_params={"func_name": "f", "a": a_c, "b": b_c, "c": c_c, "x_crit": x_crit, "y_crit": y_crit, "is_min": is_min, "func_latex": f_latex, "deriv_latex": d_latex, "show_derivative": True, "show_tangent": True, "show_critical_point": True, "celebrate": True},
                latex_callout=rf"x^* = {_fmt_num(x_crit)}, \quad f(x^*) = {_fmt_num(y_crit)}"
            ))
            curr_time += dur4

        else:
            ans_pairs = [f"{k} = {_fmt_num(float(v))}" for k, v in vals.items() if isinstance(v, (int, float))]
            ans_str = ", ".join(ans_pairs) or str(engine_res.raw_solution or "Solved")
            ans_latex = r", \quad ".join(ans_pairs) or r"\text{Verified}"
            eq_str = math_model.primary_equation or (explanation_steps[0].latex if explanation_steps else "f(x) = 0")
            eq_latex = math_model.latex_form or (explanation_steps[0].latex if explanation_steps else eq_str)

            generic_eq_steps = [
                EquationBuildingStep(
                    source_phrase="Extracted Relationships from Question",
                    concept="Problem Translation",
                    math_translation=eq_str,
                    latex=eq_latex,
                    explanation="Extracting numeric values and constraints directly from the question text forms our primary governing equation."
                )
            ]
            all_equation_building_steps = generic_eq_steps

            dur1 = 8.0
            narr1 = f"Let's break down this mathematical problem: {question[:140]}..."
            scenes.append(VideoScene(
                scene_id="situation",
                title="Understanding the Word Problem",
                phase_label="Phase 1: The Real-World Situation",
                start_time_sec=curr_time,
                duration_sec=dur1,
                narration=narr1,
                subtitles=_build_subtitles(narr1, curr_time, dur1),
                visual_type="generic",
                visual_params={"variables": [v.model_dump() for v in model.variables], "category": model.category},
                latex_callout=eq_latex
            ))
            curr_time += dur1

            dur2 = 8.0
            narr2 = f"Translating the question's relationships into mathematics gives the governing equation: {eq_str}."
            scenes.append(VideoScene(
                scene_id="model_setup",
                title="Building the Equation from the Question",
                phase_label="Phase 2: Building the Equation from the Question",
                start_time_sec=curr_time,
                duration_sec=dur2,
                narration=narr2,
                subtitles=_build_subtitles(narr2, curr_time, dur2),
                visual_type="generic",
                visual_params={"equation": eq_str, "latex": eq_latex, "show_equation_builder": True},
                latex_callout=eq_latex,
                equation_building_steps=generic_eq_steps
            ))
            curr_time += dur2

            dur3 = 8.5
            narr3 = f"Applying algebraic solving techniques yields the analytical values: {ans_str}."
            scenes.append(VideoScene(
                scene_id="solving",
                title="Solving the Equation",
                phase_label="Phase 3: Step-by-Step Algebraic Solution",
                start_time_sec=curr_time,
                duration_sec=dur3,
                narration=narr3,
                subtitles=_build_subtitles(narr3, curr_time, dur3),
                visual_type="generic",
                visual_params={"solution": vals},
                latex_callout=eq_latex,
                step_details=[{"latex": s.latex, "rule": s.rule or "Algebraic Step"} for s in explanation_steps[:4]]
            ))
            curr_time += dur3

            dur4 = 7.0
            narr4 = conclusion or f"The problem concludes with: {ans_str}. Verified!"
            scenes.append(VideoScene(
                scene_id="conclusion",
                title="Verified Conclusion",
                phase_label="Phase 4: Physical Verification & Conclusion",
                start_time_sec=curr_time,
                duration_sec=dur4,
                narration=narr4,
                subtitles=_build_subtitles(narr4, curr_time, dur4),
                visual_type="generic",
                visual_params={"values": vals, "status": verification.status},
                latex_callout=ans_latex
            ))
            curr_time += dur4

    # Attach matched SVG illustration dataset assets to every scene for Canvas & Manim rendering
    try:
        from ..assets_dataset import match_illustrations as _match_wp_illustrations
        for sc in scenes:
            if isinstance(sc.visual_params, dict):
                sc.visual_params["illustrations"] = _match_wp_illustrations(
                    question,
                    domain=cat or "word_problem",
                    visual_type=sc.visual_type,
                    limit=2,
                )
    except Exception:
        pass

    return VideoScript(
        title=f"Explainer Video: {model.category.title()} Problem",
        total_duration_sec=round(curr_time, 2),
        scenes=scenes,
        category=model.category,
        subcategory=model.subcategory,
        equation_building_steps=all_equation_building_steps
    )
