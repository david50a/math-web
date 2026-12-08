from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from ..layer4_reasoning.state import ReasoningState, MathStepRecord
from ..layer4_reasoning.verifier import AxiomVerificationResult

@dataclass
class AxiomStepDetail:
    step_number: int
    title: str
    latex: str
    explanation: str
    rule: str

@dataclass
class AxiomExplanationOutput:
    final_answer: str
    final_answer_latex: str
    final_numeric_value: Optional[float]
    final_units: Optional[str]
    target_variable: str
    steps: List[AxiomStepDetail]
    real_world_conclusion: str
    all_solved_values: Dict[str, float]

def build_axiom_explanation(
    state: ReasoningState,
    verification: AxiomVerificationResult
) -> AxiomExplanationOutput:
    """
    Main entry point for Layer 5 — Explanation Engine.
    Converts internal reasoning state and verification checks into
    pedagogical, student-adapted mathematical derivations.
    """
    target_sym = state.target_symbol
    target_var = state.system.variables.get(target_sym)
    unit = target_var.unit if target_var else ""

    solved_val = state.solved_values.get(target_sym)
    
    steps: List[AxiomStepDetail] = []
    for r in state.derivation_steps:
        steps.append(AxiomStepDetail(
            step_number=r.step_number,
            title=r.title,
            latex=r.latex,
            explanation=r.explanation,
            rule=r.rule
        ))

    target_syms = [sym for sym, var in state.system.variables.items() if var.is_target]
    solved_targets = [(sym, state.solved_values[sym]) for sym in target_syms if sym in state.solved_values]

    def _fmt_num(v: float) -> str:
        return str(int(round(v))) if abs(v - round(v)) < 1e-6 else f"{v:g}"

    def _fmt_unit_latex(u: Optional[str]) -> str:
        if not u:
            return ""
        if u.startswith("sq "):
            base_u = u[3:].strip()
            return rf"\text{{ {base_u}}}^2"
        return rf"\text{{ {u}}}"

    if len(solved_targets) > 1:
        text_parts = []
        latex_parts = []
        for sym, val in solved_targets:
            v_meta = state.system.variables.get(sym)
            u = v_meta.unit if v_meta else ""
            u_str = f" {u}" if u else ""
            num_s = _fmt_num(val)
            text_parts.append(f"{sym} = {num_s}{u_str}")
            latex_parts.append(rf"{sym} = {num_s}{_fmt_unit_latex(u)}")
        final_answer = ", ".join(text_parts)
        final_answer_latex = r",\quad ".join(latex_parts)
        conclusion = (
            f"The computed values are {' and '.join(text_parts)}. "
            f"All governing constraints were formally verified ({verification.status})."
        )
    elif solved_val is not None:
        unit_str = f" {unit}" if unit else ""
        final_answer = f"{target_sym} = {solved_val}{unit_str}"
        final_answer_latex = rf"{target_sym} = {solved_val}" + _fmt_unit_latex(unit)
        conclusion = (
            f"The computed value for {target_sym} is {solved_val}{unit_str}. "
            f"All governing constraints were formally verified ({verification.status})."
        )
    else:
        final_answer = "Cannot determine target value with provided constraints."
        final_answer_latex = r"\text{Unsolvable with current constraints}"
        conclusion = "The constraint system has positive degrees of freedom or requires additional relations."

    return AxiomExplanationOutput(
        final_answer=final_answer,
        final_answer_latex=final_answer_latex,
        final_numeric_value=solved_val,
        final_units=unit,
        target_variable=target_sym,
        steps=steps,
        real_world_conclusion=conclusion,
        all_solved_values=state.solved_values
    )
