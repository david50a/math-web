import re
from typing import Optional

from .models import DomainResult, SolutionStep, VerificationReport
from .tutor import tutor_manager


class AxiomOrchestrator:
    """
    Phase 4 Unified Orchestrator:
    Classifies domain (Programming, Physics, Logic, or Math), estimates difficulty,
    dispatches to the verified domain engine, and starts an interactive tutor session.
    """

    _LOGIC_PATTERNS = re.compile(
        r"(premise|conclusion|therefore|modus ponens|modus tollens|syllogism|"
        r"tautology|contradiction|truth table|propositional|predicate|"
        r"\bforall\b|\bexists\b|∀|∃|⊢|∴|"
        r"\|-|->|<->|¬|∧|∨|→|↔|\biff\b|\bimplies\b)",
        re.IGNORECASE,
    )
    _PROGRAMMING_PATTERNS = re.compile(
        r"(\bwrite a function\b|\bpython\b|\bcode\b|\balgorithm\b|\barray\b|\blist\b|"
        r"\bstring\b|\bsubstring\b|\bsubarray\b|\bintervals?\b|\bsorted\b|\bdistinct\b|\bsecond[- ]largest\b|"
        r"\btwo[- ]sum\b|\bpalindrome\b|\banagram\b|\bbinary search\b|\bsliding window\b|"
        r"\bfrequency\b|\bfrequent\b|\bmajority element\b|\bparentheses\b|\bbrackets\b|\bclimbing stairs\b|"
        r"\bfibonacci\b|\bprime\b|\bgcd\b|\bcomplexity\b|\bo\(n\)\b|\bdef\s+\w+)",
        re.IGNORECASE,
    )
    _PHYSICS_PATTERNS = re.compile(
        r"(\bvelocity\b|\bspeed\b|\bacceleration\b|\bkinematics\b|\bdisplacement\b|"
        r"\bmass\b|\bforce\b|\bnewton\b|\bkinetic energy\b|\bpotential energy\b|"
        r"\bwork\b|\bpower\b|\bmomentum\b|\bcentripetal\b|\bvoltage\b|\bcurrent\b|\bresistance\b|"
        r"\bwavelength\b|\bfrequency\b|\btorque\b|\bangular\b|\bspring\b|\bhooke\b|\binertia\b|"
        r"\bstarts from rest\b|\bcomes to a stop\b|\bdropped\b|\bfree fall\b|"
        r"\bm/s\b|\bkm/h\b|\bm/s\^2\b|\bkg\b|\bjoule|\bwatt|\bnewton|\bhz\b|\brad/s\b|\bn/m\b)",
        re.IGNORECASE,
    )

    def detect_domain(self, query: str) -> str:
        q = (query or "").strip()
        if not q:
            return "math"

        logic_score = len(self._LOGIC_PATTERNS.findall(q))
        prog_score = len(self._PROGRAMMING_PATTERNS.findall(q))
        phys_score = len(self._PHYSICS_PATTERNS.findall(q))

        # Strong syntactic signals
        if "|-" in q or "∴" in q or any(sym in q for sym in ("¬", "∧", "∨", "→", "↔")):
            logic_score += 3
        if re.search(r"\[.*\]", q) and prog_score > 0:
            prog_score += 2
        if re.search(r"\d+(\.\d+)?\s*(m/s\^2|m/s|km/h|kg|n\b|j\b|w\b|v\b|ohm)", q, re.I):
            phys_score += 2

        best_domain, best_score = max(
            [("programming", prog_score), ("physics", phys_score), ("logic", logic_score)],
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
        return "intermediate"

    def solve(
        self,
        query: str,
        domain: Optional[str] = None,
        explanation_style: str = "guided",
        interactive: bool = True,
    ) -> DomainResult:
        chosen = (domain or "auto").lower().strip()
        if chosen in ("auto", ""):
            chosen = self.detect_domain(query)

        difficulty = self.estimate_difficulty(query, chosen)

        if chosen == "programming":
            from ..programming.engine import solve_programming
            result = solve_programming(query, explanation_style=explanation_style)
        elif chosen == "physics":
            from ..physics.engine import solve_physics
            result = solve_physics(query, explanation_style=explanation_style)
        elif chosen == "logic":
            from ..logic.engine import solve_logic
            result = solve_logic(query, explanation_style=explanation_style)
        else:
            result = self._solve_math_fallback(query)

        if not result.difficulty:
            result.difficulty = difficulty
        elif result.difficulty == "intermediate" and difficulty != "intermediate":
            result.difficulty = difficulty

        if interactive and result.checkpoints:
            sess = tutor_manager.start_session(result, explanation_style=explanation_style)
            if sess is not None:
                result.metadata["tutor_session_id"] = sess.session_id

        result.metadata["explanation_style"] = explanation_style
        return result

    @staticmethod
    def _solve_math_fallback(query: str) -> DomainResult:
        from ..axiom import solve_axiom
        ax = solve_axiom(query)
        steps = [
            SolutionStep(
                index=i + 1,
                title=s.title,
                explanation=s.explanation,
                math_or_code=s.latex or s.expression or "",
                kind="latex" if s.latex else "text",
            )
            for i, s in enumerate(ax.explanation.steps)
        ]
        return DomainResult(
            domain="math",
            problem_text=query,
            success=ax.success,
            final_answer=ax.explanation.final_answer,
            steps=steps,
            verification=VerificationReport(
                verified=ax.verification.is_verified,
                method="Axiom 5-Layer Verifier",
                summary=ax.verification.notes if hasattr(ax.verification, "notes") else (
                    "Verified by Axiom constraint solver." if ax.verification.is_verified else "Verification incomplete."
                ),
            ),
            metadata={"execution_time_ms": ax.execution_time_ms},
        )


orchestrator = AxiomOrchestrator()
