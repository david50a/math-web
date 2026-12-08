import re
import time
from typing import Optional

from .models import DomainResult, SolutionStep, VerificationReport
from .tutor import tutor_manager
from .math_router import solve_universal_math
from ..programming.engine import solve_programming
from ..physics.engine import solve_physics
from ..logic.engine import solve_logic


class AxiomOrchestrator:
    """
    Phase 4 Unified Orchestrator:
    Classifies domain (Programming, Physics, Logic, or Math), estimates difficulty,
    dispatches to the verified domain engine, and starts an interactive tutor session.
    """

    _LOGIC_PATTERNS = re.compile(
        r"(premise|conclusion|therefore|modus ponens|modus tollens|syllogism|"
        r"tautology|contradiction|truth table|propositional|predicate|"
        r"mislabeled|not labeled accurately|every single label|knight|knave|"
        r"always tells the truth|always lies|truth-teller|logic puzzle|\bdeduce\b|"
        r"\bforall\b|\bexists\b|∀|∃|⊢|∴|"
        r"\|-|->|<->|¬|∧|∨|→|↔|\biff\b|\bimplies\b)",
        re.IGNORECASE,
    )
    _PROGRAMMING_PATTERNS = re.compile(
        r"(\bwrite a function\b|\bpython\b|\bcode\b|\balgorithm\b|\barray\b|\blist\b|"
        r"\bstring\b|\bsubstring\b|\bsubarray\b|\bintervals?\b|\bsorted\b|\bdistinct\b|\bsecond[- ]largest\b|"
        r"\btwo[- ]sum\b|\bpalindrome\b|\banagram\b|\bbinary search\b|\bsliding window\b|"
        r"\bfrequency\b|\bfrequent\b|\bmajority element\b|\bparentheses\b|\bbrackets\b|\bclimbing stairs\b|"
        r"\bfibonacci\b|\bprime\b|\bgcd\b|\bcomplexity\b|\bo\(n\)\b|\bdef\s+\w+|"
        r"\bfactorial\b|\bfizzbuzz\b|\bvowels?\b|\bmissing number\b|\bsingle number\b|\bpower of two\b|"
        r"\btranspose\b|\bflatten\b|\bmergesort\b|\bquicksort\b|\brotate array\b|\bsum of digits\b|"
        r"\blongest\s+(?:word|string|common\s+prefix)\b|\bshortest\s+(?:word|string)\b|\b(?:largest|smallest|biggest)\s+word\b|"
        r"\breverse\s+words\b|\bfilter\s+(?:even|odd)\b)",
        re.IGNORECASE,
    )
    _PHYSICS_PATTERNS = re.compile(
        r"(\bvelocity\b|\bspeed\b|\bacceleration\b|\bkinematics\b|\bdisplacement\b|"
        r"\bmass\b|\bforce\b|\bweight\b|\bnewton|\bkinetic energy\b|\bpotential energy\b|"
        r"\bwork\b|\bpower\b|\bmomentum\b|\bimpulse\b|\bcentripetal\b|\bvoltage\b|\bcurrent\b|\bresistance\b|"
        r"\bdensity\b|\bpressure\b|\bwavelength\b|\bfrequency\b|\bperiod\b|\bcharge\b|\btorque\b|\bangular\b|\bspring\b|\bhooke\b|\binertia\b|"
        r"\bstarts from rest\b|\bcomes to a stop\b|\bdropped\b|\bfree fall\b|"
        r"\bm/s\b|\bkm/h\b|\bm/s\^2\b|\bkg/m\^3\b|\bkg\b|\bjoule|\bwatt|\bnewton|\bhz\b|\brad/s\b|\bn/m\b|\bpa\b|\bkpa\b)",
        re.IGNORECASE,
    )

    _MATH_STRONG_PATTERNS = re.compile(
        r"(\bderive\b|\bderivative\b|\bdifferentiate\b|\bintegrate\b|\bintegral\b|\bantiderivative\b|"
        r"\blimit\b|\blim\b|\beigen|\bdeterminant\b|\bdet\(|\brref\b|\bcramer\b|"
        r"\btaylor\b|\bmaclaurin\b|\bseries\s+expansion\b|\bsummation\b|\bsum\s+of\b|"
        r"\bdifferential\s+equation\b|\bode\b|dy\s*/\s*d[a-z]|d\^?2\s*y\s*/\s*d[a-z]\^?2|y''|y'|"
        r"\bpartial\s+derivative\b|∂/∂|\bsecond\s+derivative\b|\bthird\s+derivative\b|"
        r"\bmean\b|\bmedian\b|\bvariance\b|\bstd_?dev\b|\bstandard deviation\b|\bregression\b|\banova\b|\bchi_?square\b|\bt_?test\b|"
        r"\bdot\(|\bcross\(|\bpolar\(|\broots\(|\bfactor\b|\bexpand\b|\bsimplify\b|"
        r"\bsolve\s+(?:for|the\s+equation|the\s+system|the\s+inequality)\b|\bquadratic\b|\bhypotenuse\b|\barea\s+of\b|\bperimeter\b)",
        re.IGNORECASE,
    )

    def detect_domain(self, query: str) -> str:
        q = (query or "").strip()
        if not q:
            return "math"

        logic_score = len(self._LOGIC_PATTERNS.findall(q))
        prog_score = len(self._PROGRAMMING_PATTERNS.findall(q))
        phys_score = len(self._PHYSICS_PATTERNS.findall(q))
        math_score = len(self._MATH_STRONG_PATTERNS.findall(q)) * 2

        # Strong syntactic signals
        if "|-" in q or "∴" in q or any(sym in q for sym in ("¬", "∧", "∨", "→", "↔")):
            logic_score += 3
        if re.search(r"\[.*\]", q) and prog_score > 0:
            prog_score += 2
        if re.search(r"\[\s*\[.*\]\s*\]", q):
            math_score += 3
        if re.search(r"\d+(\.\d+)?\s*(m/s\^2|m/s|km/h|kg|n\b|j\b|w\b|v\b|ohm)", q, re.I):
            # Distance + time speed word problems like "travels 150 km in 3 hours" stay in math unless physics cues present
            if re.search(r"(m/s\^2|kg|newton|\bn\b|\bj\b|\bw\b|\bohm|hz|kinetic|potential|force|acceleration|momentum|torque|spring|wavelength|starts from rest|dropped)", q, re.I):
                phys_score += 2
        if "=" in q and prog_score == 0 and phys_score == 0 and logic_score == 0:
            math_score += 2

        best_domain, best_score = max(
            [("math", math_score), ("programming", prog_score), ("physics", phys_score), ("logic", logic_score)],
            key=lambda kv: kv[1],
        )
        if best_score > 0:
            return best_domain
        return "math"

    def estimate_difficulty(self, query: str, domain: str) -> str:
        q = (query or "").lower()
        words = len(q.split())
        if domain == "programming":
            if any(k in q for k in ("dynamic programming", "dp", "graph", "sliding window", "subarray", "parentheses", "binary search")):
                return "intermediate" if words < 40 else "advanced"
            if any(k in q for k in ("two sum", "second largest", "second-largest", "anagram", "first unique", "majority")):
                return "intermediate"
            return "beginner"
        if domain == "physics":
            if any(k in q for k in ("two-step", "centripetal", "momentum", "potential energy", "force", "acceleration")) and words > 22:
                return "intermediate"
            if words > 35:
                return "advanced"
            return "beginner" if words < 18 else "intermediate"
        if domain == "logic":
            ops = len(re.findall(r"(->|<->|&|\||¬|∧|∨|→|↔|\bimplies\b|\band\b|\bor\b)", q))
            if ops >= 4 or "syllogism" in q or "de morgan" in q:
                return "intermediate" if ops < 7 else "advanced"
            return "beginner"
        # Math difficulty estimation based on mathematical structure & topic complexity
        if any(
            k in q
            for k in (
                "differential equation", "ode", "y''", "dy/dx",
                "taylor", "maclaurin", "series", "partial", "∂",
                "second derivative", "2nd derivative", "third derivative", "3rd derivative",
                "d^2", "d^3", "eigen", "anova", "chi_square", "chi-square",
                "summation", "oo", "infinity",
            )
        ):
            return "advanced"
        if "integrate" in q and "from" in q and "to" in q:
            return "advanced"
        if any(
            k in q
            for k in (
                "derivative", "differentiate", "derive", "integral", "integrate",
                "limit", "lim(", "quadratic", "x^2", "x**2", "sin(", "cos(", "tan(",
                "ln(", "log(", "det(", "matrix", "inv(", "rref", "dot(", "cross(",
                "variance", "standard deviation", "regression", "and ",
            )
        ):
            return "intermediate"
        if words <= 14 and not any(k in q for k in ("^3", "**3", "^4", "**4")):
            return "beginner"
        return "intermediate"

    def solve(
        self,
        query: str,
        domain: Optional[str] = None,
        explanation_style: str = "guided",
        interactive: bool = True,
    ) -> DomainResult:
        t0 = time.perf_counter()
        chosen = (domain or "auto").lower().strip()
        if chosen in ("auto", ""):
            chosen = self.detect_domain(query)

        difficulty = self.estimate_difficulty(query, chosen)

        if chosen == "programming":
            result = solve_programming(query, explanation_style=explanation_style)
        elif chosen == "physics":
            result = solve_physics(query, explanation_style=explanation_style)
        elif chosen == "logic":
            result = solve_logic(query, explanation_style=explanation_style)
        else:
            result = self._solve_math_fallback(query, explanation_style=explanation_style)

        if not result.difficulty:
            result.difficulty = difficulty
        elif result.difficulty == "intermediate" and difficulty != "intermediate":
            result.difficulty = difficulty

        if interactive and result.checkpoints:
            sess = tutor_manager.start_session(result, explanation_style=explanation_style)
            if sess is not None:
                result.metadata["tutor_session_id"] = sess.session_id

        result.metadata["explanation_style"] = explanation_style
        result.metadata.setdefault("execution_time_ms", round((time.perf_counter() - t0) * 1000.0, 2))
        try:
            from ..assets_dataset import match_illustrations
            result.metadata["illustrations"] = match_illustrations(query, domain=chosen, limit=3)
        except Exception:
            pass
        return result

    @staticmethod
    def _solve_math_fallback(query: str, explanation_style: str = "guided") -> DomainResult:
        return solve_universal_math(query, explanation_style=explanation_style)


orchestrator = AxiomOrchestrator()
