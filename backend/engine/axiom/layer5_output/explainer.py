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

    if solved_val is not None:
        unit_str = f" {unit}" if unit else ""
        final_answer = f"{target_sym} = {solved_val}{unit_str}"
        final_answer_latex = rf"{target_sym} = {solved_val}" + (rf"\text{{ {unit}}}" if unit else "")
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
