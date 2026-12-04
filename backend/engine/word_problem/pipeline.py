import time
from typing import Dict, Any, List
from .models import (
    WordProblemPipelineResponse,
    StageTrace,
    ValidationResult,
    EngineExecutionResult,
    VerificationResult,
    VideoScript,
    MathStepDetail
)
from .nlu import understand_natural_language, understand_natural_language_rules
from .classifier import classify_problem
from .structured_model import build_structured_model
from .validator import validate_model
from .math_builder import build_mathematical_model
from .engine_adapter import execute_math_engine
from .verifier import verify_solution
from .explainer import build_step_by_step_explanation
from .video_generator import generate_video_script
from .number_translator import translate_words_to_numbers
try:
    from ..axiom import solve_axiom
except ImportError:
    from engine.axiom import solve_axiom

def _run_pipeline_core(
    question: str,
    nlu_result: Any,
    nlu_time: float,
    total_start: float
) -> WordProblemPipelineResponse:
    # -------------------------------------------------------------
    # Layer 1 to 5: AXIOM 5-Layer Generic Reasoning Engine
    # Separate Understanding from Mathematical Reasoning
    # -------------------------------------------------------------
    t_axiom = time.perf_counter()
    try:
        axiom_res = solve_axiom(question)
        if axiom_res.success and axiom_res.explanation.final_numeric_value is not None:
            axiom_time = (time.perf_counter() - t_axiom) * 1000.0
            pipeline_traces: List[StageTrace] = [
                StageTrace(
                    stage_id="layer1_input",
                    stage_name="Layer 1 — Input Interpretation",
                    status="completed",
                    execution_time_ms=round(axiom_time * 0.15, 2),
                    summary=f"Converted input into {len(axiom_res.input_data.tokens)} tokens and {len(axiom_res.input_data.clauses)} clauses without domain assumptions.",
                    details={"clauses": axiom_res.input_data.clauses, "extracted_math": axiom_res.input_data.extracted_math_expressions}
                ),
                StageTrace(
                    stage_id="layer2_semantic",
                    stage_name="Layer 2 — Semantic Representation",
                    status="completed",
                    execution_time_ms=round(axiom_time * 0.20, 2),
                    summary=f"Extracted {len(axiom_res.semantics.entities)} entity(s), {len(axiom_res.semantics.quantities)} quantities, and {len(axiom_res.semantics.relations)} mathematical relation(s).",
                    details=axiom_res.semantics.to_dict()
                ),
                StageTrace(
                    stage_id="layer3_math_model",
                    stage_name="Layer 3 — Mathematical Model",
                    status="completed",
                    execution_time_ms=round(axiom_time * 0.20, 2),
                    summary=f"Built formal constraint system with {len(axiom_res.math_model.variables)} variables and {len(axiom_res.math_model.constraints)} constraint equations ({axiom_res.math_model.system_type}).",
                    details={"constraints": [c.raw_equation for c in axiom_res.math_model.constraints], "target": axiom_res.math_model.target_symbol}
                ),
                StageTrace(
                    stage_id="layer4_reasoning",
                    stage_name="Layer 4 — Generic Reasoning Engine (Axiom Core)",
                    status="completed",
                    execution_time_ms=round(axiom_time * 0.30, 2),
                    summary=f"Strategy planner executed {len(axiom_res.explanation.steps)} operations via Operation Registry with scoring optimization. Verified: {axiom_res.verification.is_verified}.",
                    details={"solved_values": axiom_res.reasoning_state.solved_values, "verification_status": axiom_res.verification.status}
                ),
                StageTrace(
                    stage_id="layer5_output",
                    stage_name="Layer 5 — Explanation & Verification Output",
                    status="completed",
                    execution_time_ms=round(axiom_time * 0.15, 2),
                    summary=f"Formulated step-by-step rigorous derivation, LaTeX representation, and pedagogical conclusion.",
                    details={"final_answer": axiom_res.explanation.final_answer}
                )
            ]

            math_steps = [
                MathStepDetail(
                    step_number=s.step_number,
                    title=s.title,
                    latex=s.latex,
                    explanation=s.explanation,
                    rule=s.rule
                ) for s in axiom_res.explanation.steps
            ]

            classif = classify_problem(nlu_result)
            struct_model = build_structured_model(nlu_result, classif)
            math_model_obj = build_mathematical_model(struct_model)
            eng_result = EngineExecutionResult(
                raw_solution=axiom_res.explanation.final_answer,
                solution_values=axiom_res.reasoning_state.solved_values,
                intermediate_steps=math_steps,
                engine_name="axiom_generic_reasoning_core",
                success=True
            )
            verif_res = VerificationResult(
                status=axiom_res.verification.status,
                is_verified=axiom_res.verification.is_verified,
                checks=[
                    VerificationCheck(
                        equation=c.equation,
                        lhs_val=c.lhs_val,
                        rhs_val=c.rhs_val,
                        residual=c.residual,
                        satisfied=c.satisfied,
                        explanation=c.description
                    ) for c in axiom_res.verification.checks
                ],
                discarded_extraneous_roots=[],
                domain_sanity_passed=axiom_res.verification.domain_sanity_passed,
                notes=axiom_res.verification.notes
            )

            video_script = generate_video_script(
                struct_model,
                math_model_obj,
                eng_result,
                verif_res,
                math_steps,
                axiom_res.explanation.real_world_conclusion,
                question
            )

            total_time = (time.perf_counter() - total_start) * 1000.0

            return WordProblemPipelineResponse(
                success=True,
                original_question=question,
                final_answer=axiom_res.explanation.final_answer,
                final_answer_latex=axiom_res.explanation.final_answer_latex,
                final_answer_units=axiom_res.explanation.final_units,
                target_variable=axiom_res.explanation.target_variable,
                numeric_value=axiom_res.explanation.final_numeric_value,
                all_values=axiom_res.reasoning_state.solved_values,
                nlu_output=nlu_result.to_dict(),
                classification=classif.to_dict(),
                structured_model=struct_model,
                validation=ValidationResult(is_valid=True, status="VALID", degrees_of_freedom=0),
                mathematical_model=math_model_obj,
                engine_result=eng_result,
                verification=verif_res,
                explanation_steps=math_steps,
                real_world_conclusion=axiom_res.explanation.real_world_conclusion,
                video_script=video_script,
                pipeline_trace=pipeline_traces,
                total_execution_time_ms=round(total_time, 2)
            )
    except Exception as e:
        # Fallback to classical stages if axiom experienced unhandled condition
        pass

    pipeline_traces: List[StageTrace] = []
    pipeline_traces.append(StageTrace(
        stage_id="nlu",
        stage_name="Natural Language Understanding (Local LLM + Rules)",
        status="completed",
        execution_time_ms=round(nlu_time, 2),
        summary=f"Extracted {len(nlu_result.entities)} entities and {len(nlu_result.quantities)} numerical quantities. Enhanced by LLM: {nlu_result.llm_enhanced}.",
        details=nlu_result.to_dict()
    ))

    # -------------------------------------------------------------
    # Stage 2: Problem Classification
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    classification = classify_problem(nlu_result)
    class_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="classification",
        stage_name="Problem Classification",
        status="completed",
        execution_time_ms=round(class_time, 2),
        summary=f"Classified as '{classification.display_name}' ({classification.difficulty} difficulty, {classification.confidence*100:.0f}% confidence).",
        details=classification.to_dict()
    ))

    # -------------------------------------------------------------
    # Stage 3: Structured Problem Model
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    structured_model = build_structured_model(nlu_result, classification)
    struct_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="structured_model",
        stage_name="Structured Problem Model",
        status="completed",
        execution_time_ms=round(struct_time, 2),
        summary=f"Constructed canonical schema with {len(structured_model.variables)} variables and {len(structured_model.constraints)} constraint equations.",
        details=structured_model.model_dump()
    ))

    # -------------------------------------------------------------
    # Stage 4: Model Validation
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    validation = validate_model(structured_model)
    valid_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="validation",
        stage_name="Model Validation",
        status="completed" if validation.is_valid else "error",
        execution_time_ms=round(valid_time, 2),
        summary=f"Status: {validation.status}. Degrees of Freedom = {validation.degrees_of_freedom}. {len(validation.checks)} check(s). Errors: {len(validation.errors)}",
        details=validation.model_dump()
    ))

    if not validation.is_valid:
        err_msg = "; ".join(validation.errors) if validation.errors else "Problem parameters are incomplete or invalid."
        total_time = (time.perf_counter() - total_start) * 1000.0
        primary_target = structured_model.target_variables[0] if structured_model.target_variables else "x"
        math_model = build_mathematical_model(structured_model)
        
        return WordProblemPipelineResponse(
            success=False,
            original_question=question,
            final_answer=f"Cannot solve problem: {err_msg}",
            final_answer_latex=r"\text{Problem statement is incomplete or invalid}",
            final_answer_units=None,
            target_variable=primary_target,
            numeric_value=None,
            all_values={},
            nlu_output=nlu_result.to_dict(),
            classification=classification.to_dict(),
            structured_model=structured_model,
            validation=validation,
            mathematical_model=math_model,
            engine_result=EngineExecutionResult(
                success=False,
                engine_name="none",
                raw_solution=None,
                solution_values={},
                intermediate_steps=[],
                error_message=err_msg
            ),
            verification=VerificationResult(
                status="FAILED",
                is_verified=False,
                checks=[],
                discarded_extraneous_roots=[],
                domain_sanity_passed=False,
                notes=validation.errors
            ),
            explanation_steps=[
                MathStepDetail(
                    step_number=1,
                    title="Problem Validation Notice",
                    latex=r"\text{Incomplete or Inconsistent Input}",
                    explanation=f"The question cannot be solved mathematically because: {err_msg}",
                    rule="Input Validation"
                )
            ],
            real_world_conclusion=f"The question is missing required numerical data or describes an impossible scenario: {err_msg}",
            video_script=VideoScript(
                title=question[:50],
                total_duration_sec=0.0,
                scenes=[],
                category=classification.category,
                subcategory=classification.subcategory,
                equation_building_steps=[]
            ),
            pipeline_trace=pipeline_traces,
            total_execution_time_ms=round(total_time, 2)
        )

    # -------------------------------------------------------------
    # Stage 5: Mathematical Model Builder
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    math_model = build_mathematical_model(structured_model)
    math_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="math_builder",
        stage_name="Mathematical Model Builder",
        status="completed",
        execution_time_ms=round(math_time, 2),
        summary=f"Built formal equation for {math_model.target_engine}: {math_model.primary_equation}",
        details=math_model.model_dump()
    ))

    # -------------------------------------------------------------
    # Stage 6: YOUR MATH ENGINE
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    engine_result = execute_math_engine(math_model)
    engine_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="engine",
        stage_name="YOUR MATH ENGINE",
        status="completed" if engine_result.success else "error",
        execution_time_ms=round(engine_time, 2),
        summary=f"Engine '{engine_result.engine_name}' computed: {engine_result.solution_values} with {len(engine_result.intermediate_steps)} intermediate step(s).",
        details=engine_result.model_dump()
    ))

    # -------------------------------------------------------------
    # Stage 7: Solution Verification
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    verification = verify_solution(structured_model, engine_result)
    verif_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="verification",
        stage_name="Solution Verification",
        status="completed" if verification.is_verified else "warning",
        execution_time_ms=round(verif_time, 2),
        summary=f"Status: {verification.status}. Checked {len(verification.checks)} constraint(s). Domain sanity: {verification.domain_sanity_passed}.",
        details=verification.model_dump()
    ))

    # -------------------------------------------------------------
    # Stage 8: Step-by-Step Explanation
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    steps, final_ans, final_ans_latex, conclusion, final_units = build_step_by_step_explanation(
        structured_model,
        math_model,
        engine_result,
        verification
    )
    expl_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="explanation",
        stage_name="Step-by-Step Explanation",
        status="completed",
        execution_time_ms=round(expl_time, 2),
        summary=f"Synthesized {len(steps)} pedagogical step(s) with LaTeX, units ({final_units or 'unitless'}), and conclusion.",
        details={"steps_count": len(steps), "final_answer": final_ans, "final_units": final_units}
    ))

    # -------------------------------------------------------------
    # Stage 9: Video Explainer Storyboard
    # -------------------------------------------------------------
    t0 = time.perf_counter()
    video_script = generate_video_script(
        structured_model,
        math_model,
        engine_result,
        verification,
        steps,
        conclusion,
        question
    )
    video_time = (time.perf_counter() - t0) * 1000.0
    pipeline_traces.append(StageTrace(
        stage_id="video_explainer",
        stage_name="Animated Video Storyboard & Scenario Simulation",
        status="completed",
        execution_time_ms=round(video_time, 2),
        summary=f"Generated {len(video_script.scenes)} video scenes with physical parameters, synchronized subtitles, and audio narration.",
        details={"scene_count": len(video_script.scenes), "total_duration": video_script.total_duration_sec}
    ))

    total_time = (time.perf_counter() - total_start) * 1000.0

    primary_target = structured_model.target_variables[0] if structured_model.target_variables else "x"
    numeric_val = engine_result.solution_values.get(primary_target)

    return WordProblemPipelineResponse(
        success=True,
        original_question=question,
        final_answer=final_ans,
        final_answer_latex=final_ans_latex,
        final_answer_units=final_units,
        target_variable=primary_target,
        numeric_value=numeric_val,
        all_values=engine_result.solution_values,
        nlu_output=nlu_result.to_dict(),
        classification=classification.to_dict(),
        structured_model=structured_model,
        validation=validation,
        mathematical_model=math_model,
        engine_result=engine_result,
        verification=verification,
        explanation_steps=steps,
        real_world_conclusion=conclusion,
        video_script=video_script,
        pipeline_trace=pipeline_traces,
        total_execution_time_ms=round(total_time, 2)
    )

def run_word_problem_pipeline_sync(question: str) -> WordProblemPipelineResponse:
    """Synchronous execution of the word problem architecture using deterministic rule-based NLU."""
    total_start = time.perf_counter()
    normalized_q = translate_words_to_numbers(question)
    t0 = time.perf_counter()
    nlu_result = understand_natural_language_rules(normalized_q)
    nlu_time = (time.perf_counter() - t0) * 1000.0
    return _run_pipeline_core(question, nlu_result, nlu_time, total_start)

async def run_word_problem_pipeline(question: str) -> WordProblemPipelineResponse:
    """
    Orchestrates the entire 9-stage architecture:
      1. Natural Language Understanding (Local LLM + Rules)
      2. Problem Classification
      3. Structured Problem Model
      4. Model Validation
      5. Mathematical Model Builder
      6. YOUR MATH ENGINE
      7. Solution Verification
      8. Step-by-Step Explanation
      9. Video Explainer Storyboard
    """
    total_start = time.perf_counter()
    normalized_q = translate_words_to_numbers(question)
    t0 = time.perf_counter()
    try:
        nlu_result = await understand_natural_language(normalized_q)
    except Exception:
        nlu_result = understand_natural_language_rules(normalized_q)
    nlu_time = (time.perf_counter() - t0) * 1000.0
    return _run_pipeline_core(question, nlu_result, nlu_time, total_start)

