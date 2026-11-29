import time
from typing import Dict, Any, Optional
from dataclasses import dataclass

from .layer1_input.interpreter import interpret_input, InterpretedInput
from .layer2_semantic.extractor import extract_semantics
from .layer2_semantic.semantic_model import SemanticProblem
from .layer3_math_model.builder import build_mathematical_model
from .layer3_math_model.constraint_system import ConstraintSystem
from .layer4_reasoning.strategy_planner import StrategyPlanner
from .layer4_reasoning.verifier import SolutionVerifier, AxiomVerificationResult
from .layer4_reasoning.state import ReasoningState
from .layer5_output.explainer import build_axiom_explanation, AxiomExplanationOutput

@dataclass
class AxiomFullResult:
    success: bool
    input_data: InterpretedInput
    semantics: SemanticProblem
    math_model: ConstraintSystem
    reasoning_state: ReasoningState
    verification: AxiomVerificationResult
    explanation: AxiomExplanationOutput
    execution_time_ms: float

def solve_axiom(raw_input: str, modality: str = "text") -> AxiomFullResult:
    """
    Executes the 5-Layer Axiom Word Problem & Mathematical Reasoning Engine:
    Layer 1: Input Interpretation (Text, Voice, OCR, Math Notation)
    Layer 2: Semantic Representation (Entities, Quantities, Relations)
    Layer 3: Mathematical Model (Constraint System, Symbolic ASTs)
    Layer 4: Generic Reasoning Engine (Operations, Strategy Search, Verifier)
    Layer 5: Explanation & Output (Derivations, Proofs, Pedagogical Narrative)
    """
    t_start = time.perf_counter()

    # Layer 1: Input Interpretation
    layer1_result = interpret_input(raw_input, modality=modality)

    # Layer 2: Semantic Representation
    layer2_result = extract_semantics(layer1_result)

    # Layer 3: Mathematical Model
    layer3_result = build_mathematical_model(layer2_result)

    # Layer 4: Generic Reasoning Engine
    planner = StrategyPlanner()
    layer4_state = planner.solve(layer3_result)
    verifier = SolutionVerifier()
    verification = verifier.verify(layer4_state)

    # Layer 5: Explanation & Output
    explanation = build_axiom_explanation(layer4_state, verification)

    total_time = (time.perf_counter() - t_start) * 1000.0

    return AxiomFullResult(
        success=layer4_state.is_solved(),
        input_data=layer1_result,
        semantics=layer2_result,
        math_model=layer3_result,
        reasoning_state=layer4_state,
        verification=verification,
        explanation=explanation,
        execution_time_ms=round(total_time, 2)
    )
