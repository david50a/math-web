"""
Narration Planner
=================

Transforms mathematical expressions and verified solution steps into natural,
warm, human teacher narration (never robotic symbol readouts) in English and
Hebrew across all 4 explanation levels.
"""

from __future__ import annotations

import re
from typing import List

from ..models.lesson_schema import ExplanationLevel, LanguageCode
from ..models.solution_schema import NormalizedSolution, VerifiedStep


_EN_REPLACEMENTS = [
    # Coding / Big-O & operators
    (r"\bO\(n\s*log\s*n\)", "Big O of n log n"),
    (r"\bO\(log\s*n\)", "Big O of log n"),
    (r"\bO\(n\^2\)", "Big O of n squared"),
    (r"\bO\(n\)", "Big O of n"),
    (r"\bO\(1\)", "constant time Big O of 1"),
    (r"!=", " is not equal to "),
    (r"==", " equals "),
    (r"<=", " is less than or equal to "),
    (r">=", " is greater than or equal to "),
    # Logic connectives & quantifiers
    (r"<->|↔|\\iff", " if and only if "),
    (r"->|→|\\implies|\\rightarrow", " implies "),
    (r"\|-|⊢|\\vdash", " proves "),
    (r"∴", " therefore "),
    (r"∀|\\forall", " for all "),
    (r"∃|\\exists", " there exists "),
    (r"¬|\\lnot|\\neg", " not "),
    (r"∧|\\land|\\wedge", " and "),
    (r"∨|\\lor|\\vee", " or "),
    # Physics SI units
    (r"\bm/s\^2\b", "meters per second squared"),
    (r"\bm/s\b", "meters per second"),
    (r"\bkm/h\b", "kilometers per hour"),
    (r"\bkg\b", "kilograms"),
    (r"\bhz\b", "hertz"),
    (r"Ω", "ohms"),
    # Math LaTeX
    (r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1 over \2"),
    (r"\\dfrac\{([^{}]+)\}\{([^{}]+)\}", r"\1 over \2"),
    (r"\\sqrt\{([^{}]+)\}", r"the square root of \1"),
    (r"\\text\{([^{}]+)\}", r"\1"),
    (r"\\quad|\\qquad|\\,", " "),
    (r"\\pm", "plus or minus"),
    (r"\\cdot|\\times", "times"),
    (r"\\int", "the integral of"),
    (r"\\det", "the determinant of"),
    (r"\\sin", "sine of"),
    (r"\\cos", "cosine of"),
    (r"\\tan", "tangent of"),
    (r"\^2\b|\^\{2\}", " squared"),
    (r"\^3\b|\^\{3\}", " cubed"),
    (r"\^\{?([0-9]+)\}?", r" to the power of \1"),
    (r"=", " equals "),
    (r"\+", " plus "),
    (r"(?<=[a-zA-Z0-9)])\s*-\s*(?=[a-zA-Z0-9(])", " minus "),
    (r"\*", " times "),
]

_HE_REPLACEMENTS = [
    # Coding / Big-O
    (r"\bO\(n\s*log\s*n\)", "או של n לוג n"),
    (r"\bO\(log\s*n\)", "או של לוג n"),
    (r"\bO\(n\^2\)", "או של n בריבוע"),
    (r"\bO\(n\)", "או של n"),
    (r"\bO\(1\)", "זמן קבוע או של 1"),
    # Logic connectives
    (r"<->|↔|\\iff", " אם ורק אם "),
    (r"->|→|\\implies|\\rightarrow", " גורר "),
    (r"\|-|⊢|\\vdash", " מוכיח את "),
    (r"∴", " לכן "),
    (r"∀|\\forall", " לכל "),
    (r"∃|\\exists", " קיים "),
    (r"¬|\\lnot|\\neg", " שלילה של "),
    (r"∧|\\land|\\wedge", " וגם "),
    (r"∨|\\lor|\\vee", " או "),
    # Physics SI units
    (r"\bm/s\^2\b", "מטר לשנייה בריבוע"),
    (r"\bm/s\b", "מטר לשנייה"),
    (r"\bkm/h\b", "קילומטר לשעה"),
    (r"\bkg\b", "קילוגרם"),
    # Math LaTeX
    (r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1 חלקי \2"),
    (r"\\dfrac\{([^{}]+)\}\{([^{}]+)\}", r"\1 חלקי \2"),
    (r"\\sqrt\{([^{}]+)\}", r"שורש של \1"),
    (r"\\text\{or\}", "או"),
    (r"\\text\{([^{}]+)\}", r"\1"),
    (r"\\quad|\\qquad|\\,", " "),
    (r"\\pm", "פלוס או מינוס"),
    (r"\\cdot|\\times", "כפול"),
    (r"\\int", "האינטגרל של"),
    (r"\^2\b|\^\{2\}", " בריבוע"),
    (r"\^3\b|\^\{3\}", " בשלישית"),
    (r"\^\{?([0-9]+)\}?", r" בחזקת \1"),
    (r"=", " שווה "),
    (r"\+", " ועוד "),
    (r"(?<=[a-zA-Z0-9)])\s*-\s*(?=[a-zA-Z0-9(])", " פחות "),
    (r"\*", " כפול "),
]


def math_to_spoken(expr: str, language: LanguageCode = LanguageCode.EN) -> str:
    """Translates raw math or LaTeX notation into natural spoken English or Hebrew."""
    text = (expr or "").replace("$", " ")
    replacements = _HE_REPLACEMENTS if language == LanguageCode.HE else _EN_REPLACEMENTS
    for pat, repl in replacements:
        text = re.sub(pat, repl, text)
    text = re.sub(r"\\[a-zA-Z]+", " ", text)
    text = text.replace("{", " ").replace("}", " ").replace("\\", " ")
    return re.sub(r"\s+", " ", text).strip()


def condense_visual_narration(text: str, language: LanguageCode = LanguageCode.EN) -> str:
    """
    When concrete VisualProp illustrations are already visible on screen, keep
    narration crisp and avoid repeating identical noun phrases over and over.
    """
    s = re.sub(r"\s+", " ", (text or "").strip())
    if not s:
        return s

    if language == LanguageCode.EN:
        # Collapse repetitive "apples and oranges" mentions after the first occurrence
        seen_ao = False

        def _dedup_ao(m: re.Match) -> str:
            nonlocal seen_ao
            if not seen_ao:
                seen_ao = True
                return m.group(0)
            return "the mix"

        s = re.sub(r"\b(?:both\s+)?apples\s+(?:and|&)\s+oranges\b", _dedup_ao, s, flags=re.IGNORECASE)

        # Collapse repeated "the box labeled X" after the first mention
        seen_box_lbl = 0

        def _dedup_box(m: re.Match) -> str:
            nonlocal seen_box_lbl
            seen_box_lbl += 1
            return m.group(0) if seen_box_lbl <= 1 else f"the {m.group(1)} crate"

        s = re.sub(r"\bthe\s+box\s+labeled\s+[\"']?([A-Za-z &]+)[\"']?", _dedup_box, s, flags=re.IGNORECASE)

    return re.sub(r"\s+", " ", s).strip()


class NarrationPlanner:
    """Builds natural teacher narration for intro, steps, graphs, and conclusions."""

    def build_intro_narration(
        self,
        solution: NormalizedSolution,
        level: ExplanationLevel,
        language: LanguageCode,
    ) -> str:
        dom = solution.domain.value
        spoken_prob = math_to_spoken(solution.problem_input if dom in ("physics", "computer_science", "logic") else solution.problem_latex, language)

        if dom == "physics":
            if language == LanguageCode.HE:
                return f"ברוכים הבאים לשיעור הפיזיקה שלנו! ננתח את הבעיה: {spoken_prob}, נזהה את הגדלים הנתונים ביחידות SI ונבחר את החוק הפיזיקלי המתאים."
            if level == ExplanationLevel.BEGINNER:
                return f"Welcome to this physics walkthrough! Let's break down our scenario calmly: {spoken_prob}. We will list every known quantity in SI units, pick the right physical law, and check our units at the end."
            return f"Let's solve this physics problem systematically: {spoken_prob}. We will connect the known physical quantities through verified laws and confirm dimensional consistency."

        if dom == "computer_science":
            if language == LanguageCode.HE:
                return f"ברוכים הבאים לשיעור מדעי המחשב והאלגוריתמים! נפתור יחד: {spoken_prob}, נבין את האסטרטגיה, נעקוב אחר הקוד ונבדוק את הסיבוכיות."
            if level == ExplanationLevel.BEGINNER:
                return f"Welcome! Today we are designing a clean algorithm for: {spoken_prob}. We'll understand the strategy first, trace the Python code line by line, and analyze its time and space complexity."
            return f"Let's engineer an efficient solution for: {spoken_prob}, tracing the key invariant, verified Python code, and Big-O complexity."

        if dom == "logic":
            if language == LanguageCode.HE:
                return f"ברוכים הבאים לשיעור הלוגיקה הפורמלית! נבחן את הטיעון: {spoken_prob}, נפרק את ההנחות ונסיק את המסקנה שלב אחר שלב."
            if level == ExplanationLevel.BEGINNER:
                return f"Welcome to our formal logic lesson! Let's carefully inspect: {spoken_prob}. We'll lay out every premise, apply valid inference rules one move at a time, and verify our conclusion."
            return f"Let's analyze this logical problem rigorously: {spoken_prob}, moving from formal premises through verified inference rules to a proven conclusion."

        if language == LanguageCode.HE:
            if level == ExplanationLevel.BEGINNER:
                return f"שלום וברוכים הבאים! היום נפתור יחד, צעד אחר צעד וברוגע, את התרגיל: {spoken_prob}."
            if level == ExplanationLevel.ADVANCED:
                return f"בואו ננתח ביעילות את הפתרון של {spoken_prob} באמצעות {solution.method_used}."
            return f"ברוכים הבאים לשיעור הקצר שלנו. נפתור כעת את {spoken_prob} ונבין את ההיגיון מאחורי כל שלב."

        if level == ExplanationLevel.BEGINNER:
            return (
                f"Welcome! Let's walk through this problem together, one calm and clear step at a time: "
                f"{spoken_prob}. Don't worry—we'll explain the intuition behind every move."
            )
        if level == ExplanationLevel.ADVANCED:
            return f"Let's solve {spoken_prob} directly using {solution.method_used}, focusing on the key structural transformations."
        if level == ExplanationLevel.DETAILED:
            return (
                f"Welcome to this in-depth walkthrough. Today we are solving {spoken_prob}. "
                f"We will justify each verified transformation and double-check our final answer."
            )
        return f"Let's solve {spoken_prob} together and see how each verified mathematical step leads cleanly to the answer."

    def build_step_narration(
        self,
        step: VerifiedStep,
        step_pos: int,
        total_steps: int,
        level: ExplanationLevel,
        language: LanguageCode,
    ) -> str:
        spoken_expr = math_to_spoken(step.expression.latex, language) if step.expression else ""
        rule = (step.rule_used or "").strip()
        title_low = step.title.lower()

        if language == LanguageCode.HE:
            if "factor" in title_low:
                base = (
                    f"בשלב הזה נפרק את המשוואה לגורמים ונקבל: {spoken_expr}. "
                    f"פירוק לגורמים הופך סכום למכפלה, וכך קל הרבה יותר למצוא את השורשים."
                )
            elif "zero product" in title_low:
                base = (
                    f"כעת נשתמש בתכונת מכפלת האפס: אם מכפלה של שני ביטויים שווה אפס, לפחות אחד מהם חייב להיות אפס. "
                    f"לכן נקבל: {spoken_expr}."
                )
            elif "final" in title_low or step.step_type == "result":
                base = f"נבודד את המשתנה בכל משוואה ונקבל את הפתרונות המאומתים: {spoken_expr}."
            else:
                lead = "ראשית, " if step_pos == 1 else ("לבסוף, " if step_pos == total_steps else "בשלב הבא, ")
                base = f"{lead}{step.description}"
                if spoken_expr:
                    base += f" כלומר, {spoken_expr}."
            if level in (ExplanationLevel.BEGINNER, ExplanationLevel.DETAILED):
                base += " קחו רגע לראות כיצד כל איבר עובר לשלב הבא."
            return re.sub(r"\s+", " ", base).strip()

        # English teacher-style narration
        if "factor" in title_low:
            if level == ExplanationLevel.BEGINNER:
                return (
                    f"Now comes the clever step: factoring! We rewrite the quadratic as a product of two binomials, "
                    f"giving {spoken_expr}. Notice that multiplying these two factors back together gives our exact original equation."
                )
            return f"Factoring the quadratic expression transforms it cleanly into {spoken_expr}."

        if "zero product" in title_low:
            return (
                f"Next, we apply the Zero Product Property. Whenever two factors multiply to zero, "
                f"at least one of them must equal zero, which gives us {spoken_expr}."
            )

        if "final" in title_low or step.step_type == "result":
            return f"Solving each simple equation isolates our variable, giving the verified final solutions: {spoken_expr}."

        if step_pos == 1:
            prefix = "First, let's look closely at what we are given."
        elif step_pos == total_steps:
            prefix = "Finally, we arrive at our result."
        else:
            prefix = f"Next, using {rule}," if rule and rule != "Problem Statement" else "Moving to the next step,"

        body = f"{prefix} {step.description}"
        if spoken_expr and spoken_expr.lower() not in body.lower():
            body += f" That gives us {spoken_expr}."

        if level == ExplanationLevel.DETAILED and step.transformation and step.transformation.rule_name:
            body += f" This move is mathematically valid by {step.transformation.rule_name}."
        return re.sub(r"\s+", " ", body).strip()

    def build_graph_narration(
        self,
        solution: NormalizedSolution,
        language: LanguageCode,
    ) -> str:
        dom = solution.domain.value
        if dom == "physics" and solution.graph_spec is not None:
            if language == LanguageCode.HE:
                return "בואו נראה זאת גם בגרף הפיזיקלי! העקומה ממחישה כיצד הגודל הפיזיקלי משתנה ומאשרת את הערך הסופי שלנו."
            return (
                "Let's visualize the physics on a live graph! Plotting the physical relationship lets us see "
                "how the quantity evolves and directly confirms our calculated value."
            )
        if dom == "physics":
            if language == LanguageCode.HE:
                return "נסכם את הזרימה הפיזיקלית: מהנתונים ביחידות SI, דרך החוק הפיזיקלי, ועד לתוצאה הסופית המאומתת."
            return "Here is the complete physical model at a glance: known SI quantities feed into our governing law to produce the verified target."

        if dom == "computer_science":
            comp = solution.metadata.get("complexity") or {}
            t_c = math_to_spoken(str(comp.get("time") or "O(n)"), language)
            s_c = math_to_spoken(str(comp.get("space") or "O(n)"), language)
            if language == LanguageCode.HE:
                return f"מבט-על על זרימת האלגוריתם: הקלט מעובד ביעילות בסיבוכיות זמן של {t_c} וסיבוכיות מקום של {s_c}, ועובר את כל בדיקות האוטומציה."
            return (
                f"Let's step back and see the full algorithmic dataflow. Our solution transforms the input cleanly "
                f"in {t_c} time and {s_c} space, verified against every automated test case."
            )

        if dom == "logic":
            if language == LanguageCode.HE:
                return "תרשים ההיסק מציג בבירור את השרשרת הלוגית: מההנחות הנתונות, דרך כלל ההיסק התקף, ועד למסקנה המוכחת."
            return (
                "Look at the complete deductive chain: our formal premises connect through a valid inference rule "
                "directly to the proven conclusion, leaving zero logical gaps."
            )

        roots = solution.graph_spec.roots if solution.graph_spec else []
        if language == LanguageCode.HE:
            if roots:
                roots_txt = " ו-".join(f"{r:g}" for r in roots)
                return f"בואו נראה זאת גם גרפית! הגרף חותך את ציר ה-x בדיוק בנקודות {roots_txt}, מה שמאשר חזותית את הפתרון שלנו."
            return "הגרף ממחיש חזותית את התנהגות הפונקציה ואת המשמעות הגאומטרית של הפתרון."

        if roots:
            roots_txt = " and ".join(f"x equals {r:g}" for r in roots)
            return (
                f"Let's visualize what we just discovered! Plotting the curve shows it crosses the horizontal axis "
                f"at exactly {roots_txt}, confirming our algebraic roots geometrically."
            )
        return "Visualizing the function on the coordinate plane connects our symbolic steps directly to the shape of the curve."

    def build_conclusion_narration(
        self,
        solution: NormalizedSolution,
        language: LanguageCode,
    ) -> str:
        spoken_ans = math_to_spoken(solution.final_answer_latex, language)
        if language == LanguageCode.HE:
            return f"לסיכום, הפתרון הסופי והמאומת הוא: {spoken_ans}. כל הכבוד על ההתמדה!"
        return (
            f"To wrap up, we verified every step and confirmed our final answer: {spoken_ans}. "
            f"If any step felt fast, click on it anytime and ask why we did it!"
        )
