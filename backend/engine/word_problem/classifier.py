import re
from typing import Dict, Any, List
from .nlu import NLUResult

class ClassificationResult:
    def __init__(
        self,
        category: str,
        subcategory: str,
        display_name: str,
        governing_laws: List[str],
        formula_templates: List[str],
        difficulty: str,
        confidence: float
    ):
        self.category = category
        self.subcategory = subcategory
        self.display_name = display_name
        self.governing_laws = governing_laws
        self.formula_templates = formula_templates
        self.difficulty = difficulty
        self.confidence = confidence

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "subcategory": self.subcategory,
            "display_name": self.display_name,
            "governing_laws": self.governing_laws,
            "formula_templates": self.formula_templates,
            "difficulty": self.difficulty,
            "confidence": self.confidence
        }

def classify_problem(nlu: NLUResult) -> ClassificationResult:
    """
    Executes Stage 2: Problem Classification.
    Determines category, mathematical templates, governing laws, and difficulty.
    """
    t_lower = nlu.raw_text.lower()

    # Optimization: Box Volume (Open-Topped or Closed Box with Surface Area Constraint)
    if (nlu.detected_category == "optimization" and nlu.detected_subcategory == "box_volume_optimization") or (
        any(w in t_lower for w in ["box", "open-topped", "open top", "without a lid", "container"])
        and any(w in t_lower for w in ["volume", "surface area", "square base", "maximum volume", "maximize"])
    ):
        is_open = any(w in t_lower for w in ["open-topped", "open top", "without a lid", "no lid", "without lid"])
        box_type = "Open-Topped Box" if is_open else "Closed Box"
        area_formula = "x^2 + 4xh = S" if is_open else "2x^2 + 4xh = S"
        area_latex = "x^2 + 4xh = S" if is_open else "2x^2 + 4xh = S"
        h_latex = "\\frac{S - x^2}{4x}" if is_open else "\\frac{S - 2x^2}{4x}"
        v_latex = "\\frac{S x - x^3}{4}" if is_open else "\\frac{S x - 2x^3}{4}"
        crit_latex = "\\sqrt{\\frac{S}{3}}" if is_open else "\\sqrt{\\frac{S}{6}}"
        
        return ClassificationResult(
            category="optimization",
            subcategory="box_volume_optimization",
            display_name=f"Calculus Optimization: {box_type} Maximum Volume & Extremum",
            governing_laws=[
                f"Material Surface Area Constraint: {area_formula}",
                f"Height Substitution: h = {h_latex}",
                f"Objective Volume Function: V(x) = x^2 \\cdot h = {v_latex}",
                f"First Derivative Stationary Condition: \\frac{{dV}}{{dx}} = 0 \\implies x^* = {crit_latex}",
                "Second Derivative Test: \\frac{d^2V}{dx^2} < 0 strictly guarantees a global maximum"
            ],
            formula_templates=[
                area_latex,
                f"h = {h_latex}",
                f"V(x) = {v_latex}",
                f"\\frac{{dV}}{{dx}} = 0 \\implies x = {crit_latex}",
                "V_{\\max} = x^2 h"
            ],
            difficulty="Advanced",
            confidence=0.98
        )

    # Optimization: Minimal / Maximal Product of Two Numbers
    if any(w in t_lower for w in ["minimal", "minimum", "maximal", "maximum", "least product", "greatest product"]) and any(w in t_lower for w in ["product", "two numbers", "sum of squares"]):
        is_min = any(w in t_lower for w in ["minimal", "minimum", "least", "smallest"])
        opt_word = "Minimal" if is_min else "Maximal"
        return ClassificationResult(
            category="optimization",
            subcategory="product_extremum",
            display_name=f"Optimization: {opt_word} Product & Quadratic Extremum",
            governing_laws=[
                "Algebraic Difference / Sum Constraint ($y = x + d$)",
                "Objective Function Formulation ($P(x) = x \\cdot y = x^2 + dx$)",
                "Stationary Critical Point Optimization ($P'(x) = 2x + d = 0$)",
                "Second Derivative Test ($P''(x) = 2 > 0$ strictly guarantees a global minimum)"
            ],
            formula_templates=[
                "y = x + d",
                "P(x) = x(x + d) = x^2 + dx",
                "\\frac{dP}{dx} = 2x + d = 0 \\implies x_{opt} = -\\frac{d}{2}",
                "y_{opt} = x_{opt} + d = \\frac{d}{2}"
            ],
            difficulty="Intermediate",
            confidence=0.98
        )

    # High-Confidence Structured LLM Classification
    if nlu.llm_data and isinstance(nlu.llm_data, dict):
        cat = nlu.llm_data.get("category", nlu.detected_category)
        sub = nlu.llm_data.get("subcategory", nlu.detected_subcategory)
        disp_name = nlu.llm_data.get("display_name", f"{cat.title()}: {sub.title()} Formulation")
        laws = nlu.llm_data.get("domain_assumptions", ["Mathematical Conservation & Balance"])
        templates = [c.get("latex") or c.get("equation_formula") for c in nlu.llm_data.get("constraints", []) if isinstance(c, dict)]
        return ClassificationResult(
            category=cat,
            subcategory=sub,
            display_name=disp_name,
            governing_laws=laws or ["Mathematical Conservation & Balance"],
            formula_templates=templates or ["f(x) = 0"],
            difficulty="Intermediate",
            confidence=0.98
        )
    cat = nlu.detected_category
    sub = nlu.detected_subcategory

    # Motion / Speed-Time-Distance
    if cat == "motion" or any(w in t_lower for w in ["mph", "km/h", "speed", "traveling", "catch up"]):
        if any(w in t_lower for w in ["catch up", "catches up", "caught up", "pursue", "pursues", "pursuing", "overtake", "overtakes", "same direction"]):
            return ClassificationResult(
                category="motion",
                subcategory="catch_up",
                display_name="Motion: Same-Direction Catch-Up Problem",
                governing_laws=[
                    "Distance = Velocity * Time ($d = v \\cdot t$)",
                    "Equated Distance Condition ($d_1 = d_2$)",
                    "Delayed Start Offset ($t_1 = t_2 + \\Delta t$)"
                ],
                formula_templates=["v_1 \\cdot (t + \\Delta t) = v_2 \\cdot t"],
                difficulty="Intermediate",
                confidence=0.95
            )
        elif "opposite direction" in t_lower or "towards each other" in t_lower:
            return ClassificationResult(
                category="motion",
                subcategory="opposite_direction",
                display_name="Motion: Opposite Directions Convergence / Divergence",
                governing_laws=[
                    "Distance = Velocity * Time ($d = v \\cdot t$)",
                    "Sum of Distances ($d_1 + d_2 = D_{total}$)"
                ],
                formula_templates=["v_1 \\cdot t + v_2 \\cdot t = D_{total}"],
                difficulty="Intermediate",
                confidence=0.92
            )
        else:
            return ClassificationResult(
                category="motion",
                subcategory="general_motion",
                display_name="Motion: Kinematics Rate Problem",
                governing_laws=["$d = v \\cdot t$"],
                formula_templates=["d = v \\cdot t"],
                difficulty="Basic",
                confidence=0.88
            )

    # Geometry & Trigonometry: Right Triangle with Angles / Elevation / Depression / Ladder
    # Use word boundaries so "triangle" never falsely matches "angle"!
    has_trig_angle_cue = bool(re.search(r"\b(?:angle|degrees?|elevation|depression|inclined?|tilt)\b|°", t_lower))
    if (cat == "geometry" and sub == "right_triangle_trig") or (
        has_trig_angle_cue
        and any(w in t_lower for w in ["ladder", "wall", "tower", "building", "kite", "ramp", "tree", "shadow", "cliff", "hill", "ground", "right triangle", "hypotenuse"])
    ):
        return ClassificationResult(
            category="geometry",
            subcategory="right_triangle_trig",
            display_name="Geometry & Trigonometry: Right Triangle & Elevation Angle",
            governing_laws=[
                "Trigonometric Tangent: $\\tan(\\theta) = \\frac{\\text{opposite}}{\\text{adjacent}} = \\frac{h}{d}$",
                "Trigonometric Sine: $\\sin(\\theta) = \\frac{\\text{opposite}}{\\text{hypotenuse}} = \\frac{h}{L}$",
                "Trigonometric Cosine: $\\cos(\\theta) = \\frac{\\text{adjacent}}{\\text{hypotenuse}} = \\frac{d}{L}$",
                "Pythagorean Theorem: $h^2 + d^2 = L^2$",
                "Triangle Area: $A = \\frac{1}{2} \\cdot d \\cdot h$"
            ],
            formula_templates=[
                "h = d \\cdot \\tan(\\theta)",
                "L = \\frac{d}{\\cos(\\theta)}",
                "A = \\frac{1}{2} \\cdot d \\cdot h"
            ],
            difficulty="Intermediate",
            confidence=0.98
        )

    # Geometry: Right Triangle / Pythagorean
    if (cat == "geometry" and sub == "pythagorean") or any(w in t_lower for w in ["hypotenuse", "right triangle", "pythagor"]):
        return ClassificationResult(
            category="geometry",
            subcategory="pythagorean",
            display_name="Geometry: Right Triangle / Pythagorean Theorem",
            governing_laws=[
                "Pythagorean Theorem ($a^2 + b^2 = c^2$)",
                "Leg Extraction ($b = \\sqrt{c^2 - a^2}$)",
                "Triangle Area Formula ($A = \\frac{1}{2} a b$)"
            ],
            formula_templates=["a^2 + b^2 = c^2", "A = \\frac{1}{2} \\cdot a \\cdot b"],
            difficulty="Intermediate",
            confidence=0.96
        )

    # Check 3D Solids Mensuration (Cylinders, Spheres, Cones, Circles) BEFORE generic rectangle area
    if (cat == "geometry" and sub in ["cylinder_volume_area", "sphere_mensuration", "cone_mensuration", "circle_mensuration", "trapezoid_area"]) or any(w in t_lower for w in ["cylinder", "cylindrical", "sphere", "spherical", "cone", "circle", "radius of"]):
        if sub == "cylinder_volume_area" or any(w in t_lower for w in ["cylinder", "cylindrical"]):
            return ClassificationResult(
                category="geometry",
                subcategory="cylinder_volume_area",
                display_name="Geometry: Cylinder Volume & Total Surface Area",
                governing_laws=[
                    "Cylinder Volume ($V = \\pi r^2 h$)",
                    "Total Surface Area ($S = 2\\pi r^2 + 2\\pi r h$)"
                ],
                formula_templates=["V = \\pi r^2 h", "S = 2\\pi r^2 + 2\\pi r h"],
                difficulty="Intermediate",
                confidence=0.96
            )
        elif sub == "sphere_mensuration" or any(w in t_lower for w in ["sphere", "spherical"]):
            return ClassificationResult(
                category="geometry",
                subcategory="sphere_mensuration",
                display_name="Geometry: Sphere Volume & Surface Area",
                governing_laws=[
                    "Sphere Volume ($V = \\frac{4}{3}\\pi r^3$)",
                    "Sphere Surface Area ($S = 4\\pi r^2$)"
                ],
                formula_templates=["V = \\frac{4}{3}\\pi r^3", "S = 4\\pi r^2"],
                difficulty="Intermediate",
                confidence=0.96
            )
        elif sub == "circle_mensuration" or any(w in t_lower for w in ["circle", "circumference"]):
            return ClassificationResult(
                category="geometry",
                subcategory="circle_mensuration",
                display_name="Geometry: Circle Area & Circumference",
                governing_laws=["Circle Area ($A = \\pi r^2$)", "Circumference ($C = 2\\pi r$)"],
                formula_templates=["A = \\pi r^2", "C = 2\\pi r"],
                difficulty="Basic",
                confidence=0.96
            )

    # Geometry: Perimeter and Area
    if (cat == "geometry" and sub == "perimeter_and_area") or (not any(w in t_lower for w in ["cylinder", "sphere", "cone", "circle", "box", "pythagor", "hypotenuse"]) and any(w in t_lower for w in ["perimeter", "garden", "rectangle", "rectangular", "width and length"])):
        return ClassificationResult(
            category="geometry",
            subcategory="perimeter_and_area",
            display_name="Geometry: Rectangle Dimensions from Perimeter & Area",
            governing_laws=[
                "Perimeter Equation ($P = 2l + 2w$)",
                "Area Equation ($A = l \\cdot w$)",
                "Quadratic Substitution ($w(P/2 - w) = A$)"
            ],
            formula_templates=["2l + 2w = P", "l \\cdot w = A"],
            difficulty="Intermediate",
            confidence=0.95
        )

    # Work Rate
    if cat == "work_rate" or any(w in t_lower for w in ["working together", "fill the tank", "cistern", "alone"]):
        return ClassificationResult(
            category="work_rate",
            subcategory="combined_work",
            display_name="Work & Rate: Reciprocal Work Rate Problem",
            governing_laws=[
                "Work Done = Rate * Time ($W = r \\cdot t$)",
                "Reciprocal Rate Sum ($\\frac{1}{t_1} + \\frac{1}{t_2} = \\frac{1}{T_{total}}$)"
            ],
            formula_templates=["\\frac{1}{t_1} + \\frac{1}{t_2} = \\frac{1}{T}"],
            difficulty="Intermediate",
            confidence=0.92
        )

    # Linear Systems: Tickets / Coins / Costs
    if cat == "linear_system" or any(w in t_lower for w in ["ticket", "tickets", "coins", "dimes", "quarters", "purchased"]):
        return ClassificationResult(
            category="linear_system",
            subcategory="cost_and_quantity",
            display_name="Linear Algebra: 2x2 Cost & Quantity System",
            governing_laws=[
                "Quantity Conservation ($x + y = N_{total}$)",
                "Total Value Equation ($c_1 x + c_2 y = V_{total}$)"
            ],
            formula_templates=["x + y = N", "c_1 x + c_2 y = V"],
            difficulty="Intermediate",
            confidence=0.94
        )

    # Age Problems
    if cat == "age" or any(w in t_lower for w in ["years older", "twice as old", "father and son"]):
        return ClassificationResult(
            category="age",
            subcategory="age_relationship",
            display_name="Algebra: Age Difference & Multiplier System",
            governing_laws=[
                "Age Difference Equation ($A - B = \\Delta$)",
                "Future/Past Ratio ($A + k = m \\cdot (B + k)$)"
            ],
            formula_templates=["A = B + d", "A + k = m(B + k)"],
            difficulty="Intermediate",
            confidence=0.91
        )

    # Mixture Problems
    if cat == "mixture" or any(w in t_lower for w in ["mixture", "solution", "acid", "alloy"]):
        return ClassificationResult(
            category="mixture",
            subcategory="concentration_mix",
            display_name="Algebra: Solution Concentration & Mixture",
            governing_laws=[
                "Total Mass Conservation ($V_1 + V_2 = V_{total}$)",
                "Pure Solute Conservation ($C_1 V_1 + C_2 V_2 = C_f V_{total}$)"
            ],
            formula_templates=["C_1 x + C_2 (V - x) = C_f V"],
            difficulty="Intermediate",
            confidence=0.90
        )

    # Physics: Kinematics & Projectile Motion
    if cat == "physics" or any(w in t_lower for w in ["projectile", "thrown", "free fall", "maximum height", "hit the ground", "acceleration", "initial velocity", "velocity of", "m/s", "f = ma"]):
        if sub == "projectile_motion" or any(w in t_lower for w in ["projectile", "thrown", "ball", "maximum height", "ground", "free fall"]):
            return ClassificationResult(
                category="physics",
                subcategory="projectile_motion",
                display_name="Physics: Projectile Motion & Parabolic Trajectory",
                governing_laws=[
                    "Kinematic Height Equation ($h(t) = -\\frac{1}{2}gt^2 + v_0 t + h_0$)",
                    "Stationary Velocity Vertex ($v(t) = h'(t) = -gt + v_0 = 0$)",
                    "Ground Impact Condition ($h(t) = 0$)"
                ],
                formula_templates=["h(t) = -4.9t^2 + v_0 t + h_0", "v(t) = -9.8t + v_0 = 0"],
                difficulty="Intermediate",
                confidence=0.96
            )
        else:
            return ClassificationResult(
                category="physics",
                subcategory="kinematics_acceleration",
                display_name="Physics: Uniformly Accelerated Motion (Kinematics)",
                governing_laws=[
                    "Velocity Equation ($v = v_0 + at$)",
                    "Displacement Equation ($d = v_0 t + \\frac{1}{2}at^2$)",
                    "Torricelli Equation ($v^2 = v_0^2 + 2ad$)"
                ],
                formula_templates=["v = v_0 + at", "d = v_0 t + 0.5 a t^2"],
                difficulty="Intermediate",
                confidence=0.94
            )

    # Optimization & Quadratic Extremum (Minimal/Maximal Product, Number Properties)
    if (cat in ["optimization", "quadratic"] and sub == "product_extremum") or (any(w in t_lower for w in ["minimal", "minimum", "maximal", "maximum", "least", "greatest"]) and any(w in t_lower for w in ["product", "two numbers", "sum of squares"]) and not any(w in t_lower for w in ["box", "material", "surface area", "projectile", "height", "velocity"])):
        is_min = any(w in t_lower for w in ["minimal", "minimum", "least", "smallest"])
        opt_word = "Minimal" if is_min else "Maximal"
        return ClassificationResult(
            category="optimization",
            subcategory="product_extremum",
            display_name=f"Optimization: {opt_word} Product & Quadratic Extremum",
            governing_laws=[
                "Algebraic Difference / Sum Constraint ($y = x + d$)",
                "Objective Function Formulation ($P(x) = x \\cdot y = x^2 + dx$)",
                "Stationary Critical Point Optimization ($P'(x) = 2x + d = 0$)",
                "Second Derivative Test ($P''(x) = 2 > 0$ strictly guarantees a global minimum)"
            ],
            formula_templates=[
                "y = x + d",
                "P(x) = x(x + d) = x^2 + dx",
                "\\frac{dP}{dx} = 2x + d = 0 \\implies x_{opt} = -\\frac{d}{2}",
                "y_{opt} = x_{opt} + d = \\frac{d}{2}"
            ],
            difficulty="Intermediate",
            confidence=0.96
        )

    # Finance: Simple Interest, Dual Investment, Discounts
    if cat == "finance" or any(w in t_lower for w in ["simple interest", "compound interest", "invested", "discount", "sales tax"]):
        if sub == "dual_investment" or any(w in t_lower for w in ["two accounts", "two funds", "invested in two"]):
            return ClassificationResult(
                category="finance",
                subcategory="dual_investment",
                display_name="Financial Mathematics: Dual Investment Linear Allocation",
                governing_laws=[
                    "Principal Conservation ($x + y = P_{total}$)",
                    "Weighted Return Equation ($r_1 x + r_2 y = I_{total}$)"
                ],
                formula_templates=["x + y = P_{tot}", "r_1 x + r_2 y = I_{tot}"],
                difficulty="Intermediate",
                confidence=0.95
            )
        elif sub == "compound_interest" or "compound" in t_lower:
            return ClassificationResult(
                category="finance",
                subcategory="compound_interest",
                display_name="Financial Mathematics: Exponential Compound Interest",
                governing_laws=["Compound Balance Equation ($A = P(1 + r)^t$)"],
                formula_templates=["A = P(1 + r)^t"],
                difficulty="Intermediate",
                confidence=0.94
            )
        elif sub == "discount_and_tax" or any(w in t_lower for w in ["discount", "sales tax"]):
            return ClassificationResult(
                category="finance",
                subcategory="discount_and_tax",
                display_name="Commercial Mathematics: Percentage Discount & Sales Tax",
                governing_laws=["Successive Percentages ($P_{final} = P_{orig} \\cdot (1 - d) \\cdot (1 + t)$)"],
                formula_templates=["P_{final} = P_{orig}(1 - d)(1 + t)"],
                difficulty="Basic",
                confidence=0.95
            )
        else:
            return ClassificationResult(
                category="finance",
                subcategory="simple_interest",
                display_name="Financial Mathematics: Simple Interest Model",
                governing_laws=[
                    "Interest Accrual ($I = P \\cdot r \\cdot t$)",
                    "Total Balance ($A = P + I$)"
                ],
                formula_templates=["I = P \\cdot r \\cdot t", "A = P(1 + rt)"],
                difficulty="Basic",
                confidence=0.95
            )

    # Geometry: 3D Solids (Cylinders, Spheres, Cones, Circles)
    if cat == "geometry" and sub in ["cylinder_volume_area", "sphere_mensuration", "cone_mensuration", "circle_mensuration", "trapezoid_area"]:
        if sub == "cylinder_volume_area":
            return ClassificationResult(
                category="geometry",
                subcategory="cylinder_volume_area",
                display_name="Geometry: Cylinder Volume & Total Surface Area",
                governing_laws=[
                    "Cylinder Volume ($V = \\pi r^2 h$)",
                    "Total Surface Area ($S = 2\\pi r^2 + 2\\pi r h$)"
                ],
                formula_templates=["V = \\pi r^2 h", "S = 2\\pi r^2 + 2\\pi r h"],
                difficulty="Intermediate",
                confidence=0.96
            )
        elif sub == "sphere_mensuration":
            return ClassificationResult(
                category="geometry",
                subcategory="sphere_mensuration",
                display_name="Geometry: Sphere Volume & Surface Area",
                governing_laws=[
                    "Sphere Volume ($V = \\frac{4}{3}\\pi r^3$)",
                    "Sphere Surface Area ($S = 4\\pi r^2$)"
                ],
                formula_templates=["V = \\frac{4}{3}\\pi r^3", "S = 4\\pi r^2"],
                difficulty="Intermediate",
                confidence=0.96
            )
        elif sub == "circle_mensuration":
            return ClassificationResult(
                category="geometry",
                subcategory="circle_mensuration",
                display_name="Geometry: Circle Area & Circumference",
                governing_laws=["Circle Area ($A = \\pi r^2$)", "Circumference ($C = 2\\pi r$)"],
                formula_templates=["A = \\pi r^2", "C = 2\\pi r"],
                difficulty="Basic",
                confidence=0.96
            )

    # Discrete Mathematics: Sequences & Series
    if cat == "sequences" or any(w in t_lower for w in ["arithmetic progression", "arithmetic sequence", "geometric progression", "common difference"]):
        if sub == "geometric_progression" or "geometric" in t_lower:
            return ClassificationResult(
                category="sequences",
                subcategory="geometric_progression",
                display_name="Discrete Mathematics: Geometric Progression (GP)",
                governing_laws=[
                    "N-th Term Formula ($a_n = a_1 \\cdot r^{n-1}$)",
                    "Finite Sum ($S_n = a_1 \\frac{1 - r^n}{1 - r}$)"
                ],
                formula_templates=["a_n = a_1 r^{n-1}", "S_n = a_1 \\frac{1 - r^n}{1 - r}"],
                difficulty="Intermediate",
                confidence=0.95
            )
        else:
            return ClassificationResult(
                category="sequences",
                subcategory="arithmetic_progression",
                display_name="Discrete Mathematics: Arithmetic Progression (AP)",
                governing_laws=[
                    "N-th Term Formula ($a_n = a_1 + (n - 1)d$)",
                    "Arithmetic Sum Formula ($S_n = \\frac{n}{2}(2a_1 + (n - 1)d)$)"
                ],
                formula_templates=["a_n = a_1 + (n - 1)d", "S_n = \\frac{n}{2}(a_1 + a_n)"],
                difficulty="Intermediate",
                confidence=0.95
            )

    # Calculus: Tangent Lines & Rates of Change
    if cat == "calculus" or any(w in t_lower for w in ["tangent line", "equation of the tangent", "derivative of", "definite integral"]):
        return ClassificationResult(
            category="calculus",
            subcategory="derivative_tangent",
            display_name="Calculus: Tangent Line & Differential Rate",
            governing_laws=[
                "Instantaneous Slope ($m = f'(x_0)$)",
                "Point-Slope Equation ($y - y_0 = m(x - x_0)$)"
            ],
            formula_templates=["m = f'(x_0)", "y - f(x_0) = f'(x_0)(x - x_0)"],
            difficulty="Advanced",
            confidence=0.96
        )

    # Number Theory & Integer Algebra
    if cat == "number_theory" or any(w in t_lower for w in ["consecutive integers", "two-digit number", "ratio of", "sum of two numbers", "their difference is"]):
        if sub == "consecutive_integers" or "consecutive" in t_lower:
            return ClassificationResult(
                category="number_theory",
                subcategory="consecutive_integers",
                display_name="Algebra: Consecutive Integer Sequence",
                governing_laws=["Consecutive Sequence Representation ($x, x+1, x+2,...$)", "Linear Summation"],
                formula_templates=["x + (x+1) + (x+2) = S"],
                difficulty="Basic",
                confidence=0.95
            )
        elif sub == "sum_and_difference" or ("sum" in t_lower and "difference" in t_lower):
            return ClassificationResult(
                category="number_theory",
                subcategory="sum_and_difference",
                display_name="Algebra: Sum and Difference of Two Numbers",
                governing_laws=["Sum Constraint ($x + y = S$)", "Difference Constraint ($x - y = D$)"],
                formula_templates=["x + y = S", "x - y = D"],
                difficulty="Basic",
                confidence=0.96
            )
        elif sub == "two_digit_number" or "two-digit" in t_lower:
            return ClassificationResult(
                category="number_theory",
                subcategory="two_digit_number",
                display_name="Number Theory: Two-Digit Place Value System",
                governing_laws=["Decimal Value ($N = 10t + u$)", "Reversed Digits ($N_{rev} = 10u + t$)"],
                formula_templates=["N = 10t + u", "10u + t = N + k"],
                difficulty="Intermediate",
                confidence=0.94
            )
        else:
            return ClassificationResult(
                category="number_theory",
                subcategory="ratio_and_proportion",
                display_name="Algebra: Ratio & Direct Proportionality",
                governing_laws=["Proportionality ($\\frac{x}{y} = \\frac{a}{b}$)", "Total Sum Conservation ($x + y = S$)"],
                formula_templates=["x / y = a / b", "x + y = S"],
                difficulty="Basic",
                confidence=0.95
            )

    # Default: General Algebra / Quadratic
    return ClassificationResult(
        category="general_algebra",
        subcategory="equation_solving",
        display_name="General Algebraic Formulation",
        governing_laws=["Algebraic Balance & Equation Transformation"],
        formula_templates=["f(x) = 0"],
        difficulty="Intermediate",
        confidence=0.80
    )
