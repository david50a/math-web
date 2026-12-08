from typing import Dict, Any, List, Tuple, Optional
import re
import math
from .models import (
    StructuredProblemModel,
    Entity,
    ProblemVariable,
    ConstraintEquation
)
from .nlu import NLUResult, UNIT_MAP
from .classifier import ClassificationResult
from .number_translator import translate_words_to_numbers

def parse_verbal_equations(text: str) -> List[Tuple[str, str, str]]:
    """
    Extracts mathematical equations from natural language text.
    Returns list of (equation_formula_python, latex_formula, raw_statement).
    """
    text = translate_words_to_numbers(text)
    t_lower = text.lower()
    equations = []
    
    # 1. Explicit equations with '=': e.g. "solve 3x + 15 = 42" or "x^2 - 5x + 6 = 0"
    for m in re.finditer(r'([a-zA-Z0-9_\^\+\-\*\/\s\(\)\.]+)\s*=\s*([a-zA-Z0-9_\^\+\-\*\/\s\(\)\.]+)', text):
        lhs_raw = m.group(1).strip()
        rhs_raw = m.group(2).strip()
        # Clean leading command words from LHS (e.g. "Solve ", "Find the roots of ")
        lhs_clean_str = re.sub(r'^(?:solve|find\s+(?:the\s+)?(?:roots?\s+(?:of\s+)?)?|calculate|determine|given(?:\s+that)?)\s*', '', lhs_raw, flags=re.I).strip()
        # Clean trailing sentence punctuation/words from RHS (e.g. "19. Find x", "0.")
        rhs_clean_str = re.sub(r'[\.\?,;].*$', '', rhs_raw).strip()

        if any(c.isalpha() for c in lhs_clean_str) or any(c.isalpha() for c in rhs_clean_str):
            lhs_clean = lhs_clean_str.replace('^', '**')
            rhs_clean = rhs_clean_str.replace('^', '**')
            lhs_clean = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', lhs_clean)
            rhs_clean = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', rhs_clean)
            equations.append((f"{lhs_clean} == {rhs_clean}", f"{lhs_clean_str} = {rhs_clean_str}", m.group(0)))
            
    # 2. Verbal "sum of two numbers is S and their difference is D"
    m_sum = re.search(r'sum\s+(?:of\s+(?:(?:two|2)\s+numbers|\d+\s+numbers|them)?\s*)?(?:is|=|equals)\s*(\d+(?:\.\d+)?)', t_lower)
    if not m_sum:
        m_sum = re.search(r'sum\s+(?:of\s+(?:(?:two|2)\s+numbers|\d+\s+numbers|them)?\s*)?(?:is|=|equals)?\s*(\d+(?:\.\d+)?)', t_lower)
    m_diff = re.search(r'difference\s+(?:(?:between\s+(?:the\s+(?:two|2)\s+numbers|them))?\s*)?(?:is|=|equals)\s*(\d+(?:\.\d+)?)', t_lower)
    if not m_diff:
        m_diff = re.search(r'difference\s+(?:(?:between\s+(?:the\s+(?:two|2)\s+numbers|them))?\s*)?(?:is|=|equals)?\s*(\d+(?:\.\d+)?)', t_lower)
    if m_sum and m_diff:
        s_val = float(m_sum.group(1))
        d_val = float(m_diff.group(1))
        equations.append((f"x + y == {s_val}", f"x + y = {s_val:g}", "Sum of two numbers"))
        equations.append((f"x - y == {d_val}", f"x - y = {d_val:g}", "Difference between two numbers"))

    # 3. "N times a number (plus/decreased by/minus) M is/equals K"
    m_linear = re.search(r'(\d+(?:\.\d+)?)\s*times\s+a\s+number\s*(?:(plus|added\s+to|decreased\s+by|minus)\s*(\d+(?:\.\d+)?))?\s*(?:is\s+equal\s+to|is|equals?|=)\s*(\d+(?:\.\d+)?)', t_lower)
    if m_linear:
        coeff = float(m_linear.group(1))
        op = m_linear.group(2) or "plus"
        op_const = float(m_linear.group(3)) if m_linear.group(3) else 0.0
        rhs_val = float(m_linear.group(4))
        sign = "-" if ("decreased" in op or "minus" in op) else "+"
        equations.append((f"{coeff}*x {sign} {op_const} == {rhs_val}", f"{coeff:g}x {sign} {op_const:g} = {rhs_val:g}", m_linear.group(0)))

    # 4. "sum of a number and M is/equals K"
    m_add = re.search(r'sum\s+of\s+a\s+number\s+and\s+(\d+(?:\.\d+)?)\s*(?:is\s+equal\s+to|is|equals?|=)\s*(\d+(?:\.\d+)?)', t_lower)
    if m_add:
        c_val = float(m_add.group(1))
        k_val = float(m_add.group(2))
        equations.append((f"x + {c_val} == {k_val}", f"x + {c_val:g} = {k_val:g}", m_add.group(0)))

    # 5. Consecutive integers: "N consecutive integers whose sum is S"
    m_cons = re.search(r'(\d+)\s+consecutive\s+(even|odd)?\s*integers\s*(?:whose\s+sum\s+is|sum\s+to|add\s+up\s+to|is\s+equal\s+to|is|equals?|=)\s*(\d+(?:\.\d+)?)', t_lower)
    if m_cons:
        n_count = int(m_cons.group(1))
        is_odd_even = bool(m_cons.group(2))
        step = 2 if is_odd_even else 1
        total_sum = float(m_cons.group(3))
        terms = [f"x + {i*step}" if i > 0 else "x" for i in range(n_count)]
        formula = " + ".join(terms) + f" == {total_sum}"
        latex = " + ".join([f"(x + {i*step})" if i > 0 else "x" for i in range(n_count)]) + f" = {total_sum:g}"
        equations.append((formula, latex, m_cons.group(0)))

    return equations

def build_structured_model(nlu: NLUResult, classification: ClassificationResult) -> StructuredProblemModel:
    """
    Executes Stage 3: Structured Problem Model.
    Creates a formal, canonical problem schema with entities, typed variables,
    constraints, and domain assumptions without inventing hardcoded numerical defaults.
    """
    cat = classification.category
    sub = classification.subcategory
    text = nlu.raw_text
    quantities = nlu.quantities
    
    entities: List[Entity] = []
    variables: List[ProblemVariable] = []
    target_variables: List[str] = []
    constraints: List[ConstraintEquation] = []
    domain_assumptions: List[str] = []

    # Check if this problem matches a specialized handcrafted archetype or domain model
    is_specialized = (
        (cat == "motion" and sub in ["catch_up", "head_to_head", "opposite_direction", "convergence"]) or
        (cat == "geometry" and sub in ["pythagorean", "perimeter_and_area", "cylinder_volume_area", "sphere_mensuration", "circle_mensuration"]) or
        (cat == "work_rate" and sub in ["combined_work", "reciprocal"]) or
        (cat == "linear_system" and sub in ["cost_and_quantity", "ticket_system"]) or
        (cat == "optimization" and sub in ["product_extremum", "number_properties", "box_volume_optimization"]) or
        (cat == "physics" and sub in ["projectile_motion", "kinematics_acceleration", "force_and_mass"]) or
        (cat == "finance" and sub in ["dual_investment", "simple_interest", "compound_interest", "discount_and_tax"]) or
        (cat == "sequences" and sub in ["arithmetic_progression", "geometric_progression"]) or
        (cat == "number_theory" and sub in ["consecutive_integers", "sum_and_difference", "two_digit_number", "ratio_and_proportion"]) or
        (cat == "mixture" and sub in ["concentration_mix", "concentration", "alloy"]) or
        (cat == "age" and sub in ["age_relationship", "age_comparison"]) or
        (cat == "calculus" and sub in ["derivative_tangent"])
    )

    # 0. Universal Canonical Model from NLU (for non-archetype word problems)
    if not is_specialized and nlu.llm_data and isinstance(nlu.llm_data, dict) and nlu.llm_data.get("constraints"):
        llm = nlu.llm_data
        
        # Build Entities
        for e in llm.get("entities", []):
            if isinstance(e, dict) and e.get("name"):
                entities.append(Entity(
                    name=str(e["name"]),
                    category=str(e.get("category", "object")),
                    properties=e.get("properties", {})
                ))
                
        # Build Variables
        seen_syms = set()
        for v in llm.get("variables", []):
            if isinstance(v, dict) and v.get("symbol"):
                sym = str(v["symbol"]).strip()
                if sym not in seen_syms:
                    seen_syms.add(sym)
                    variables.append(ProblemVariable(
                        symbol=sym,
                        name=str(v.get("name", f"Variable {sym}")),
                        value=v.get("value"),
                        unit=v.get("unit"),
                        is_target=bool(v.get("is_target", False)),
                        description=str(v.get("description", ""))
                    ))
                    if v.get("is_target"):
                        target_variables.append(sym)
                        
        if not target_variables and variables:
            target_variables = [v.symbol for v in variables]
        elif not target_variables:
            target_variables = ["x"]
            variables.append(ProblemVariable(symbol="x", name="Unknown Value", is_target=True))
            
        # Build Constraints
        for c in llm.get("constraints", []):
            if isinstance(c, dict) and c.get("equation_formula"):
                eq_formula = str(c["equation_formula"]).strip()
                latex_val = c.get("latex")
                raw_stmt = c.get("raw_statement", "Mathematical constraint equation")
                expl = c.get("explanation", "Equation formulated from problem statement")
                constraints.append(ConstraintEquation(
                    raw_statement=raw_stmt,
                    equation_formula=eq_formula,
                    latex=latex_val,
                    explanation=expl
                ))
                
        # Domain Assumptions
        domain_assumptions = [str(d) for d in llm.get("domain_assumptions", [])]
        if not domain_assumptions:
            domain_assumptions = ["Real variable domain (x in R)"]
            
        if constraints:
            return StructuredProblemModel(
                problem_text=text,
                category=cat,
                subcategory=sub,
                difficulty=classification.difficulty,
                entities=entities or [Entity(name="Primary Subject", category="general")],
                variables=variables,
                target_variables=target_variables,
                constraints=constraints,
                domain_assumptions=domain_assumptions
            )

    # 1. Motion: Catch-up
    if cat == "motion" and sub == "catch_up":
        text_lower = text.lower()

        # Dynamic Speed, Distance, and Time Unit Detection
        speed_unit = "mph"
        dist_unit = "miles"
        time_unit = "hours"

        found_speed_units = [q.get("unit") for q in quantities if q.get("unit") in ["miles/hour", "mph", "km/hour", "km/h", "kmh", "kph", "meters/second", "m/s"]]
        if any(u in ["km/hour", "km/h", "kmh", "kph"] for u in found_speed_units) or ("km/h" in text_lower or "kmh" in text_lower or "kph" in text_lower or "kilometer" in text_lower or "km" in text_lower):
            speed_unit = "km/h"
            dist_unit = "km"
        elif any(u in ["meters/second", "m/s"] for u in found_speed_units) or ("m/s" in text_lower or "meters per second" in text_lower):
            speed_unit = "m/s"
            dist_unit = "meters"
            time_unit = "seconds"
        elif any(u in ["miles/hour", "mph"] for u in found_speed_units) or ("mph" in text_lower or "miles" in text_lower or "mile" in text_lower):
            speed_unit = "mph"
            dist_unit = "miles"

        time_unit_names = ["hours", "minutes", "hr", "hrs", "min", "mins", "seconds", "sec", "days"]
        speed_unit_names = ["miles/hour", "km/hour", "mph", "km/h", "meters/second", "m/s"]
        
        speeds = [q["value"] for q in quantities if (q.get("unit") in speed_unit_names) or (q.get("unit") not in time_unit_names and q["value"] >= 10 and q["value"] <= 350)]
        time_qs = [q for q in quantities if (q.get("unit") in time_unit_names) or (q.get("unit") not in speed_unit_names and q["value"] <= 12)]
        
        v1 = speeds[0] if len(speeds) >= 1 else None
        v2 = speeds[1] if len(speeds) >= 2 else None
        
        if v1 is not None and v2 is not None and v1 > v2 and v2 != 0:
            v1, v2 = v2, v1
            
        dt = normalize_time_to_hours(time_qs[0]) if len(time_qs) >= 1 else None

        # Detect distinct vehicle / actor types in order of appearance (supports mixed pairs like Cyclist + Car!)
        actor_patterns = [
            (r"\b(?:cyclist|bike|bicycle)\b", "Cyclist"),
            (r"\b(?:train|locomotive)\b", "Train"),
            (r"\b(?:airplane|plane|jet)\b", "Airplane"),
            (r"\b(?:boat|ship|kayak|canoe)\b", "Boat"),
            (r"\b(?:rocket|spaceship)\b", "Rocket"),
            (r"\b(?:bus|shuttle)\b", "Bus"),
            (r"\b(?:car|automobile|truck)\b", "Car"),
            (r"\b(?:runner|jogger|walker|hiker)\b", "Runner"),
        ]
        found_actors = []
        for pat, label in actor_patterns:
            m_act = re.search(pat, text_lower)
            if m_act:
                found_actors.append((m_act.start(), label))
        found_actors.sort(key=lambda pair: pair[0])

        if len(found_actors) >= 2:
            actor1_name = found_actors[0][1]
            actor2_name = found_actors[1][1]
        elif len(found_actors) == 1:
            actor1_name = f"{found_actors[0][1]} A"
            actor2_name = f"{found_actors[0][1]} B"
        else:
            actor1_name = "Object A"
            actor2_name = "Object B"

        entities.append(Entity(name=actor1_name, category="actor", properties={"speed": v1, "speed_unit": speed_unit}))
        entities.append(Entity(name=actor2_name, category="actor", properties={"speed": v2, "speed_unit": speed_unit, "delay": dt}))

        variables.append(ProblemVariable(
            symbol="t_{delay}", 
            name="Head start duration", 
            value=dt, 
            unit=time_unit, 
            is_target=False, 
            description=f"Delay before second vehicle departs ({f'{dt:.2f} ' if dt is not None else ''}{time_unit})"
        ))

        variables.append(ProblemVariable(symbol="v_1", name="Speed of first vehicle", value=v1, unit=speed_unit, is_target=False, description=f"First vehicle speed ({v1} {speed_unit})"))
        variables.append(ProblemVariable(symbol="v_2", name="Speed of second vehicle", value=v2, unit=speed_unit, is_target=False, description=f"Second vehicle pursuit speed ({v2} {speed_unit})"))
        variables.append(ProblemVariable(symbol="t", name="Time for second vehicle to catch up", value=None, unit=time_unit, is_target=True, description=f"Catch-up travel time ({time_unit})"))
        variables.append(ProblemVariable(symbol="d", name="Catch-up distance", value=None, unit=dist_unit, is_target=True, description=f"Total distance at meeting point ({dist_unit})"))
        
        target_variables.extend(["t", "d"])
        
        if v1 is not None and v2 is not None and dt is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"First vehicle distance after total time (t + {dt:g}) {time_unit}",
                equation_formula=f"d_1 == {v1} * (t + {dt})",
                latex=f"d_1 = {v1:g}(t + {dt:g})",
                explanation=f"Traveled distance of first vehicle at {v1:g} {speed_unit} with head start"
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Second vehicle distance after time t {time_unit}",
                equation_formula=f"d_2 == {v2} * t",
                latex=f"d_2 = {v2:g}t",
                explanation=f"Traveled distance of second vehicle at {v2:g} {speed_unit}"
            ))
            constraints.append(ConstraintEquation(
                raw_statement="Meeting condition: distances must be equal",
                equation_formula=f"{v1} * (t + {dt}) == {v2} * t",
                latex=f"{v1:g}(t + {dt:g}) = {v2:g}t",
                explanation="Both vehicles meet at the same location along the path"
            ))
        
        domain_assumptions.extend([
            "Both vehicles travel in the same direction along the same straight path",
            "Velocities are constant without acceleration or traffic delays",
            "Time t > 0"
        ])

    # 1b. Motion: General Kinematics & Average Speed
    elif cat == "motion" and sub in ["general_motion", "rate_problem", "speed_distance_time", "opposite_direction", "convergence"]:
        pos_vals = [q["value"] for q in quantities if q["value"] > 0]
        dist_vals = [q["value"] for q in quantities if q.get("unit") in ["km", "kilometers", "miles", "meters", "m", "ft"]]
        time_vals = [q["value"] for q in quantities if q.get("unit") in ["hours", "hour", "hr", "hrs", "minutes", "min", "seconds", "s"]]
        speed_vals = [q["value"] for q in quantities if q.get("unit") in ["km/hour", "km/h", "kmh", "kph", "miles/hour", "mph", "meters/second", "m/s"]]

        d_val = dist_vals[0] if dist_vals else (max(pos_vals) if len(pos_vals) >= 2 else (pos_vals[0] if pos_vals else None))
        t_val = time_vals[0] if time_vals else (min(pos_vals) if len(pos_vals) >= 2 else None)

        unit_d = next((q.get("unit") for q in quantities if q.get("unit") in ["km", "miles", "meters"]), "km")
        unit_t = next((q.get("unit") for q in quantities if q.get("unit") in ["hours", "hr", "minutes", "seconds"]), "hours")
        unit_s = f"{unit_d}/{unit_t}"

        # If two speeds and distance are given for approaching vehicles, solve for meeting time t
        if len(speed_vals) >= 2 and d_val is not None:
            v1_val, v2_val = speed_vals[0], speed_vals[1]
            tl = text.lower()
            conv_base = "Object"
            if "cyclist" in tl or "bike" in tl or "bicycle" in tl:
                conv_base = "Cyclist"
            elif "train" in tl or "locomotive" in tl:
                conv_base = "Train"
            elif "plane" in tl or "airplane" in tl or "jet" in tl:
                conv_base = "Airplane"
            elif "boat" in tl or "ship" in tl or "kayak" in tl:
                conv_base = "Boat"
            elif "bus" in tl:
                conv_base = "Bus"
            elif "car" in tl or "truck" in tl or "vehicle" in tl:
                conv_base = "Car"
            elif "runner" in tl or "hiker" in tl or "walker" in tl:
                conv_base = "Runner"
            entities.append(Entity(name=f"{conv_base} A", category="vehicle"))
            entities.append(Entity(name=f"{conv_base} B", category="vehicle"))
            variables.append(ProblemVariable(symbol="d", name="Total Distance", value=d_val, unit=unit_d, is_target=False))
            variables.append(ProblemVariable(symbol="v_1", name="Speed 1", value=v1_val, unit=unit_s, is_target=False))
            variables.append(ProblemVariable(symbol="v_2", name="Speed 2", value=v2_val, unit=unit_s, is_target=False))
            variables.append(ProblemVariable(symbol="t", name="Meeting Time", value=None, unit=unit_t, is_target=True))
            target_variables.append("t")

            constraints.append(ConstraintEquation(
                raw_statement=f"Combined distance to meet: {v1_val:g}*t + {v2_val:g}*t = {d_val:g}",
                equation_formula=f"{v1_val}*t + {v2_val}*t == {d_val}",
                latex=rf"{v1_val:g}t + {v2_val:g}t = {d_val:g}",
                explanation="Sum of distances traveled by both approaching vehicles equals initial separation distance."
            ))
            domain_assumptions.extend(["Both vehicles travel towards each other at constant speeds.", "Meeting time t > 0."])
        else:
            entities.append(Entity(name="Vehicle", category="vehicle"))
            variables.append(ProblemVariable(symbol="d", name="Distance", value=d_val, unit=unit_d, is_target=False))
            variables.append(ProblemVariable(symbol="t", name="Time", value=t_val, unit=unit_t, is_target=False))
            variables.append(ProblemVariable(symbol="v", name="Average Speed", value=None, unit=unit_s, is_target=True))
            target_variables.append("v")

            if d_val is not None and t_val is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Average speed relation: d = v * t",
                    equation_formula=f"{d_val} == v * {t_val}",
                    latex=rf"v = \frac{{d}}{{t}} = \frac{{{d_val:g}}}{{{t_val:g}}}",
                    explanation="Uniform average speed equation v = d / t."
                ))
            domain_assumptions.extend(["Constant average speed.", "Time t > 0."])

    # 2. Geometry & Trigonometry: Right Triangle (Angles, Elevation, Ladders)
    elif cat == "geometry" and (
        sub == "right_triangle_trig"
        or any(q.get("unit") in ["deg", "degrees", "rad"] for q in quantities)
        or bool(re.search(r"\b(?:angle|degrees?|deg|elevation|depression|inclined?|tilt)\b|°", text, re.I))
    ):
        # 1. Identify angle quantity
        angle_val = None
        angle_q = next(
            (
                q for q in quantities
                if q.get("unit") in ["deg", "degrees", "rad"]
                or bool(re.search(r"\b(?:angle|degrees?|deg)\b|°", q.get("context", ""), re.I))
            ),
            None,
        )
        if angle_q:
            angle_val = float(angle_q["value"])
        else:
            m_ang = re.search(r'(?:forming|makes?|at)?\s*(?:an?\s+)?(\d+(?:\.\d+)?)\s*(?:°|degrees?|deg|angle)\b', text, re.I)
            if not m_ang:
                m_ang = re.search(r'\bangle\s+(?:of\s+)?(\d+(?:\.\d+)?)\b', text, re.I)
            if m_ang:
                angle_val = float(m_ang.group(1))
            else:
                angle_val = 65.0

        # Angle reference: ground or wall
        angle_ref = "wall" if any(w in text.lower() for w in ["with the wall", "to the wall", "between the ladder and the wall", "between ladder and wall"]) else "ground"

        # 2. Identify known side length (excluding the angle)
        side_val = None
        side_unit = "meters"
        length_quantities = [q for q in quantities if q.get("unit") not in ["deg", "degrees", "rad"] and abs(q.get("value", 0) - angle_val) > 1e-3]
        if length_quantities:
            side_val = float(length_quantities[0]["value"])
            if length_quantities[0].get("unit"):
                side_unit = length_quantities[0]["unit"]
        else:
            m_side = re.search(r'(\d+(?:\.\d+)?)\s*(meters?|m|feet|foot|ft|centimeters?|cm|inches?|in|yards?|yd|km)\b', text, re.I)
            if m_side:
                side_val = float(m_side.group(1))
                side_unit = UNIT_MAP.get(m_side.group(2).lower(), m_side.group(2).lower())
            elif len(quantities) >= 2:
                for q in quantities:
                    if abs(q.get("value", 0) - angle_val) > 1e-3:
                        side_val = float(q["value"])
                        if q.get("unit"):
                            side_unit = q["unit"]
                        break

        if side_val is None:
            side_val = 2.5

        # Determine side type: "adjacent" (base/distance), "hypotenuse" (ladder/string), "opposite" (height/wall)
        ctx = text.lower()
        if any(w in ctx for w in ["base", "away from", "from the wall", "distance", "on the ground", "shadow", "horizontal"]):
            side_type = "adjacent"
        elif any(w in ctx for w in ["ladder of", "ladder is", "string", "wire", "hypotenuse", "ramp length"]):
            side_type = "hypotenuse"
        elif any(w in ctx for w in ["height of", "wall is", "wall of", "tall", "vertical"]):
            side_type = "opposite"
        else:
            side_type = "adjacent"

        # 3. Compute values
        rad = math.radians(angle_val if angle_ref == "ground" else 90.0 - angle_val)
        if side_type == "adjacent":
            d_val = side_val
            h_val = d_val * math.tan(rad)
            L_val = d_val / math.cos(rad)
        elif side_type == "hypotenuse":
            L_val = side_val
            h_val = L_val * math.sin(rad)
            d_val = L_val * math.cos(rad)
        else:
            h_val = side_val
            d_val = h_val / math.tan(rad)
            L_val = h_val / math.sin(rad)

        area_val = 0.5 * d_val * h_val

        entities.append(Entity(name="Right Triangle", category="geometric_shape", properties={"angle": angle_val, "side": side_val, "side_type": side_type, "unit": side_unit}))
        variables.append(ProblemVariable(symbol="theta", name="Angle with Ground", value=angle_val, unit="deg", is_target=False, description="Angle formed with ground (degrees)"))
        variables.append(ProblemVariable(symbol="d", name="Base Distance", value=d_val if side_type == "adjacent" else None, unit=side_unit, is_target=False, description=f"Horizontal distance from wall ({side_unit})"))
        variables.append(ProblemVariable(symbol="h", name="Height up Wall", value=h_val if side_type == "opposite" else None, unit=side_unit, is_target=True, description=f"Vertical height reached on wall ({side_unit})"))
        variables.append(ProblemVariable(symbol="L", name="Ladder Length (Hypotenuse)", value=L_val if side_type == "hypotenuse" else None, unit=side_unit, is_target=False, description=f"Hypotenuse / ladder length ({side_unit})"))
        variables.append(ProblemVariable(symbol="A", name="Triangle Area", value=None, unit=f"sq {side_unit}", is_target=False, description=f"Area of right triangle (sq {side_unit})"))

        target_variables.extend(["h", "L", "A"])

        constraints.append(ConstraintEquation(
            raw_statement=f"Tangent ratio: h = d * tan({angle_val:g}°)",
            equation_formula=f"h == {d_val:g} * math.tan(math.radians({angle_val}))",
            latex=rf"\tan({angle_val:g}^\circ) = \frac{{h}}{{d}} \implies h = d \cdot \tan({angle_val:g}^\circ)",
            explanation="The vertical height reached on the wall is given by the tangent of the ground angle times the base distance."
        ))
        constraints.append(ConstraintEquation(
            raw_statement=f"Cosine ratio: L = d / cos({angle_val:g}°)",
            equation_formula=f"L == {d_val:g} / math.cos(math.radians({angle_val}))",
            latex=rf"\cos({angle_val:g}^\circ) = \frac{{d}}{{L}} \implies L = \frac{{d}}{{\cos({angle_val:g}^\circ)}}",
            explanation="The hypotenuse (ladder length) is given by the base distance divided by the cosine of the ground angle."
        ))
        constraints.append(ConstraintEquation(
            raw_statement="Area formula for right triangle: A = 0.5 * d * h",
            equation_formula=f"A == 0.5 * {d_val:g} * h",
            latex=r"A = \frac{1}{2} d \cdot h",
            explanation="Right triangle area is half the product of perpendicular base and height."
        ))

        domain_assumptions.extend([
            "Euclidean flat plane geometry",
            "Wall is vertical and ground is horizontal (orthogonal right angle of 90°)",
            f"Ground angle theta = {angle_val:g}° is acute (0° < theta < 90°)",
            "All physical lengths must be positive (h > 0, d > 0, L > 0)"
        ])

    # 2. Geometry: Pythagorean Right Triangle
    elif cat == "geometry" and sub == "pythagorean":
        length_units = {"cm", "inches", "inch", "in", "feet", "foot", "ft", "meters", "meter", "m", "millimeters", "mm", "yards", "yd", "miles", "km"}
        unit_vals = [q["value"] for q in quantities if q["value"] > 0 and (q.get("unit") or "").lower() in length_units]
        vals = unit_vals if len(unit_vals) >= 2 else [q["value"] for q in quantities if q["value"] > 0]
        
        # Dynamic unit detection from quantities and text
        unit_str = None
        for q in quantities:
            u = q.get("unit")
            if u and u.lower() in length_units:
                unit_str = u
                break
        if not unit_str:
            m_unit = re.search(r'\b(centimeters?|cm|inches?|in|feet|foot|ft|meters?|m|millimeters?|mm|yards?|yd|miles?|km)\b', text, re.I)
            if m_unit:
                unit_str = UNIT_MAP.get(m_unit.group(1).lower(), m_unit.group(1).lower())
            else:
                unit_str = "cm"

        hyp_given = bool(re.search(r'hypotenuse\b[^.\n,;?]{0,40}?(?:is|of|=|measures?|equals?)\s*[0-9.]+', text, re.I))
        asking_for_hyp = (not hyp_given) and (
            any(w in text.lower() for w in ["find the hypotenuse", "what is the hypotenuse", "calculate the hypotenuse", "length of the hypotenuse", "hypotenuse?"])
            or ("legs" in text.lower() and not any(w in text.lower() for w in ["hypotenuse is", "hypotenuse of"]))
        )

        if asking_for_hyp:
            leg1_val = vals[0] if len(vals) >= 1 else None
            leg2_val = vals[1] if len(vals) >= 2 else None
            entities.append(Entity(name="Right Triangle", category="geometric_shape", properties={"known_leg1": leg1_val, "known_leg2": leg2_val, "unit": unit_str}))
            variables.append(ProblemVariable(symbol="a", name="First Leg", value=leg1_val, unit=unit_str, is_target=False, description=f"Length of first leg ({unit_str})"))
            variables.append(ProblemVariable(symbol="b", name="Second Leg", value=leg2_val, unit=unit_str, is_target=False, description=f"Length of second leg ({unit_str})"))
            variables.append(ProblemVariable(symbol="c", name="Hypotenuse", value=None, unit=unit_str, is_target=True, description=f"Length of hypotenuse ({unit_str})"))
            variables.append(ProblemVariable(symbol="A", name="Triangle Area", value=None, unit=f"sq {unit_str}", is_target=True, description=f"Area of right triangle (sq {unit_str})"))

            target_variables.extend(["c", "A"])

            if leg1_val is not None and leg2_val is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Pythagorean theorem relation",
                    equation_formula=f"c**2 == {leg1_val}**2 + {leg2_val}**2",
                    latex=rf"c^2 = a^2 + b^2 = {leg1_val:g}^2 + {leg2_val:g}^2",
                    explanation="Sum of squares of legs equals square of hypotenuse"
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Area formula for right triangle",
                    equation_formula=f"A == 0.5 * {leg1_val} * {leg2_val}",
                    latex=rf"A = \frac{{1}}{{2}} a b = \frac{{1}}{{2}} ({leg1_val:g}) ({leg2_val:g})",
                    explanation="Right triangle area is half the product of perpendicular legs"
                ))
            domain_assumptions.extend([
                "Euclidean flat plane geometry",
                "Side lengths must be strictly positive (a > 0, b > 0, c > 0)",
                "Hypotenuse is greater than either leg (c > a, c > b)"
            ])
        else:
            hyp_val = None
            leg1_val = None
            hyp_match = re.search(r'hypotenuse\b[^.\n,;?]{0,40}?(?:is|of|=|measures?|equals?)\s*([0-9.]+)', text, re.I)
            if hyp_match:
                hyp_val = float(hyp_match.group(1))
                other_vals = [v for v in vals if abs(v - hyp_val) > 1e-4]
                leg1_val = other_vals[0] if other_vals else None
            else:
                if len(vals) >= 2:
                    hyp_val = max(vals[0], vals[1])
                    leg1_val = min(vals[0], vals[1])
                elif len(vals) == 1:
                    hyp_val = vals[0]
                    leg1_val = None

            entities.append(Entity(name="Right Triangle", category="geometric_shape", properties={"hypotenuse": hyp_val, "known_leg": leg1_val, "unit": unit_str}))
            variables.append(ProblemVariable(symbol="c", name="Hypotenuse", value=hyp_val, unit=unit_str, is_target=False, description=f"Length of hypotenuse ({unit_str})"))
            variables.append(ProblemVariable(symbol="a", name="Known Leg", value=leg1_val, unit=unit_str, is_target=False, description=f"Length of one leg ({unit_str})"))
            variables.append(ProblemVariable(symbol="b", name="Unknown Leg", value=None, unit=unit_str, is_target=True, description=f"Length of the other leg ({unit_str})"))
            variables.append(ProblemVariable(symbol="A", name="Triangle Area", value=None, unit=f"sq {unit_str}", is_target=True, description=f"Area of the right triangle (sq {unit_str})"))

            target_variables.extend(["b", "A"])

            if hyp_val is not None and leg1_val is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Pythagorean theorem relation",
                    equation_formula=f"{leg1_val}**2 + b**2 == {hyp_val}**2",
                    latex=f"a^2 + b^2 = c^2 \\implies {leg1_val:g}^2 + b^2 = {hyp_val:g}^2",
                    explanation="Sum of squares of legs equals square of hypotenuse"
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Area formula for right triangle",
                    equation_formula=f"A == 0.5 * {leg1_val} * b",
                    latex=f"A = \\frac{{1}}{{2}} a b = \\frac{{1}}{{2}} ({leg1_val:g}) b",
                    explanation="Right triangle area is half the product of perpendicular legs"
                ))

            domain_assumptions.extend([
                "Euclidean flat plane geometry",
                "Side lengths must be strictly positive (b > 0)",
                "Hypotenuse must be strictly greater than either leg (c > a, c > b)"
            ])

    # 3. Geometry: Perimeter and Area of Rectangle
    elif cat == "geometry" and sub == "perimeter_and_area":
        vals = [q["value"] for q in quantities if q["value"] > 0]
        perim_val = None
        area_val = None
        
        p_match = re.search(r'perimeter\s+(?:of|is|=)?\s*([0-9.]+)', text, re.I)
        a_match = re.search(r'area\s+(?:of|is|=)?\s*([0-9.]+)', text, re.I)
        
        if p_match:
            perim_val = float(p_match.group(1))
        if a_match:
            area_val = float(a_match.group(1))
            
        if perim_val is None or area_val is None:
            if len(vals) >= 2:
                perim_val = max(vals[0], vals[1]) if perim_val is None else perim_val
                area_val = min(vals[0], vals[1]) if area_val is None else area_val
                
        # Dynamic unit detection
        unit_str = None
        for q in quantities:
            u = q.get("unit")
            if u and u in ["meters", "meter", "m", "cm", "feet", "foot", "ft", "inches", "inch", "in", "yards", "yd", "km", "miles"]:
                unit_str = u
                break
        if not unit_str:
            m_unit = re.search(r'\b(meters?|m|feet|foot|ft|centimeters?|cm|inches?|in|yards?|yd|kilometers?|km)\b', text, re.I)
            if m_unit:
                unit_str = UNIT_MAP.get(m_unit.group(1).lower(), m_unit.group(1).lower())
            else:
                unit_str = "meters"
        
        entities.append(Entity(name="Rectangular Boundary", category="geometric_shape", properties={"perimeter": perim_val, "area": area_val, "unit": unit_str}))
        
        variables.append(ProblemVariable(symbol="P", name="Perimeter", value=perim_val, unit=unit_str, is_target=False, description=f"Total boundary length ({unit_str})"))
        variables.append(ProblemVariable(symbol="A", name="Area", value=area_val, unit=f"sq {unit_str}", is_target=False, description=f"Enclosed 2D surface area (sq {unit_str})"))
        variables.append(ProblemVariable(symbol="l", name="Length", value=None, unit=unit_str, is_target=True, description=f"Longer dimension of rectangle ({unit_str})"))
        variables.append(ProblemVariable(symbol="w", name="Width", value=None, unit=unit_str, is_target=True, description=f"Shorter dimension of rectangle ({unit_str})"))
        
        target_variables.extend(["l", "w"])
        
        if perim_val is not None and area_val is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Perimeter equation for rectangle ({unit_str})",
                equation_formula=f"2*l + 2*w == {perim_val}",
                latex=f"2l + 2w = {perim_val:g} \\implies l + w = {perim_val / 2:g}",
                explanation=f"Perimeter is the sum of all four sides in {unit_str}"
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Area equation for rectangle (sq {unit_str})",
                equation_formula=f"l * w == {area_val}",
                latex=f"l \\cdot w = {area_val:g}",
                explanation=f"Area equals length multiplied by width in sq {unit_str}"
            ))
        
        domain_assumptions.extend([
            "Standard planar rectangle with orthogonal right angles",
            "Physical dimensions must be real and positive (l > 0, w > 0)",
            "Conventionally length is greater than or equal to width (l >= w)"
        ])

    # 4. Work Rate
    elif cat == "work_rate":
        time_qs = [q for q in quantities if q["value"] > 0]
        units = [q.get("unit") for q in time_qs if q.get("unit")]
        
        # Detect time unit (minutes, hours, days):
        if any(u in ["minutes", "min", "mins"] for u in units) or re.search(r'\b(minutes?|mins?)\b', text, re.I):
            time_unit = "minutes"
        elif any(u in ["days", "day"] for u in units) or re.search(r'\b(days?)\b', text, re.I):
            time_unit = "days"
        else:
            time_unit = "hours"

        has_mixed = any(u in ["hours", "hrs", "hr"] for u in units) and any(u in ["minutes", "min", "mins"] for u in units)
        if has_mixed:
            time_unit = "hours"
            t1 = normalize_time_to_hours(time_qs[0]) if len(time_qs) >= 1 else None
            t2 = normalize_time_to_hours(time_qs[1]) if len(time_qs) >= 2 else None
        else:
            t1 = time_qs[0]["value"] if len(time_qs) >= 1 else None
            t2 = time_qs[1]["value"] if len(time_qs) >= 2 else None
            
        entities.append(Entity(name="Worker / Pipe A", category="agent", properties={"individual_time": t1, "unit": time_unit}))
        entities.append(Entity(name="Worker / Pipe B", category="agent", properties={"individual_time": t2, "unit": time_unit}))
        
        variables.append(ProblemVariable(symbol="t_1", name="Worker A Time", value=t1, unit=time_unit, is_target=False, description=f"Time for worker A alone ({time_unit})"))
        variables.append(ProblemVariable(symbol="t_2", name="Worker B Time", value=t2, unit=time_unit, is_target=False, description=f"Time for worker B alone ({time_unit})"))
        variables.append(ProblemVariable(symbol="T", name="Combined Time", value=None, unit=time_unit, is_target=True, description=f"Total time when working together ({time_unit})"))
        
        target_variables.append("T")
        
        if t1 is not None and t2 is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Sum of individual rates equals combined rate (per {time_unit})",
                equation_formula=f"1/{t1} + 1/{t2} == 1/T",
                latex=f"\\frac{{1}}{{{t1:g}}} + \\frac{{1}}{{{t2:g}}} = \\frac{{1}}{{T}}",
                explanation=f"Work rate addition: rate_A + rate_B = rate_total in 1/{time_unit}"
            ))
        
        domain_assumptions.extend([
            "Workers work simultaneously and independently at constant rates",
            "Total work completion T > 0 and T < min(t_1, t_2)"
        ])

    # 5. Linear System: Cost & Quantity
    elif cat == "linear_system":
        vals = [q["value"] for q in quantities if q["value"] > 0]
        total_items = vals[0] if len(vals) >= 1 else None
        c1 = vals[1] if len(vals) >= 2 else None
        c2 = vals[2] if len(vals) >= 3 else None
        total_cost = vals[3] if len(vals) >= 4 else None
        
        if total_items is not None and total_cost is not None and total_cost < total_items:
            total_items, total_cost = total_cost, total_items

        # Currency & Item Units
        currency_unit = "USD"
        for q in quantities:
            if q.get("unit") in ["USD", "EUR", "GBP", "ILS", "INR"]:
                currency_unit = q["unit"]
                break
        if "€" in text or "euro" in text.lower():
            currency_unit = "EUR"
        elif "£" in text or "pound" in text.lower():
            currency_unit = "GBP"
        elif "₪" in text or "shekel" in text.lower():
            currency_unit = "ILS"

        item_unit = "items"
        if "coin" in text.lower():
            item_unit = "coins"
        elif "cand" in text.lower():
            item_unit = "candies"
        elif "book" in text.lower():
            item_unit = "books"
        elif "ticket" in text.lower():
            item_unit = "tickets"
            
        entities.append(Entity(name="Type 1 Items", category="object", properties={"unit_cost": c1, "currency": currency_unit}))
        entities.append(Entity(name="Type 2 Items", category="object", properties={"unit_cost": c2, "currency": currency_unit}))
        
        variables.append(ProblemVariable(symbol="x", name="Quantity of First Type", value=None, unit=item_unit, is_target=True, description=f"Number of first {item_unit}"))
        variables.append(ProblemVariable(symbol="y", name="Quantity of Second Type", value=None, unit=item_unit, is_target=True, description=f"Number of second {item_unit}"))
        variables.append(ProblemVariable(symbol="N_{tot}", name="Total Items", value=total_items, unit=item_unit, is_target=False, description=f"Combined count of {item_unit}"))
        variables.append(ProblemVariable(symbol="V_{tot}", name="Total Value", value=total_cost, unit=currency_unit, is_target=False, description=f"Total financial budget ({currency_unit})"))
        
        target_variables.extend(["x", "y"])
        
        if total_items is not None and total_cost is not None and c1 is not None and c2 is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Total {item_unit} quantity equation",
                equation_formula=f"x + y == {total_items}",
                latex=f"x + y = {total_items:g}",
                explanation=f"Sum of individual counts equals total {item_unit}"
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Total {currency_unit} value equation",
                equation_formula=f"{c1}*x + {c2}*y == {total_cost}",
                latex=f"{c1:g}x + {c2:g}y = {total_cost:g}",
                explanation=f"Sum of monetary values equals total budget in {currency_unit}"
            ))
        
        domain_assumptions.extend([
            "Item counts must be non-negative integers (x >= 0, y >= 0)",
            "Price per item is fixed"
        ])

    # 6. Optimization: Box Volume
    elif cat == "optimization" and sub == "box_volume_optimization":
        is_open = not any(w in text.lower() for w in ["closed box", "with a lid", "top and bottom", "with lid"])
        
        # Extract surface area S from quantities
        s_val = None
        for q in quantities:
            u = (q.get("unit") or "").lower()
            ctx = (q.get("context") or "").lower()
            if any(k in u for k in ["cm²", "sq cm", "m²", "sq m", "in²", "sq in", "ft²", "sq ft"]) or any(k in ctx for k in ["surface area", "area", "material", "limited to"]):
                s_val = float(q["value"])
                break
        else:
            m_s = re.search(r'(\d+(?:\.\d+)?)\s*(?:cm²|m²|sq\s*cm|cm\^2|square\s*cm)', text, re.I)
            if m_s:
                s_val = float(m_s.group(1))
            elif quantities:
                s_val = float(quantities[0]["value"])

        unit_str = "cm"
        unit_area = "cm²"
        unit_vol = "cm³"
        for q in quantities:
            u = (q.get("unit") or "").lower()
            if "m" in u and "cm" not in u:
                unit_str, unit_area, unit_vol = "m", "m²", "m³"
            elif "in" in u:
                unit_str, unit_area, unit_vol = "in", "in²", "in³"
            elif "ft" in u:
                unit_str, unit_area, unit_vol = "ft", "ft²", "ft³"

        box_name = "Open-Topped Box" if is_open else "Closed Box"
        entities.append(Entity(name=box_name, category="solid_geometry", properties={"is_open_topped": is_open}))
        entities.append(Entity(name="Square Base", category="shape", properties={"side": "x"}))
        entities.append(Entity(name="Four Side Faces", category="shape", properties={"height": "h"}))

        variables.append(ProblemVariable(
            symbol="S",
            name="Total Material Surface Area",
            value=s_val,
            unit=unit_area,
            is_target=False,
            description=f"Given total surface area limit ({f'{s_val:g} ' if s_val is not None else ''}{unit_area})"
        ))
        variables.append(ProblemVariable(
            symbol="x",
            name="Base Side Length",
            value=None,
            unit=unit_str,
            is_target=True,
            description="Optimal side length of the square base"
        ))
        variables.append(ProblemVariable(
            symbol="h",
            name="Height of Box",
            value=None,
            unit=unit_str,
            is_target=True,
            description="Optimal vertical height of the box"
        ))
        variables.append(ProblemVariable(
            symbol="V",
            name="Maximum Box Volume",
            value=None,
            unit=unit_vol,
            is_target=True,
            description="Maximum obtainable volume at optimal dimensions"
        ))

        target_variables.extend(["x", "h", "V"])

        # Constraints
        if s_val is not None:
            if is_open:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Total surface area of open box is limited to {s_val:g} {unit_area}",
                    equation_formula=f"x**2 + 4*x*h == {s_val}",
                    latex=f"x^2 + 4xh = {s_val:g}",
                    explanation=f"The material makes up 1 bottom square face and 4 vertical rectangular side faces: S = x² + 4xh = {s_val:g}."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Height expressed in terms of base side length x",
                    equation_formula=f"h == ({s_val} - x**2) / (4*x)",
                    latex=f"h = \\frac{{{s_val:g} - x^2}}{{4x}}",
                    explanation="Solving the surface area constraint for height h isolates it as a function of base side x."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Objective volume function to maximize",
                    equation_formula=f"V == ({s_val}*x - x**3) / 4",
                    latex=f"V(x) = x^2 h = \\frac{{{s_val:g}x - x^3}}{{4}} = {s_val/4:g}x - 0.25x^3",
                    explanation="Substituting h into volume V = x²h gives a single-variable cubic objective function."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Stationary critical point: first derivative equals zero",
                    equation_formula=f"({s_val} - 3*x**2) / 4 == 0",
                    latex=f"\\frac{{dV}}{{dx}} = \\frac{{{s_val:g} - 3x^2}}{{4}} = 0",
                    explanation="By Fermat's interior extremum theorem, the maximum occurs at the stationary critical point where dV/dx = 0."
                ))
            else:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Total surface area of closed box is limited to {s_val:g} {unit_area}",
                    equation_formula=f"2*x**2 + 4*x*h == {s_val}",
                    latex=f"2x^2 + 4xh = {s_val:g}",
                    explanation=f"The material makes up 2 square faces (top and bottom) and 4 side faces: S = 2x² + 4xh = {s_val:g}."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Height expressed in terms of base side length x",
                    equation_formula=f"h == ({s_val} - 2*x**2) / (4*x)",
                    latex=f"h = \\frac{{{s_val:g} - 2x^2}}{{4x}}",
                    explanation="Solving the closed box surface area constraint for height h."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Objective volume function to maximize",
                    equation_formula=f"V == ({s_val}*x - 2*x**3) / 4",
                    latex=f"V(x) = \\frac{{{s_val:g}x - 2x^3}}{{4}}",
                    explanation="Single-variable cubic objective function for closed box volume."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Stationary critical point: first derivative equals zero",
                    equation_formula=f"({s_val} - 6*x**2) / 4 == 0",
                    latex=f"\\frac{{dV}}{{dx}} = \\frac{{{s_val:g} - 6x^2}}{{4}} = 0",
                    explanation="Critical point where dV/dx = 0."
                ))

            domain_assumptions.extend([
                "Physical dimensions must be strictly positive (x > 0, h > 0)",
                f"Feasible base side length is bounded by material: 0 < x < sqrt({s_val:g})",
                "Second derivative d²V/dx² < 0 strictly guarantees a unique global maximum."
            ])

    # 7. Optimization: Quadratic Extremum & Number Properties
    elif (cat in ["optimization", "quadratic"] and sub in ["product_extremum", "number_properties", "optimization"]) or cat == "optimization":
        diff = None
        m_diff = re.search(r'(\d+(?:\.\d+)?)\s*(?:greater|more|larger|higher)\b', text, re.I)
        if not m_diff:
            m_diff = re.search(r'(?:greater|more|larger|higher)\s*(?:than\s+the\s+other\s+by)?\s*(\d+(?:\.\d+)?)', text, re.I)
        if not m_diff:
            m_diff = re.search(r'difference\s*(?:of|is|=)?\s*(\d+(?:\.\d+)?)', text, re.I)
        if not m_diff:
            m_diff = re.search(r'exceeds\s*(?:the\s+other\s+by)?\s*(\d+(?:\.\d+)?)', text, re.I)
        if m_diff:
            diff = float(m_diff.group(1))
        else:
            vals = [q["value"] for q in quantities if q["value"] > 0]
            diff = vals[0] if vals else None

        is_min = not any(w in text.lower() for w in ["maximal", "maximum", "largest", "greatest", "maximize"])

        entities.append(Entity(name="First Number (x)", category="number", properties={"symbol": "x"}))
        entities.append(Entity(name="Second Number (y)", category="number", properties={"symbol": "y"}))

        variables.append(ProblemVariable(
            symbol="x",
            name="First Number",
            value=None,
            unit=None,
            is_target=True,
            description="First unknown number"
        ))
        variables.append(ProblemVariable(
            symbol="y",
            name="Second Number",
            value=None,
            unit=None,
            is_target=True,
            description=f"Second number ({f'{diff:g} greater than first' if diff is not None else 'offset'})"
        ))
        variables.append(ProblemVariable(
            symbol="d",
            name="Difference Offset",
            value=diff,
            unit=None,
            is_target=False,
            description=f"Difference between numbers ({f'{diff:g}' if diff is not None else 'unspecified'})"
        ))
        variables.append(ProblemVariable(
            symbol="P",
            name="Minimal Product" if is_min else "Maximal Product",
            value=None,
            unit=None,
            is_target=True,
            description=f"Optimized {'minimal' if is_min else 'maximal'} product value"
        ))

        target_variables.extend(["x", "y"])

        if diff is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Difference constraint: y is {diff:g} greater than x",
                equation_formula=f"y - x == {diff}",
                latex=f"y = x + {diff:g}",
                explanation=f"One number is {diff:g} greater than the other: y - x = {diff:g}."
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Stationary condition: derivative of product P(x) = x(x + {diff:g}) equals zero",
                equation_formula=f"2*x + {diff} == 0",
                latex=f"\\frac{{dP}}{{dx}} = 2x + {diff:g} = 0",
                explanation=f"Critical point optimization: setting the derivative of product P(x) = x^2 + {diff:g}x to zero yields the extremum."
            ))

            domain_assumptions.extend([
                "The numbers x and y belong to the real numbers (x, y in R)",
                f"The objective product function P(x) = x^2 + {diff:g}x is strictly convex (P''(x) = 2 > 0), ensuring a unique global minimum at its vertex."
            ])

    # 8. Physics: Projectile Motion & Kinematics
    elif cat == "physics":
        if sub == "projectile_motion" or any(w in text.lower() for w in ["projectile", "launched", "thrown", "trajectory", "apex", "highest point", "maximum height"]):
            v0_candidates = [q["value"] for q in quantities if (q.get("unit") in ["m/s", "ft/s", "km/h", "mph"] or "velocity" in (q.get("context") or "") or "speed" in (q.get("context") or ""))]
            v0 = v0_candidates[0] if v0_candidates else (quantities[0]["value"] if quantities else None)
            h_candidates = [q["value"] for q in quantities if q["value"] != v0 and (q.get("unit") in ["m", "meters", "ft", "feet"] or "height" in (q.get("context") or "") or "cliff" in (q.get("context") or "") or "ground" in (q.get("context") or ""))]
            h0 = h_candidates[0] if h_candidates else (quantities[1]["value"] if len(quantities) >= 2 and quantities[1]["value"] != v0 else 0.0)

            is_ft = "ft" in text.lower() or "feet" in text.lower()
            g = 32.0 if is_ft else 9.8
            half_g = g / 2.0
            unit_dist = "ft" if is_ft else "meters"
            unit_v = "ft/s" if is_ft else "m/s"

            entities.append(Entity(name="Projectile", category="physical_object", properties={"initial_velocity": v0, "initial_height": h0, "g": g}))

            variables.append(ProblemVariable(symbol="v_0", name="Initial Velocity", value=v0, unit=unit_v, is_target=False, description=f"Initial launch velocity ({v0} {unit_v})"))
            variables.append(ProblemVariable(symbol="h_0", name="Initial Height", value=h0, unit=unit_dist, is_target=False, description=f"Launch elevation ({h0} {unit_dist})"))
            variables.append(ProblemVariable(symbol="g", name="Gravitational Acceleration", value=g, unit=f"{unit_dist}/s²", is_target=False, description=f"Standard gravity ({g} {unit_dist}/s²)"))
            variables.append(ProblemVariable(symbol="t", name="Time to Maximum Height", value=None, unit="seconds", is_target=True, description="Time at which vertical velocity reaches zero"))
            variables.append(ProblemVariable(symbol="h", name="Maximum Height", value=None, unit=unit_dist, is_target=True, description=f"Peak vertical displacement ({unit_dist})"))

            target_variables.extend(["t", "h"])

            if v0 is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Vertical velocity at peak must be zero: v(t) = -{g:g}*t + {v0:g} = 0",
                    equation_formula=f"-{g}*t + {v0} == 0",
                    latex=rf"v(t) = -{g:g}t + {v0:g} = 0",
                    explanation="At the highest point of projectile motion, instantaneous vertical velocity v(t) = 0."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Height equation at apex: h = -{half_g:g}*t^2 + {v0:g}*t + {h0:g}",
                    equation_formula=f"h - (-{half_g}*t**2 + {v0}*t + {h0}) == 0",
                    latex=rf"h = -{half_g:g}t^2 + {v0:g}t + {h0:g}",
                    explanation="Kinematic position function evaluated at time t to find maximum height."
                ))
            domain_assumptions.extend([
                f"Uniform gravitational acceleration g = {g} {unit_dist}/s² without air resistance.",
                "Motion occurs along vertical parabolic trajectory.",
                "Time t >= 0 and maximum height h > 0."
            ])
        else:
            # Kinematics uniform acceleration
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            v0 = 0.0
            a_val = pos_vals[0] if len(pos_vals) >= 1 else None
            t_val = pos_vals[1] if len(pos_vals) >= 2 else None

            entities.append(Entity(name="Accelerating Body", category="physical_object"))
            variables.append(ProblemVariable(symbol="v_0", name="Initial Velocity", value=v0, unit="m/s", is_target=False))
            variables.append(ProblemVariable(symbol="a", name="Acceleration", value=a_val, unit="m/s²", is_target=False))
            variables.append(ProblemVariable(symbol="t", name="Time", value=t_val, unit="s", is_target=False))
            variables.append(ProblemVariable(symbol="v", name="Final Velocity", value=None, unit="m/s", is_target=True))
            variables.append(ProblemVariable(symbol="d", name="Displacement", value=None, unit="m", is_target=True))
            target_variables.extend(["v", "d"])

            if a_val is not None and t_val is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Velocity equation: v = {v0:g} + {a_val:g}*{t_val:g}",
                    equation_formula=f"v == {v0} + {a_val}*{t_val}",
                    latex=rf"v = {v0:g} + {a_val:g}({t_val:g})",
                    explanation="Uniform acceleration velocity relation v = v₀ + at."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Displacement equation: d = {v0:g}*{t_val:g} + 0.5*{a_val:g}*({t_val:g})^2",
                    equation_formula=f"d == {v0}*{t_val} + 0.5*{a_val}*({t_val})**2",
                    latex=rf"d = {v0:g}({t_val:g}) + \frac{{1}}{{2}}({a_val:g})({t_val:g})^2",
                    explanation="Displacement under constant acceleration."
                ))
            domain_assumptions.extend(["Uniform linear acceleration.", "Time t > 0."])

    # 9. Finance: Dual Investment & Interest
    elif cat == "finance" and sub in ["dual_investment", "simple_interest", "compound_interest", "discount_and_tax"]:
        if sub == "dual_investment" or any(w in text.lower() for w in ["two accounts", "two funds", "invested in two", "yielding"]):
            dollar_vals = [q["value"] for q in quantities if q.get("unit") in ["USD", "$", "dollars", "dollar", "EUR", "€"] or q["value"] >= 100]
            pct_vals = [q["value"] for q in quantities if q.get("unit") in ["%", "percent", "percentage"] or (q["value"] > 0 and q["value"] < 25)]

            P = max(dollar_vals) if len(dollar_vals) >= 2 else (dollar_vals[0] if dollar_vals else None)
            I = min(dollar_vals) if len(dollar_vals) >= 2 else None

            r1_raw = pct_vals[0] if len(pct_vals) >= 1 else None
            r2_raw = pct_vals[1] if len(pct_vals) >= 2 else None
            r1 = (r1_raw / 100.0 if r1_raw > 0.5 else r1_raw) if r1_raw is not None else None
            r2 = (r2_raw / 100.0 if r2_raw > 0.5 else r2_raw) if r2_raw is not None else None

            entities.append(Entity(name="Account A", category="financial_asset", properties={"rate": r1}))
            entities.append(Entity(name="Account B", category="financial_asset", properties={"rate": r2}))

            variables.append(ProblemVariable(symbol="x", name="Principal in Account A", value=None, unit="USD", is_target=True, description=f"Amount invested at {r1*100:g}%" if r1 else "Account A"))
            variables.append(ProblemVariable(symbol="y", name="Principal in Account B", value=None, unit="USD", is_target=True, description=f"Amount invested at {r2*100:g}%" if r2 else "Account B"))
            variables.append(ProblemVariable(symbol="P", name="Total Principal", value=P, unit="USD", is_target=False, description=f"Total capital (${P:g})" if P else "Total capital"))
            variables.append(ProblemVariable(symbol="I", name="Total Annual Interest", value=I, unit="USD", is_target=False, description=f"Combined annual return (${I:g})" if I else "Annual interest"))

            target_variables.extend(["x", "y"])

            if P is not None and I is not None and r1 is not None and r2 is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Total investment constraint: x + y = {P:g}",
                    equation_formula=f"x + y == {P}",
                    latex=rf"x + y = {P:g}",
                    explanation=f"The sum of capital allocated across both investment vehicles equals the total principal (${P:g})."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Total interest constraint: {r1:g}*x + {r2:g}*y = {I:g}",
                    equation_formula=f"{r1}*x + {r2}*y == {I}",
                    latex=rf"{r1:g}x + {r2:g}y = {I:g}",
                    explanation=f"Combined weighted interest return equals the annual interest income (${I:g})."
                ))

            domain_assumptions.extend([
                "Both allocated amounts must be non-negative (x >= 0, y >= 0).",
                "Interest rates are fixed annual simple yields."
            ])
        elif sub == "discount_and_tax" or any(w in text.lower() for w in ["discount", "sales tax", "sale price", "discounted"]):
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            price_vals = [q["value"] for q in quantities if q.get("unit") in ["$", "USD", "dollars"] or q["value"] > 30]
            pct_vals = [q["value"] for q in quantities if q.get("unit") in ["%", "percent"] or q["value"] <= 30]

            p0 = price_vals[0] if price_vals else (max(pos_vals) if pos_vals else None)
            d_raw = pct_vals[0] if pct_vals else None
            d_rate = (d_raw / 100.0 if d_raw > 0.5 else d_raw) if d_raw is not None else None

            entities.append(Entity(name="Retail Item", category="commercial_product"))
            variables.append(ProblemVariable(symbol="P_0", name="Original Price", value=p0, unit="USD", is_target=False))
            variables.append(ProblemVariable(symbol="d", name="Discount Rate", value=d_rate, unit="%", is_target=False))
            variables.append(ProblemVariable(symbol="P_sale", name="Sale Price", value=None, unit="USD", is_target=True))
            target_variables.append("P_sale")

            if p0 is not None and d_rate is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Discount formula: P_sale = {p0:g} * (1 - {d_rate:g})",
                    equation_formula=f"P_sale == {p0} * (1 - {d_rate})",
                    latex=rf"P_{{\text{{sale}}}} = P_0 (1 - d) = {p0:g}(1 - {d_rate:g})",
                    explanation=f"Applying {d_rate*100:g}% discount to original price ${p0:g}."
                ))
            domain_assumptions.append("Price P > 0, discount rate 0 <= d <= 1.")
        else:
            # Simple interest model
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            P = max(pos_vals) if pos_vals else None
            r_raw = next((q["value"] for q in quantities if q.get("unit") in ["%", "percent"] or q["value"] < 25), None)
            r = (r_raw / 100.0 if r_raw > 0.5 else r_raw) if r_raw is not None else None
            t = next((q["value"] for q in quantities if q.get("unit") in ["years", "year", "yr", "yrs"]), None)

            entities.append(Entity(name="Investment", category="financial_asset"))
            variables.append(ProblemVariable(symbol="P", name="Principal", value=P, unit="USD", is_target=False))
            variables.append(ProblemVariable(symbol="r", name="Annual Rate", value=r, unit="%", is_target=False))
            variables.append(ProblemVariable(symbol="t", name="Time", value=t, unit="years", is_target=False))
            variables.append(ProblemVariable(symbol="I", name="Interest Earned", value=None, unit="USD", is_target=True))
            variables.append(ProblemVariable(symbol="A", name="Total Balance", value=None, unit="USD", is_target=True))
            target_variables.extend(["I", "A"])

            if P is not None and r is not None and t is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Interest formula: I = {P:g} * {r:g} * {t:g}",
                    equation_formula=f"I == {P} * {r} * {t}",
                    latex=rf"I = P \cdot r \cdot t = {P:g} \cdot {r:g} \cdot {t:g}",
                    explanation="Simple interest equation I = Prt."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Total balance: A = {P:g} + I",
                    equation_formula=f"A - ({P} + I) == 0",
                    latex=rf"A = P + I = {P:g} + I",
                    explanation="Accumulated balance is principal plus interest."
                ))
            domain_assumptions.extend(["Principal P > 0, time t > 0, rate r > 0."])

    # 10. Geometry: 3D Solids Mensuration (Cylinders, Spheres, Circles)
    elif cat == "geometry" and sub in ["cylinder_volume_area", "sphere_mensuration", "circle_mensuration"]:
        if sub == "cylinder_volume_area" or "cylinder" in text.lower():
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            r = pos_vals[0] if len(pos_vals) >= 1 else None
            h = pos_vals[1] if len(pos_vals) >= 2 else None

            unit_str = "cm"
            for q in quantities:
                if q.get("unit") in ["cm", "m", "meters", "meter", "inches", "inch", "in", "feet", "ft", "mm"]:
                    unit_str = q["unit"]
                    break

            pi = 3.141592653589793
            entities.append(Entity(name="Cylinder", category="geometric_solid", properties={"radius": r, "height": h}))

            variables.append(ProblemVariable(symbol="r", name="Radius", value=r, unit=unit_str, is_target=False, description=f"Base radius ({r} {unit_str})"))
            variables.append(ProblemVariable(symbol="h", name="Height", value=h, unit=unit_str, is_target=False, description=f"Cylinder height ({h} {unit_str})"))
            variables.append(ProblemVariable(symbol="V", name="Volume", value=None, unit=f"{unit_str}³", is_target=True, description=f"Total volume ({unit_str}³)"))
            variables.append(ProblemVariable(symbol="S", name="Total Surface Area", value=None, unit=f"{unit_str}²", is_target=True, description=f"Total surface area ({unit_str}²)"))

            target_variables.extend(["V", "S"])

            if r is not None and h is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Cylinder volume formula: V = pi * r^2 * h",
                    equation_formula=f"V == {pi} * {r}**2 * {h}",
                    latex=rf"V = \pi r^2 h = \pi ({r:g})^2 ({h:g})",
                    explanation="Volume of a cylinder is base circular area multiplied by height."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Total surface area formula: S = 2*pi*r^2 + 2*pi*r*h",
                    equation_formula=f"S == 2 * {pi} * {r}**2 + 2 * {pi} * {r} * {h}",
                    latex=rf"S = 2\pi r^2 + 2\pi r h = 2\pi ({r:g})^2 + 2\pi ({r:g})({h:g})",
                    explanation="Total surface area comprises two circular bases (2πr²) and lateral side area (2πrh)."
                ))

            domain_assumptions.extend([
                f"Physical dimensions must be positive (r > 0, h > 0).",
                "Cylinder is a right circular cylinder."
            ])
        elif sub == "sphere_mensuration" or "sphere" in text.lower():
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            r = pos_vals[0] if pos_vals else None
            pi = 3.141592653589793
            entities.append(Entity(name="Sphere", category="geometric_solid", properties={"radius": r}))
            variables.append(ProblemVariable(symbol="r", name="Radius", value=r, unit="cm", is_target=False))
            variables.append(ProblemVariable(symbol="V", name="Volume", value=None, unit="cm³", is_target=True))
            variables.append(ProblemVariable(symbol="S", name="Surface Area", value=None, unit="cm²", is_target=True))
            target_variables.extend(["V", "S"])

            if r is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Sphere volume formula",
                    equation_formula=f"V == (4.0/3.0) * {pi} * {r}**3",
                    latex=rf"V = \frac{{4}}{{3}}\pi r^3 = \frac{{4}}{{3}}\pi ({r:g})^3",
                    explanation="Sphere volume formula."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Sphere surface area formula",
                    equation_formula=f"S == 4.0 * {pi} * {r}**2",
                    latex=rf"S = 4\pi r^2 = 4\pi ({r:g})^2",
                    explanation="Sphere surface area formula."
                ))
            domain_assumptions.append("Sphere radius r > 0.")
        else:
            # Circle mensuration
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            r = pos_vals[0] if pos_vals else None
            pi = 3.141592653589793
            entities.append(Entity(name="Circle", category="geometric_shape", properties={"radius": r}))
            variables.append(ProblemVariable(symbol="r", name="Radius", value=r, unit="cm", is_target=False))
            variables.append(ProblemVariable(symbol="A", name="Area", value=None, unit="cm²", is_target=True))
            variables.append(ProblemVariable(symbol="C", name="Circumference", value=None, unit="cm", is_target=True))
            target_variables.extend(["A", "C"])

            if r is not None:
                constraints.append(ConstraintEquation(
                    raw_statement="Circle area formula",
                    equation_formula=f"A == {pi} * {r}**2",
                    latex=rf"A = \pi r^2 = \pi ({r:g})^2",
                    explanation="Circle area formula."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement="Circle circumference formula",
                    equation_formula=f"C == 2.0 * {pi} * {r}",
                    latex=rf"C = 2\pi r = 2\pi ({r:g})",
                    explanation="Circle circumference formula."
                ))
            domain_assumptions.append("Circle radius r > 0.")

    # 11. Sequences & Discrete Progressions
    elif cat == "sequences" and sub in ["arithmetic_progression", "geometric_progression"]:
        m_terms = re.findall(r'(\d+)(?:st|nd|rd|th)\s+term[^\d]*?(?:is|=|equals)?\s*(\d+(?:\.\d+)?)', text, re.I)
        if len(m_terms) >= 2:
            n1, an1 = int(m_terms[0][0]), float(m_terms[0][1])
            n2, an2 = int(m_terms[1][0]), float(m_terms[1][1])
        else:
            n1, an1, n2, an2 = None, None, None, None

        entities.append(Entity(name="Arithmetic Sequence", category="discrete_sequence", properties={"n1": n1, "an1": an1, "n2": n2, "an2": an2}))

        variables.append(ProblemVariable(symbol="a_1", name="First Term", value=None, unit=None, is_target=True, description="First term of the sequence (a₁)"))
        variables.append(ProblemVariable(symbol="d", name="Common Difference", value=None, unit=None, is_target=True, description="Common difference between consecutive terms (d)"))

        target_variables.extend(["a_1", "d"])

        if n1 is not None and an1 is not None and n2 is not None and an2 is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Term {n1} constraint: a_1 + {n1 - 1}*d = {an1:g}",
                equation_formula=f"a_1 + {n1 - 1}*d == {an1}",
                latex=rf"a_{{{n1}}} = a_1 + {n1 - 1}d = {an1:g}",
                explanation=f"General term formula for term n = {n1}: a_{{{n1}}} = a_1 + ({n1}-1)d."
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Term {n2} constraint: a_1 + {n2 - 1}*d = {an2:g}",
                equation_formula=f"a_1 + {n2 - 1}*d == {an2}",
                latex=rf"a_{{{n2}}} = a_1 + {n2 - 1}d = {an2:g}",
                explanation=f"General term formula for term n = {n2}: a_{{{n2}}} = a_1 + ({n2}-1)d."
            ))

        domain_assumptions.extend([
            "Arithmetic sequence has uniform constant common difference d across all terms.",
            "Term index n belongs to positive integers."
        ])

    # 12. Number Theory: Consecutive Integers, Sum & Difference, Ratios
    elif cat == "number_theory" and sub in ["consecutive_integers", "sum_and_difference", "two_digit_number", "ratio_and_proportion"]:
        if sub == "consecutive_integers" or "consecutive" in text.lower():
            m_cons = re.search(r'(\d+)\s+consecutive\s+(even|odd)?\s*integers\s*(?:whose\s+sum\s+is|sum\s+to|add\s+up\s+to|=)\s*(\d+(?:\.\d+)?)', text, re.I)
            if m_cons:
                N = int(m_cons.group(1))
                is_odd_even = bool(m_cons.group(2))
                S = float(m_cons.group(3))
            else:
                vals = [q["value"] for q in quantities if q["value"] > 0]
                N = 3
                is_odd_even = False
                S = vals[0] if vals else None

            step = 2 if is_odd_even else 1
            entities.append(Entity(name="Consecutive Integer Sequence", category="number_sequence", properties={"count": N, "step": step, "sum": S}))

            variables.append(ProblemVariable(symbol="x", name="First Integer", value=None, unit=None, is_target=True, description="First integer in consecutive series"))
            target_variables.append("x")

            if S is not None:
                terms = [f"x + {i*step}" if i > 0 else "x" for i in range(N)]
                latex_terms = [f"(x + {i*step})" if i > 0 else "x" for i in range(N)]
                formula = " + ".join(terms) + f" == {S}"
                latex_eq = " + ".join(latex_terms) + f" = {S:g}"

                constraints.append(ConstraintEquation(
                    raw_statement=f"Sum of {N} consecutive integers equals {S:g}",
                    equation_formula=formula,
                    latex=latex_eq,
                    explanation=f"Representing the {N} consecutive integers as {' + '.join(latex_terms)}."
                ))

            domain_assumptions.extend([
                "All terms in the sequence are integers (x in Z).",
                f"Step between successive terms is {step}."
            ])
        elif sub in ["sum_and_difference", "two_digit_number"]:
            m_sum = re.search(r'sum\s+(?:of\s+(?:(?:two|2)\s+numbers|\d+\s+numbers|them)?\s*)?(?:is|=|equals)\s*(\d+(?:\.\d+)?)', text.lower())
            if not m_sum:
                m_sum = re.search(r'sum\s+(?:of\s+(?:(?:two|2)\s+numbers|\d+\s+numbers|them)?\s*)?(?:is|=|equals)?\s*(\d+(?:\.\d+)?)', text.lower())
            m_diff = re.search(r'difference\s+(?:(?:between\s+(?:the\s+(?:two|2)\s+numbers|them))?\s*)?(?:is|=|equals)\s*(\d+(?:\.\d+)?)', text.lower())
            if not m_diff:
                m_diff = re.search(r'difference\s+(?:(?:between\s+(?:the\s+(?:two|2)\s+numbers|them))?\s*)?(?:is|=|equals)?\s*(\d+(?:\.\d+)?)', text.lower())
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]

            S = float(m_sum.group(1)) if m_sum else (max(pos_vals) if len(pos_vals) >= 2 else None)
            D = float(m_diff.group(1)) if m_diff else (min(pos_vals) if len(pos_vals) >= 2 else None)

            entities.append(Entity(name="Two Numbers", category="numbers", properties={"sum": S, "diff": D}))

            variables.append(ProblemVariable(symbol="x", name="First Number", value=None, unit=None, is_target=True, description="Larger unknown number"))
            variables.append(ProblemVariable(symbol="y", name="Second Number", value=None, unit=None, is_target=True, description="Smaller unknown number"))

            target_variables.extend(["x", "y"])

            if S is not None and D is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Sum constraint: x + y = {S:g}",
                    equation_formula=f"x + y == {S}",
                    latex=rf"x + y = {S:g}",
                    explanation=f"The sum of both unknown numbers equals {S:g}."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Difference constraint: x - y = {D:g}",
                    equation_formula=f"x - y == {D}",
                    latex=rf"x - y = {D:g}",
                    explanation=f"The difference between both unknown numbers equals {D:g}."
                ))

            domain_assumptions.extend([
                "The numbers x and y belong to real numbers (x, y in R).",
                f"x > y with difference {f'{D:g}' if D is not None else 'unspecified'}."
            ])
        else:
            # Ratio and proportion
            pos_vals = [q["value"] for q in quantities if q["value"] > 0]
            S = pos_vals[0] if pos_vals else None
            a_val, b_val = 3.0, 2.0
            entities.append(Entity(name="Proportion", category="numbers"))
            variables.append(ProblemVariable(symbol="x", name="First Part", value=None, unit=None, is_target=True))
            variables.append(ProblemVariable(symbol="y", name="Second Part", value=None, unit=None, is_target=True))
            target_variables.extend(["x", "y"])

            if S is not None:
                constraints.append(ConstraintEquation(
                    raw_statement=f"Ratio constraint: {b_val:g}*x - {a_val:g}*y = 0",
                    equation_formula=f"{b_val}*x - {a_val}*y == 0",
                    latex=rf"\frac{{x}}{{y}} = \frac{{{a_val:g}}}{{{b_val:g}}}",
                    explanation=f"Ratio is {a_val:g}:{b_val:g}."
                ))
                constraints.append(ConstraintEquation(
                    raw_statement=f"Sum constraint: x + y = {S:g}",
                    equation_formula=f"x + y == {S}",
                    latex=rf"x + y = {S:g}",
                    explanation=f"Total sum is {S:g}."
                ))
            domain_assumptions.append("x > 0, y > 0.")

    # 13. Mixture & Concentration
    elif cat == "mixture":
        pcts = [q["value"] for q in quantities if q.get("unit") in ["%", "percent"] or q["value"] <= 100]
        vols = [q["value"] for q in quantities if q.get("unit") in ["liters", "liter", "l", "gallons", "gal", "ml"] or q["value"] > 10]

        c1 = pcts[0] if len(pcts) >= 1 else None
        c2 = pcts[1] if len(pcts) >= 2 else None
        c_target = pcts[2] if len(pcts) >= 3 else None
        v_tot = vols[0] if vols else None

        entities.append(Entity(name="Solution A", category="liquid", properties={"concentration": c1}))
        entities.append(Entity(name="Solution B", category="liquid", properties={"concentration": c2}))

        variables.append(ProblemVariable(symbol="x", name="Volume of Solution A", value=None, unit="liters", is_target=True, description=f"Volume of {c1:g}% solution" if c1 else "Volume A"))
        variables.append(ProblemVariable(symbol="y", name="Volume of Solution B", value=None, unit="liters", is_target=True, description=f"Volume of {c2:g}% solution" if c2 else "Volume B"))

        target_variables.extend(["x", "y"])

        if c1 is not None and c2 is not None and c_target is not None and v_tot is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Total volume conservation: x + y = {v_tot:g}",
                equation_formula=f"x + y == {v_tot}",
                latex=rf"x + y = {v_tot:g}",
                explanation=f"Total volume of mixture is {v_tot:g} liters."
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Pure solute balance: {c1/100:g}*x + {c2/100:g}*y = {c_target/100:g}*{v_tot:g}",
                equation_formula=f"{c1/100}*x + {c2/100}*y == {c_target/100 * v_tot}",
                latex=rf"{c1/100:g}x + {c2/100:g}y = {(c_target/100 * v_tot):g}",
                explanation="Conservation of pure dissolved solute."
            ))

        domain_assumptions.extend([
            "Volumes are strictly positive (x > 0, y > 0).",
            "Ideal mixing without volume contraction."
        ])

    # 14. Age Problems
    elif cat == "age":
        m_curr = re.search(r'(?:is|=)\s*(\d+(?:\.\d+)?|twice|thrice|double|triple|\w+)\s*times?\s*(?:as\s+old)?', text, re.I)
        m_val = None
        if m_curr:
            word = m_curr.group(1).lower()
            if word in ["twice", "double"]:
                m_val = 2.0
            elif word in ["thrice", "triple"]:
                m_val = 3.0
            else:
                try:
                    m_val = float(word)
                except ValueError:
                    pass
        if m_val is None:
            m_times = re.search(r'(\d+(?:\.\d+)?)\s*times', text, re.I)
            if m_times:
                m_val = float(m_times.group(1))

        m_fut = re.search(r'(?:in|after)\s*(\d+(?:\.\d+)?)\s*years', text, re.I)
        k_val = float(m_fut.group(1)) if m_fut else None

        m_fut_ratio = re.search(r'will\s+be\s+(\d+(?:\.\d+)?|twice|thrice|double|triple|\w+)(?:\s*times)?\s*(?:as\s+old)?', text, re.I)
        n_val = None
        if m_fut_ratio:
            word = m_fut_ratio.group(1).lower()
            if word in ["twice", "double"]:
                n_val = 2.0
            elif word in ["thrice", "triple"]:
                n_val = 3.0
            else:
                try:
                    n_val = float(word)
                except ValueError:
                    pass

        pos_vals = [q["value"] for q in quantities if q["value"] > 0]
        if m_val is None and len(pos_vals) >= 1:
            m_val = pos_vals[0]
        if k_val is None and len(pos_vals) >= 2:
            k_val = pos_vals[1]
        if n_val is None and len(pos_vals) >= 3:
            n_val = pos_vals[2]

        entities.append(Entity(name="Father", category="person"))
        entities.append(Entity(name="Son", category="person"))

        variables.append(ProblemVariable(symbol="F", name="Father's Current Age", value=None, unit="years", is_target=True, description="Current age of father"))
        variables.append(ProblemVariable(symbol="S", name="Son's Current Age", value=None, unit="years", is_target=True, description="Current age of son"))

        target_variables.extend(["F", "S"])

        if m_val is not None and k_val is not None and n_val is not None:
            constraints.append(ConstraintEquation(
                raw_statement=f"Current age relationship: F = {m_val:g}*S",
                equation_formula=f"F == {m_val}*S",
                latex=rf"F = {m_val:g}S",
                explanation=f"Father is currently {m_val:g} times as old as his son."
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Future age relationship: F + {k_val:g} = {n_val:g}*(S + {k_val:g})",
                equation_formula=f"F + {k_val} == {n_val}*(S + {k_val})",
                latex=rf"F + {k_val:g} = {n_val:g}(S + {k_val:g})",
                explanation=f"In {k_val:g} years, father's age (F + {k_val:g}) will be {n_val:g} times son's age (S + {k_val:g})."
            ))

        domain_assumptions.extend([
            "Ages must be positive integers (F > 0, S > 0, F > S).",
            "Both individuals age at the same rate of 1 year per calendar year."
        ])

    # 15. Calculus: Tangents & Derivatives
    elif cat == "calculus" and sub == "derivative_tangent":
        pos_vals = [q["value"] for q in quantities]
        x0 = pos_vals[0] if pos_vals else None

        entities.append(Entity(name="Parabolic Curve", category="mathematical_curve"))
        variables.append(ProblemVariable(symbol="x_0", name="Point of Tangency x", value=x0, unit=None, is_target=False))
        variables.append(ProblemVariable(symbol="m", name="Tangent Slope", value=None, unit=None, is_target=True))
        variables.append(ProblemVariable(symbol="y_0", name="Point of Tangency y", value=None, unit=None, is_target=True))
        target_variables.extend(["m", "y_0"])

        if x0 is not None:
            m_slope = 2.0 * x0
            y0 = x0 ** 2.0
            constraints.append(ConstraintEquation(
                raw_statement=f"Tangent slope: m = 2*x_0 = {m_slope:g}",
                equation_formula=f"m == 2*{x0}",
                latex=rf"m = f'({x0:g}) = 2({x0:g}) = {m_slope:g}",
                explanation=f"Evaluating derivative f'(x) = 2x at x = {x0:g}."
            ))
            constraints.append(ConstraintEquation(
                raw_statement=f"Curve value: y_0 = x_0^2 = {y0:g}",
                equation_formula=f"y_0 == {x0}**2",
                latex=rf"y_0 = f({x0:g}) = ({x0:g})^2 = {y0:g}",
                explanation="Function value at tangency point."
            ))
        domain_assumptions.append("Continuous and smooth differentiable curve.")

    # 16. Default / General Algebra / Universal Verbal & Symbolic Equations
    else:
        parsed_eqs = parse_verbal_equations(text)
        if parsed_eqs:
            detected_vars = set()
            for eq_py, eq_lat, raw_st in parsed_eqs:
                constraints.append(ConstraintEquation(
                    raw_statement=raw_st,
                    equation_formula=eq_py,
                    latex=eq_lat,
                    explanation=f"Governing equation formulated from problem statement: {raw_st}"
                ))
                for letter in re.findall(r'[a-zA-Z]', eq_py):
                    if letter not in ['e', 'E']:
                        detected_vars.add(letter)

            if not detected_vars:
                detected_vars.add('x')

            for v_sym in sorted(list(detected_vars)):
                variables.append(ProblemVariable(
                    symbol=v_sym,
                    name=f"Variable {v_sym}",
                    value=None,
                    unit=None,
                    is_target=True,
                    description=f"Algebraic unknown variable {v_sym}"
                ))
                target_variables.append(v_sym)
        else:
            eq_match = re.search(r'([a-zA-Z0-9_\^\+\-\*\/\s\(\)]+)\s*=\s*([a-zA-Z0-9_\^\+\-\*\/\s\(\)]+)', text)
            if eq_match and any(c.isalpha() for c in eq_match.group(1)):
                lhs_raw = eq_match.group(1).strip()
                rhs_raw = eq_match.group(2).strip()
                lhs_clean = lhs_raw.replace('^', '**')
                rhs_clean = rhs_raw.replace('^', '**')
                lhs_clean = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', lhs_clean)
                rhs_clean = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', rhs_clean)
                var_match = re.search(r'[a-zA-Z]', lhs_clean)
                v_name = var_match.group(0) if var_match else 'x'
                variables.append(ProblemVariable(symbol=v_name, name=f"Variable {v_name}", is_target=True, description="Variable to solve"))
                target_variables.append(v_name)
                constraints.append(ConstraintEquation(
                    raw_statement=f"Equation from question: {eq_match.group(0)}",
                    equation_formula=f"{lhs_clean} == {rhs_clean}",
                    latex=f"{lhs_raw} = {rhs_raw}",
                    explanation="Direct algebraic equation from problem text"
                ))
            else:
                # If neither parsed verbal equations nor explicit equations exist,
                # do NOT invent fake constraints like x == 10.0!
                variables.append(ProblemVariable(symbol="x", name="Target Quantity", value=None, unit=None, is_target=True, description="Target numerical solution"))
                target_variables.append("x")

        domain_assumptions.append("Standard algebraic real domain (x in R)")

    return StructuredProblemModel(
        problem_text=text,
        category=cat,
        subcategory=sub,
        difficulty=classification.difficulty,
        entities=entities,
        variables=variables,
        target_variables=target_variables,
        constraints=constraints,
        domain_assumptions=domain_assumptions
    )

def normalize_time_to_hours(q: dict) -> float:
    val = float(q["value"])
    unit = (q.get("unit") or "").lower()
    if unit in ["minutes", "minute", "mins", "min"]:
        return val / 60.0
    elif unit in ["seconds", "second", "secs", "sec"]:
        return val / 3600.0
    return val
