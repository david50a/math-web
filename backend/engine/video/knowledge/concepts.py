"""
Structured pedagogical concept definitions across Mathematics, Physics, and
Computer Science.

Designed to be extensible without hardcoding the video core around keywords.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List

from pydantic import BaseModel, Field


class SubjectArea(str, Enum):
    MATHEMATICS = "mathematics"
    PHYSICS = "physics"
    COMPUTER_SCIENCE = "computer_science"
    LOGIC = "logic"


class TeachingConcept(BaseModel):
    """Reusable educational metadata for a topic in Math, Physics, or CS."""

    concept_id: str = Field(..., min_length=1)
    subject: SubjectArea
    domain: str = Field(..., description="Sub-discipline e.g. algebra, calculus, mechanics, algorithms.")
    name_en: str
    name_he: str
    learning_objectives_en: List[str] = Field(default_factory=list)
    learning_objectives_he: List[str] = Field(default_factory=list)
    prior_knowledge_en: List[str] = Field(default_factory=list)
    prior_knowledge_he: List[str] = Field(default_factory=list)
    common_misconceptions_en: List[str] = Field(default_factory=list)
    common_misconceptions_he: List[str] = Field(default_factory=list)
    explanation_strategies: List[str] = Field(default_factory=list)
    recommended_visuals: List[str] = Field(default_factory=list)
    example_problems: List[str] = Field(default_factory=list)
    recommended_scene_templates: List[str] = Field(default_factory=list)
    topic_aliases: List[str] = Field(default_factory=list)


BUILTIN_CONCEPTS: List[TeachingConcept] = [
    # ─── MATHEMATICS ────────────────────────────────────────────────────────
    TeachingConcept(
        concept_id="math.algebra.quadratic",
        subject=SubjectArea.MATHEMATICS,
        domain="algebra",
        name_en="Quadratic Equations & Factoring",
        name_he="משוואות ריבועיות ופירוק לגורמים",
        learning_objectives_en=[
            "Recognize standard quadratic form ax^2 + bx + c = 0.",
            "Transform a quadratic equation via factoring or the quadratic formula.",
            "Apply the Zero Product Property to isolate every solution.",
            "Verify roots geometrically as x-intercepts of the parabola.",
        ],
        learning_objectives_he=[
            "לזהות משוואה ריבועית בצורה תקנית ax^2 + bx + c = 0.",
            "לפרק משוואה ריבועית לגורמים או להשתמש בנוסחת השורשים.",
            "ליישם את תכונת מכפלת האפס כדי למצוא את כל הפתרונות.",
            "לוודא את השורשים כנקודות החיתוך של הפרבולה עם ציר ה-x.",
        ],
        prior_knowledge_en=[
            "Distributive property and multiplying binomials",
            "Solving one-variable linear equations",
            "Zero Product Property: if A * B = 0 then A = 0 or B = 0",
        ],
        prior_knowledge_he=[
            "חוק הפילוג וכפל בינומים",
            "פתרון משוואות ליניאריות במשתנה אחד",
            "תכונת מכפלת האפס: אם A * B = 0 אז A = 0 או B = 0",
        ],
        common_misconceptions_en=[
            "Forgetting to move all terms to one side so the equation equals zero before factoring.",
            "Mixing up the signs of the roots when solving (x - r) = 0.",
            "Checking only one factor instead of setting every factor equal to zero.",
        ],
        common_misconceptions_he=[
            "לשכוח להעביר את כל האיברים לצד אחד כך שהמשוואה תשווה לאפס.",
            "להתבלבל בסימנים של השורשים כאשר פותרים (x - r) = 0.",
            "לפתור רק גורם אחד במקום להשוות כל גורם לאפס.",
        ],
        explanation_strategies=[
            "concrete_factor_pairs_then_zero_product",
            "visual_parabola_roots_connection",
            "substitution_verification",
        ],
        recommended_visuals=["equation_transform", "highlight_formula", "graph_plot"],
        example_problems=["x^2 - 5x + 6 = 0", "x^2 - 9 = 0", "2x^2 + 5x - 3 = 0"],
        recommended_scene_templates=["title_card", "equation_display", "equation_transform", "graph_plot", "summary_card"],
        topic_aliases=["quadratic", "quadratic_factoring", "quadratic_formula", "algebra", "polynomial"],
    ),
    TeachingConcept(
        concept_id="math.algebra.linear",
        subject=SubjectArea.MATHEMATICS,
        domain="algebra",
        name_en="Linear Equations & Systems",
        name_he="משוואות ליניאריות ומערכות משוואות",
        learning_objectives_en=[
            "Maintain equation balance by applying inverse operations to both sides.",
            "Isolate the unknown variable cleanly step by step.",
            "Verify the solution by substituting back into the original equation.",
        ],
        learning_objectives_he=[
            "לשמור על שוויון המשוואה באמצעות פעולות הפוכות בשני האגפים.",
            "לבודד את הנעלם שלב אחר שלב.",
            "לוודא את הפתרון באמצעות הצבה במשוואה המקורית.",
        ],
        prior_knowledge_en=["Order of operations", "Inverse arithmetic operations"],
        prior_knowledge_he=["סדר פעולות חשבון", "פעולות הפוכות"],
        common_misconceptions_en=["Applying an operation to only one side of the equals sign."],
        common_misconceptions_he=["ביצוע פעולה רק באגף אחד של המשוואה."],
        explanation_strategies=["balance_scale_intuition", "inverse_operations"],
        recommended_visuals=["equation_transform", "graph_plot"],
        example_problems=["3x + 5 = 20", "2x + 3y = 8, x - y = -1"],
        recommended_scene_templates=["title_card", "equation_display", "equation_transform", "summary_card"],
        topic_aliases=["linear", "linear_equation", "linear_system"],
    ),
    TeachingConcept(
        concept_id="math.calculus.derivative",
        subject=SubjectArea.MATHEMATICS,
        domain="calculus",
        name_en="Differentiation & Rate of Change",
        name_he="גזירה וקצב שינוי רגעי",
        learning_objectives_en=[
            "Interpret the derivative f'(x) as the instantaneous slope of the tangent line.",
            "Identify which differentiation rule applies (Power, Sum, Product, Quotient, Chain).",
            "Simplify the resulting derivative expression accurately.",
        ],
        learning_objectives_he=[
            "להבין את הנגזרת f'(x) כשיפוע המשיק הרגעי לגרף.",
            "לזהות איזה כלל גזירה מתאים (חזקה, סכום, מכפלה, מנה, שרשרת).",
            "לפשט את ביטוי הנגזרת המתקבל.",
        ],
        prior_knowledge_en=["Functions and graphs", "Slope of a line", "Exponent laws"],
        prior_knowledge_he=["פונקציות וגרפים", "שיפוע ישר", "חוקי חזקות"],
        common_misconceptions_en=[
            "Forgetting the inner derivative when applying the Chain Rule.",
            "Applying the Power Rule to constants incorrectly instead of getting 0.",
        ],
        common_misconceptions_he=[
            "לשכוח לכפול בנגזרת הפנימית בכלל השרשרת.",
            "לגזור קבוע באופן שגוי במקום לקבל 0.",
        ],
        explanation_strategies=["tangent_slope_intuition", "rule_breakdown_then_combine"],
        recommended_visuals=["equation_transform", "graph_plot", "highlight_formula"],
        example_problems=["derive(x^3 - 4x + 2)", "derive(sin(x^2))"],
        recommended_scene_templates=["title_card", "equation_display", "equation_transform", "graph_plot", "summary_card"],
        topic_aliases=["derivative", "calculus_derivative", "differentiation"],
    ),
    TeachingConcept(
        concept_id="math.calculus.integral",
        subject=SubjectArea.MATHEMATICS,
        domain="calculus",
        name_en="Integration & Accumulated Area",
        name_he="אינטגרציה ושטח מתחת לגרף",
        learning_objectives_en=[
            "Understand integration as the inverse of differentiation and net signed area.",
            "Apply integration rules term by term and include the constant of integration +C.",
        ],
        learning_objectives_he=[
            "להבין אינטגרציה כפעולה ההפוכה לגזירה וכשטח מצטבר.",
            "ליישם כללי אינטגרציה איבר אחר איבר ולהוסיף קבוע אינטגרציה +C.",
        ],
        prior_knowledge_en=["Basic derivatives", "Power rule"],
        prior_knowledge_he=["נגזרות בסיסיות", "כלל החזקה"],
        common_misconceptions_en=["Omitting the constant of integration +C for indefinite integrals."],
        common_misconceptions_he=["לשכוח את קבוע האינטגרציה +C באינטגרל לא מסוים."],
        explanation_strategies=["area_accumulation_visual", "reverse_differentiation"],
        recommended_visuals=["equation_transform", "graph_plot"],
        example_problems=["integrate(x^2 - 5x + 6)"],
        recommended_scene_templates=["title_card", "equation_display", "equation_transform", "graph_plot", "summary_card"],
        topic_aliases=["integral", "calculus_integral", "integration"],
    ),
    TeachingConcept(
        concept_id="math.linear_algebra.matrices",
        subject=SubjectArea.MATHEMATICS,
        domain="linear_algebra",
        name_en="Matrices, Determinants & Eigenvalues",
        name_he="מטריצות, דטרמיננטות וערכים עצמיים",
        learning_objectives_en=[
            "Represent linear transformations and systems cleanly in matrix form.",
            "Track row operations, determinants, or characteristic polynomials systematically.",
        ],
        learning_objectives_he=[
            "לייצג טרנספורמציות ומערכות ליניאריות בעזרת מטריצות.",
            "לעקוב אחר פעולות שורה, דטרמיננטות או פולינום אופייני בצורה שיטתית.",
        ],
        prior_knowledge_en=["Linear systems", "Matrix indexing"],
        prior_knowledge_he=["מערכות ליניאריות", "אינדקסים במטריצה"],
        common_misconceptions_en=["Sign alternation errors in cofactor expansion or A - lambda*I."],
        common_misconceptions_he=["טעויות סימן בפיתוח דטרמיננטה או בבניית A - lambda*I."],
        explanation_strategies=["matrix_state_progression", "geometric_scaling_intuition"],
        recommended_visuals=["matrix_transform", "equation_transform"],
        example_problems=["det([[1, 2], [3, 4]])", "eigen([[1, 2], [2, 1]])"],
        recommended_scene_templates=["title_card", "matrix_transform", "equation_transform", "summary_card"],
        topic_aliases=["linear_algebra", "matrix_det", "matrix_rref", "matrix_inv", "eigenvalues"],
    ),
    TeachingConcept(
        concept_id="math.geometry.euclidean",
        subject=SubjectArea.MATHEMATICS,
        domain="geometry",
        name_en="Geometry & Coordinate Constructions",
        name_he="גאומטריה ובניות קואורדינטות",
        learning_objectives_en=[
            "Connect visual geometric properties (lengths, angles, circles) to algebraic relations.",
            "Apply Euclidean theorems step by step with explicit justification.",
        ],
        learning_objectives_he=[
            "לקשר בין תכונות גאומטריות חזותיות למשוואות אלגבריות.",
            "ליישם משפטים גאומטריים שלב אחר שלב עם נימוק מלא.",
        ],
        prior_knowledge_en=["Pythagorean theorem", "Coordinate plane"],
        prior_knowledge_he=["משפט פיתגורס", "מערכת צירים"],
        common_misconceptions_en=["Confusing radius with diameter or mislabeling the hypotenuse."],
        common_misconceptions_he=["בלבול בין רדיוס לקוטר או זיהוי שגוי של היתר."],
        explanation_strategies=["diagram_first_then_theorem"],
        recommended_visuals=["diagram", "equation_transform"],
        example_problems=["pythagorean(3, 4)", "circle(5)"],
        recommended_scene_templates=["title_card", "diagram", "equation_transform", "summary_card"],
        topic_aliases=["geometry", "triangle", "circle", "pythagorean"],
    ),
    TeachingConcept(
        concept_id="math.trigonometry.functions",
        subject=SubjectArea.MATHEMATICS,
        domain="trigonometry",
        name_en="Trigonometry & Unit Circle",
        name_he="טריגונומטריה ומעגל היחידה",
        learning_objectives_en=[
            "Relate sine, cosine, and tangent to coordinates on the unit circle.",
            "Find all solutions on the target interval using reference angles.",
        ],
        learning_objectives_he=[
            "לקשר בין סינוס, קוסינוס וטנגנס לקואורדינטות על מעגל היחידה.",
            "למצוא את כל הפתרונות בתחום באמצעות זוויות ייחוס.",
        ],
        prior_knowledge_en=["Radians and degrees", "Right-triangle ratios"],
        prior_knowledge_he=["רדיאנים ומעלות", "יחסים במשולש ישר זווית"],
        common_misconceptions_en=["Finding only the first-quadrant solution and missing symmetric angles."],
        common_misconceptions_he=["מציאת פתרון אחד בלבד והשמטת פתרונות סימטריים ברביעים אחרים."],
        explanation_strategies=["unit_circle_projection", "wave_intersection"],
        recommended_visuals=["graph_plot", "diagram", "equation_transform"],
        example_problems=["sin(x) = 0.5", "unit_circle(pi/3)"],
        recommended_scene_templates=["title_card", "diagram", "graph_plot", "summary_card"],
        topic_aliases=["trigonometry", "trig", "unit_circle"],
    ),
    TeachingConcept(
        concept_id="math.statistics.descriptive",
        subject=SubjectArea.MATHEMATICS,
        domain="statistics",
        name_en="Statistics & Probability",
        name_he="סטטיסטיקה והסתברות",
        learning_objectives_en=[
            "Organize sample data and select the appropriate summary statistic or distribution.",
            "Compute measures of center and spread transparently.",
        ],
        learning_objectives_he=[
            "לארגן נתוני מדגם ולבחור מדד מרכז או פיזור מתאים.",
            "לחשב מדדים סטטיסטיים בצורה שקופה ומדויקת.",
        ],
        prior_knowledge_en=["Summation notation", "Fractions and averages"],
        prior_knowledge_he=["סימון סכום", "שברים וממוצעים"],
        common_misconceptions_en=["Confusing population variance (N) with sample variance (N-1)."],
        common_misconceptions_he=["בלבול בין שונות אוכלוסייה לשונות מדגם."],
        explanation_strategies=["data_visual_then_formula"],
        recommended_visuals=["diagram", "equation_transform"],
        example_problems=["mean([10, 20, 30, 40, 50])", "variance([4, 8, 15, 16])"],
        recommended_scene_templates=["title_card", "equation_display", "equation_transform", "summary_card"],
        topic_aliases=["statistics", "probability", "mean", "median", "variance"],
    ),
    # ─── PHYSICS ────────────────────────────────────────────────────────────
    TeachingConcept(
        concept_id="physics.mechanics.kinematics",
        subject=SubjectArea.PHYSICS,
        domain="physics",
        name_en="Classical Mechanics & Kinematics",
        name_he="מכניקה קלאסית וקינמטיקה",
        learning_objectives_en=[
            "Extract known physical quantities and convert them consistently into SI units.",
            "Select the kinematic equation linking initial velocity, acceleration, time, and displacement.",
            "Visualize motion on velocity-time or position-time graphs and verify units.",
        ],
        learning_objectives_he=[
            "לזהות גדלים פיזיקליים נתונים ולהמירם ליחידות SI.",
            "לבחור את משוואת התנועה המקשרת בין מהירות, תאוצה, זמן והעתק.",
            "להמחיש את התנועה בגרף ולבצע בדיקת יחידות מלאה.",
        ],
        prior_knowledge_en=["SI units (m, s, m/s, m/s^2)", "Algebraic rearrangement of formulas"],
        prior_knowledge_he=["יחידות SI (מטר, שנייה, מ'/ש', מ'/ש'^2)", "בידוד משתנים בנוסחאות"],
        common_misconceptions_en=[
            "Mixing km/h with m/s without converting units first.",
            "Forgetting that 'starts from rest' means initial velocity v0 = 0.",
        ],
        common_misconceptions_he=[
            "ערבוב יחידות כמו קמ\"ש ומטר לשנייה ללא המרה מוקדמת.",
            "לשכוח ש'מתחיל ממנוחה' משמעותו מהירות התחלתית v0 = 0.",
        ],
        explanation_strategies=["physical_scenario_then_law_then_units", "motion_graph_intuition"],
        recommended_visuals=["diagram", "equation_transform", "graph_plot"],
        example_problems=["A car starts from rest with acceleration 3 m/s^2 for 5 seconds. Find final velocity."],
        recommended_scene_templates=["title_card", "diagram", "equation_transform", "graph_plot", "summary_card"],
        topic_aliases=["physics", "mechanics", "kinematics", "motion", "free_fall", "velocity", "acceleration"],
    ),
    TeachingConcept(
        concept_id="physics.mechanics.dynamics_energy",
        subject=SubjectArea.PHYSICS,
        domain="physics",
        name_en="Forces, Energy & Momentum",
        name_he="כוחות, אנרגיה ותנע",
        learning_objectives_en=[
            "Identify mass, net force, velocity, or height and map them to Newton's Laws or energy conservation.",
            "Substitute verified SI values step by step to compute force, work, kinetic/potential energy, or momentum.",
            "Check dimensional consistency (Newtons, Joules, kg·m/s).",
        ],
        learning_objectives_he=[
            "לזהות מסה, כוח שקול, מהירות או גובה ולקשרם לחוקי ניוטון ושימור אנרגיה.",
            "להציב ערכי SI מאומתים לחישוב כוח, עבודה, אנרגיה קינטית/פוטנציאלית או תנע.",
            "לבדוק התאמת יחידות (ניוטון, ג'ול, ק\"ג·מ'/ש').",
        ],
        prior_knowledge_en=["Newton's Second Law F = m·a", "Work and Energy definitions (J = N·m)"],
        prior_knowledge_he=["החוק השני של ניוטון F = m·a", "הגדרות עבודה ואנרגיה"],
        common_misconceptions_en=[
            "Forgetting to square velocity in kinetic energy KE = 1/2 m v^2.",
            "Confusing mass (kg) with weight force (W = m·g in N).",
        ],
        common_misconceptions_he=[
            "לשכוח להעלות את המהירות בריבוע באנרגיה קינטית KE = 1/2 m v^2.",
            "בלבול בין מסה (ק\"ג) לכוח המשקל (ניוטון).",
        ],
        explanation_strategies=["force_energy_diagram_then_law", "dimensional_analysis_check"],
        recommended_visuals=["diagram", "equation_transform", "graph_plot"],
        example_problems=["A 4 kg object moves at 5 m/s. Find its kinetic energy."],
        recommended_scene_templates=["title_card", "diagram", "equation_transform", "summary_card"],
        topic_aliases=["dynamics", "force", "energy", "kinetic", "potential", "momentum", "work", "power", "newton", "spring"],
    ),
    TeachingConcept(
        concept_id="physics.electricity.waves",
        subject=SubjectArea.PHYSICS,
        domain="physics",
        name_en="Electricity, Circuits & Waves",
        name_he="חשמל, מעגלים וגלים",
        learning_objectives_en=[
            "Relate voltage, current, and resistance via Ohm's Law (V = I·R) and electrical power (P = V·I).",
            "Connect wave speed, frequency, and wavelength via v = f·lambda.",
            "Verify physical units (Volts, Amperes, Ohms, Watts, Hertz).",
        ],
        learning_objectives_he=[
            "לקשר בין מתח, זרם והתנגדות בעזרת חוק אוהם (V = I·R) והספק חשמלי.",
            "לקשר בין מהירות גל, תדירות ואורך גל בעזרת v = f·lambda.",
            "לוודא יחידות פיזיקליות (וולט, אמפר, אוהם, וואט, הרץ).",
        ],
        prior_knowledge_en=["Ohm's Law V = I·R", "Wave relation v = f·lambda"],
        prior_knowledge_he=["חוק אוהם V = I·R", "משוואת הגל v = f·lambda"],
        common_misconceptions_en=["Confusing frequency (Hz) with period (T = 1/f)."],
        common_misconceptions_he=["בלבול בין תדירות (הרץ) לזמן מחזור (T = 1/f)."],
        explanation_strategies=["circuit_or_wave_diagram_then_law"],
        recommended_visuals=["diagram", "equation_transform", "graph_plot"],
        example_problems=["A circuit has voltage 12 V and resistance 4 ohms. Find the current."],
        recommended_scene_templates=["title_card", "diagram", "equation_transform", "summary_card"],
        topic_aliases=["electricity", "circuit", "ohm", "voltage", "current", "resistance", "waves", "frequency", "wavelength", "thermodynamics"],
    ),
    # ─── COMPUTER SCIENCE / CODING ──────────────────────────────────────────
    TeachingConcept(
        concept_id="cs.algorithms.core",
        subject=SubjectArea.COMPUTER_SCIENCE,
        domain="computer_science",
        name_en="Algorithms, Data Structures & Complexity",
        name_he="אלגוריתמים, מבני נתונים וסיבוכיות",
        learning_objectives_en=[
            "Understand the input-output contract and core algorithmic invariant.",
            "Trace variable and data-structure state transitions on a concrete test case.",
            "Evaluate time and space complexity using Big-O notation and verify edge cases.",
        ],
        learning_objectives_he=[
            "להבין את חוזה הקלט-פלט והאינווריאנט המרכזי של האלגוריתם.",
            "לעקוב אחר שינויי מצב של משתנים ומבני נתונים על דוגמת קלט קונקרטית.",
            "להעריך סיבוכיות זמן ומקום בסימון Big-O ולוודא מקרי קצה.",
        ],
        prior_knowledge_en=["Variables, loops, and arrays/hash maps", "Asymptotic Big-O intuition"],
        prior_knowledge_he=["משתנים, לולאות, מערכים ומילונים", "אינטואיציה לגידול אסימפטוטי Big-O"],
        common_misconceptions_en=[
            "Confusing worst-case time complexity with average or auxiliary space complexity.",
            "Using nested loops O(n^2) when a hash map or pointer invariant achieves O(n).",
        ],
        common_misconceptions_he=[
            "בלבול בין סיבוכיות זמן במקרה הגרוע לסיבוכיות מקום עזר.",
            "שימוש בלולאה מקוננת O(n^2) כשמילון או שני מצביעים משיגים O(n).",
        ],
        explanation_strategies=["trace_concrete_example_then_generalize", "complexity_tradeoff_visual"],
        recommended_visuals=["diagram", "code_trace"],
        example_problems=["Write a Python function for Two Sum on [2, 7, 11, 15] with target 9."],
        recommended_scene_templates=["title_card", "diagram", "code_trace", "summary_card"],
        topic_aliases=["computer_science", "programming", "algorithms", "data_structures", "complexity", "hash_map", "two_sum"],
    ),
    TeachingConcept(
        concept_id="cs.algorithms.searching_sorting",
        subject=SubjectArea.COMPUTER_SCIENCE,
        domain="computer_science",
        name_en="Searching, Sorting & Pointer Patterns",
        name_he="חיפוש, מיון ותבניות מצביעים",
        learning_objectives_en=[
            "Maintain loop invariants for binary search, two pointers, or sliding windows.",
            "Trace pointer boundaries step by step to avoid off-by-one bugs.",
            "Compare O(log n), O(n), and O(n log n) algorithmic performance.",
        ],
        learning_objectives_he=[
            "לשמור על אינווריאנט הלולאה בחיפוש בינארי, שני מצביעים או חלון נגרר.",
            "לעקוב אחר גבולות המצביעים צעד אחר צעד כדי למנוע שגיאות אינדקס.",
            "להשוות בין ביצועי O(log n), O(n) ו-O(n log n).",
        ],
        prior_knowledge_en=["Sorted arrays and indexing", "Loop invariants"],
        prior_knowledge_he=["מערכים ממוינים ואינדוקס", "אינווריאנטים של לולאה"],
        common_misconceptions_en=["Off-by-one errors in mid-point or loop termination conditions (low <= high vs low < high)."],
        common_misconceptions_he=["שגיאות אינדקס של 1 בגבולות החיפוש (low <= high מול low < high)."],
        explanation_strategies=["pointer_state_progression", "code_trace"],
        recommended_visuals=["diagram", "code_trace"],
        example_problems=["Write a Python function for binary search on a sorted array."],
        recommended_scene_templates=["title_card", "diagram", "code_trace", "summary_card"],
        topic_aliases=["binary_search", "sorting", "two_pointers", "sliding_window", "palindrome", "subarray", "intervals"],
    ),
    TeachingConcept(
        concept_id="cs.algorithms.dynamic_programming",
        subject=SubjectArea.COMPUTER_SCIENCE,
        domain="computer_science",
        name_en="Recursion & Dynamic Programming",
        name_he="רקורסיה ותכנות דינמי",
        learning_objectives_en=[
            "Identify overlapping subproblems and define the recurrence relation clearly.",
            "Establish base cases and build the DP state table iteratively or with memoization.",
            "Verify the final state and analyze time/space reduction from exponential to polynomial.",
        ],
        learning_objectives_he=[
            "לזהות תת-בעיות חופפות ולהגדיר בבירור את נוסחת הנסיגה.",
            "לקבוע תנאי בסיס ולבנות את טבלת המצבים צעד אחר צעד.",
            "לוודא את המצב הסופי ולנתח את השיפור מסיבוכיות מעריכית לפולינומית.",
        ],
        prior_knowledge_en=["Recursion and base cases", "Arrays / dictionaries for memoization"],
        prior_knowledge_he=["רקורסיה ותנאי עצירה", "מערכים ומילונים לשמירת תוצאות ביניים"],
        common_misconceptions_en=["Forgetting base cases or indexing out of bounds in the DP table."],
        common_misconceptions_he=["שכחת תנאי בסיס או חריגה מגבולות הטבלה."],
        explanation_strategies=["subproblem_dag_then_code_trace"],
        recommended_visuals=["diagram", "code_trace"],
        example_problems=["Write a Python function for climbing stairs using dynamic programming."],
        recommended_scene_templates=["title_card", "diagram", "code_trace", "summary_card"],
        topic_aliases=["dynamic_programming", "dp", "fibonacci", "climbing_stairs", "recursion", "memoization"],
    ),
    # ─── FORMAL LOGIC & DEDUCTIVE REASONING ─────────────────────────────────
    TeachingConcept(
        concept_id="logic.propositional.deduction",
        subject=SubjectArea.LOGIC,
        domain="logic",
        name_en="Formal Logic, Truth Tables & Inference Rules",
        name_he="לוגיקה פורמלית, טבלאות אמת וכללי היסק",
        learning_objectives_en=[
            "Translate statements into formal logical propositions using connectives (¬, ∧, ∨, →, ↔).",
            "Apply valid inference rules (Modus Ponens, Modus Tollens, De Morgan, Syllogism) step by step.",
            "Verify validity or tautology exhaustively across truth assignments.",
        ],
        learning_objectives_he=[
            "לתרגם טענות לפסוקים לוגיים פורמליים בעזרת קשרים (¬, ∧, ∨, →, ↔).",
            "ליישם כללי היסק תקפים (מודוס פוננס, מודוס טולנס, דה מורגן, סילוגיזם) צעד אחר צעד.",
            "לוודא תקפות או טאוטולוגיה באמצעות בדיקת כל השמות האמת.",
        ],
        prior_knowledge_en=["Boolean truth values (True/False)", "Implication (P → Q) truth table"],
        prior_knowledge_he=["ערכי אמת (אמת/שקר)", "טבלת האמת של גרירה (P → Q)"],
        common_misconceptions_en=[
            "Affirming the consequent: assuming P → Q and Q implies P (which is invalid!).",
            "Confusing a valid argument with an argument whose premises are all true.",
        ],
        common_misconceptions_he=[
            "כשל אישור הסיפא: הנחה ש-P → Q וגם Q גוררים P (היסק לא תקף!).",
            "בלבול בין טיעון תקף לוגית לבין טיעון שהנחותיו נכונות במציאות.",
        ],
        explanation_strategies=["premise_to_conclusion_chain", "truth_table_verification"],
        recommended_visuals=["diagram", "equation_transform", "highlight_formula"],
        example_problems=["Premises: P -> Q, not Q. Deduce not P.", "Is (P -> Q) <-> (~Q -> ~P) a tautology?"],
        recommended_scene_templates=["title_card", "diagram", "equation_display", "summary_card"],
        topic_aliases=["logic", "propositional", "truth_table", "tautology", "modus_ponens", "modus_tollens", "syllogism", "deduction", "inference"],
    ),
    TeachingConcept(
        concept_id="logic.puzzles.deductive",
        subject=SubjectArea.LOGIC,
        domain="logic",
        name_en="Deductive Logic Puzzles & Case Elimination",
        name_he="חידות לוגיות והוכחה בדרך השלילה",
        learning_objectives_en=[
            "Formalize all puzzle constraints and label/truth-teller rules cleanly.",
            "Systematically eliminate contradictory cases until a unique consistent assignment remains.",
            "Double-check that the final deduction satisfies every single constraint.",
        ],
        learning_objectives_he=[
            "לנסח את כל אילוצי החידה בצורה ברורה ופורמלית.",
            "לשלול באופן שיטתי מקרים סותרים עד שנותר פתרון יחיד ועקבי.",
            "לוודא שהמסקנה הסופית מקיימת את כל התנאים בחידה.",
        ],
        prior_knowledge_en=["Proof by contradiction", "Logical negation"],
        prior_knowledge_he=["הוכחה בדרך השלילה", "שלילה לוגית"],
        common_misconceptions_en=["Stopping at the first plausible case without verifying uniqueness or checking all constraints."],
        common_misconceptions_he=["עצירה במקרה סביר ראשון בלי לבדוק שכל התנאים מתקיימים."],
        explanation_strategies=["case_elimination_tree", "constraint_verification"],
        recommended_visuals=["diagram", "highlight_formula"],
        example_problems=["Three boxes are mislabeled Apples, Oranges, and Both. Which box do you pick from?"],
        recommended_scene_templates=["title_card", "diagram", "summary_card"],
        topic_aliases=["puzzle", "knights_knaves", "mislabeled", "case_elimination", "predicate"],
    ),
]
