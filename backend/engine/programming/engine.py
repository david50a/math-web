from typing import List

from ..core.models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport
from .codegen import generate_python_code
from .complexity import analyze_complexity
from .models import AlgorithmPlan, TestCase
from .parser import parse_programming_problem
from .planner import plan_algorithm
from .runner import execute_generated_tests
from .synthesizer import synthesize_programming_solution


def _solve_custom_with_ai(problem_text: str, explanation_style: str) -> DomainResult:
    synth = synthesize_programming_solution(problem_text)
    if not synth:
        return DomainResult(
            domain="programming",
            problem_text=problem_text,
            success=False,
            final_answer=None,
            steps=[
                SolutionStep(
                    index=1,
                    title="Unmatched Pattern (Offline Mode)",
                    explanation=(
                        "This prompt did not match the 21 built-in verified algorithm patterns, and no LLM API key "
                        "(GEMINI_API_KEY, NVIDIA_API_KEY, or OPENAI_API_KEY) is configured for custom synthesis. "
                        "Supported offline patterns include second-largest distinct, two-sum, Kadane max subarray, "
                        "sliding window, palindrome, anagram, binary search, valid parentheses, merge intervals, "
                        "longest unique substring, top-k frequent, merge sorted arrays, climbing stairs, GCD, and primes."
                    ),
                    kind="text",
                )
            ],
            verification=VerificationReport(
                verified=False,
                method="Pattern Matcher + Optional AI Synthesizer",
                summary="No built-in pattern matched and no LLM key configured for open-ended synthesis.",
            ),
            difficulty="intermediate",
        )

    problem = parse_programming_problem(problem_text)
    problem.title = str(synth.get("title") or "Synthesized Solution")
    problem.function_name = str(synth["function_name"])
    problem.params = list(synth.get("params") or ["data"])
    problem.return_type = str(synth.get("return_type") or "Any")
    problem.examples = [
        TestCase(inputs=tuple(tc["inputs"]), expected=tc["expected"], label=str(tc.get("label", f"case_{i}")))
        for i, tc in enumerate(synth.get("test_cases", []), 1)
        if isinstance(tc, dict) and isinstance(tc.get("inputs"), list)
    ]

    code = str(synth["code"])
    plan = AlgorithmPlan(
        problem=problem,
        pattern_name=str(synth.get("pattern_name") or "AI-Synthesized Strategy"),
        approach_summary=str(synth.get("approach_summary") or ""),
        rejected_naive=str(synth.get("rejected_naive") or "Brute force alternative"),
        state_variables=[],
        invariants=list(synth.get("invariants") or []),
        steps_outline=list(synth.get("steps_outline") or []),
        expected_time=str(synth.get("expected_time") or "O(n)"),
        expected_space=str(synth.get("expected_space") or "O(n)"),
    )
    exec_report = execute_generated_tests(code, problem)
    complexity = analyze_complexity(code, plan) if not exec_report.security_blocked else None

    steps = [
        SolutionStep(
            index=1,
            title="AI-Synthesized Problem Specification",
            explanation=f"Synthesized `{problem.function_name}({', '.join(problem.params)}) -> {problem.return_type}`.",
            math_or_code=plan.approach_summary,
            kind="text",
        ),
        SolutionStep(
            index=2,
            title="Generated Python Implementation",
            explanation="\n".join(f"{i}. {s}" for i, s in enumerate(plan.steps_outline, 1)),
            math_or_code=code,
            kind="code",
        ),
        SolutionStep(
            index=3,
            title="AST Security & Isolated Subprocess Verification",
            explanation=(
                f"Security blocked: {exec_report.error}"
                if exec_report.security_blocked
                else f"Executed {exec_report.passed_count}/{exec_report.total_count} tests in {exec_report.runtime_ms} ms."
            ),
            math_or_code=f"{exec_report.passed_count}/{exec_report.total_count} passed",
            kind="test_report",
            data=exec_report.to_dict(),
        ),
    ]
    if complexity:
        steps.append(
            SolutionStep(
                index=4,
                title="Complexity Analysis",
                explanation=complexity.justification,
                math_or_code=f"Time: {complexity.time_complexity} | Space: {complexity.space_complexity}",
                kind="text",
                data=complexity.to_dict(),
            )
        )

    checkpoints: List[TutorCheckpoint] = []
    if synth.get("checkpoint_prompt"):
        checkpoints.append(
            TutorCheckpoint(
                checkpoint_id="prog_synth_1",
                step_index=2,
                prompt=str(synth["checkpoint_prompt"]),
                expected_concepts=[str(x).lower() for x in synth.get("checkpoint_expected", [])],
                choices=synth.get("checkpoint_choices"),
                hint=str(synth.get("checkpoint_hint") or ""),
                reveal=str(synth.get("checkpoint_reveal") or plan.approach_summary),
            )
        )

    first_pass_answer = None
    if exec_report.results:
        first_res = exec_report.results[0]
        first_pass_answer = {
            "sample_input": first_res.inputs,
            "sample_output": first_res.actual,
            "function": problem.function_name,
        }

    return DomainResult(
        domain="programming",
        problem_text=problem_text,
        success=exec_report.all_passed,
        final_answer=first_pass_answer or problem.function_name,
        steps=steps,
        verification=VerificationReport(
            verified=exec_report.all_passed,
            method="LLM Synthesis + AST Safety Check + Isolated Subprocess Tests",
            summary=f"{exec_report.passed_count}/{exec_report.total_count} tests passed.",
            details=exec_report.to_dict(),
        ),
        checkpoints=checkpoints,
        difficulty="intermediate",
        complexity={"time": complexity.time_complexity, "space": complexity.space_complexity} if complexity else None,
        code=code,
        metadata={"task_id": "custom_synthesized", "title": problem.title, "pattern": plan.pattern_name},
    )


def solve_programming(problem_text: str, explanation_style: str = "guided") -> DomainResult:
    problem = parse_programming_problem(problem_text)
    if problem.task_id == "custom":
        return _solve_custom_with_ai(problem_text, explanation_style)
    plan, pattern = plan_algorithm(problem)
    code = generate_python_code(plan)
    exec_report = execute_generated_tests(code, problem)
    complexity = analyze_complexity(code, plan)

    steps = [
        SolutionStep(
            index=1,
            title="Problem Representation",
            explanation=(
                f"Identified problem '{problem.title}' with signature "
                f"`{problem.function_name}({', '.join(problem.params)}) -> {problem.return_type}`."
            ),
            math_or_code=f"Constraints: {'; '.join(problem.constraints)}",
            kind="text",
        ),
        SolutionStep(
            index=2,
            title=f"Algorithm Selection: {plan.pattern_name}",
            explanation=(
                f"{plan.approach_summary} "
                + ("" if explanation_style == "concise" else f"Rejected slower alternative: {plan.rejected_naive}")
            ).strip(),
            math_or_code="Invariants: " + " | ".join(plan.invariants),
            kind="text",
        ),
        SolutionStep(
            index=3,
            title="Generated Python Implementation",
            explanation="\n".join(f"{i}. {s}" for i, s in enumerate(plan.steps_outline, 1)),
            math_or_code=code,
            kind="code",
        ),
        SolutionStep(
            index=4,
            title="Automated Test Verification",
            explanation=f"Executed {exec_report.passed_count}/{exec_report.total_count} isolated tests in {exec_report.runtime_ms} ms.",
            math_or_code=f"{exec_report.passed_count}/{exec_report.total_count} passed",
            kind="test_report",
            data=exec_report.to_dict(),
        ),
        SolutionStep(
            index=5,
            title="Complexity Analysis",
            explanation=complexity.justification,
            math_or_code=f"Time: {complexity.time_complexity} | Space: {complexity.space_complexity}",
            kind="text",
            data=complexity.to_dict(),
        ),
    ]

    checkpoints = [
        TutorCheckpoint(
            checkpoint_id=f"prog_{problem.task_id}_1",
            step_index=2,
            prompt=pattern.checkpoint_prompt,
            expected_concepts=pattern.checkpoint_expected,
            rejected_concepts=pattern.checkpoint_rejected,
            choices=pattern.checkpoint_choices,
            hint=pattern.checkpoint_hint,
            reveal=pattern.checkpoint_reveal,
        )
    ]

    first_pass_answer = None
    if exec_report.results:
        first_res = exec_report.results[0]
        first_pass_answer = {
            "sample_input": first_res.inputs,
            "sample_output": first_res.actual,
            "function": problem.function_name,
        }

    return DomainResult(
        domain="programming",
        problem_text=problem_text,
        success=exec_report.all_passed,
        final_answer=first_pass_answer or problem.function_name,
        steps=steps,
        verification=VerificationReport(
            verified=exec_report.all_passed,
            method="AST Safety Check + Isolated Subprocess Test Suite",
            summary=f"{exec_report.passed_count}/{exec_report.total_count} unit & edge-case tests passed in {exec_report.runtime_ms} ms.",
            details=exec_report.to_dict(),
        ),
        checkpoints=checkpoints,
        difficulty=problem.difficulty,
        complexity={
            "time": complexity.time_complexity,
            "space": complexity.space_complexity,
        },
        code=code,
        metadata={
            "task_id": problem.task_id,
            "title": problem.title,
            "pattern": plan.pattern_name,
            "state_variables": plan.state_variables,
        },
    )
