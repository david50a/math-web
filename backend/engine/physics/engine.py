from typing import Dict

from ..core.models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport
from .solver import (
    _extract_quantities_and_target,
    _select_formula_chain,
    _solve_formula_symbolically,
)
from .units import VAR_DIMENSIONS


def solve_physics(problem_text: str, explanation_style: str = "guided") -> DomainResult:
    knowns, target = _extract_quantities_and_target(problem_text)
    if not target:
        return DomainResult(
            domain="physics",
            problem_text=problem_text,
            success=False,
            final_answer=None,
            steps=[
                SolutionStep(
                    index=1,
                    title="Target Identification Needed",
                    explanation="Could not determine which physical quantity to solve for. Try specifying e.g. 'find final velocity' or 'calculate force'.",
                    kind="text",
                )
            ],
            verification=VerificationReport(
                verified=False,
                method="Physics Extraction & Dimensional Check",
                summary="Target variable could not be inferred.",
            ),
            difficulty="beginner",
        )

    chain = _select_formula_chain(set(knowns.keys()), target, problem_text.lower())
    if not chain:
        known_desc = ", ".join(f"{k} = {q.si_value} {q.si_unit}" for k, q in knowns.items()) or "none"
        return DomainResult(
            domain="physics",
            problem_text=problem_text,
            success=False,
            final_answer=None,
            steps=[
                SolutionStep(
                    index=1,
                    title="Insufficient Known Quantities",
                    explanation=f"Extracted knowns: {known_desc}. Need additional given variables to solve for '{target}'.",
                    kind="text",
                )
            ],
            verification=VerificationReport(
                verified=False,
                method="Formula Graph Search",
                summary=f"No 1- or 2-step formula path found from {list(knowns.keys())} to '{target}'.",
            ),
            difficulty="intermediate",
        )

    known_vals: Dict[str, float] = {k: q.si_value for k, q in knowns.items()}
    solved_steps = []
    for formula, step_target in chain:
        res = _solve_formula_symbolically(formula, step_target, known_vals)
        solved_steps.append(res)
        known_vals[step_target] = res.numeric_value

    final_step = solved_steps[-1]
    all_dims_ok = all(s.dim_ok for s in solved_steps)

    extracted_summary = "\n".join(
        f"- {k} ({VAR_DIMENSIONS.get(k, (None, '', k))[2]}): {q.raw_value} {q.raw_unit} -> {round(q.si_value, 4)} {q.si_unit}"
        for k, q in knowns.items()
    )

    steps = [
        SolutionStep(
            index=1,
            title="Extracted Quantities & SI Conversion",
            explanation=f"Target: `{target}` ({VAR_DIMENSIONS.get(target, (None, '', target))[2]}).\n{extracted_summary}",
            math_or_code=", ".join(f"{k}={round(q.si_value, 4)}\\,\\text{{{q.si_unit}}}" for k, q in knowns.items()),
            kind="latex",
        )
    ]

    idx = 2
    for s in solved_steps:
        steps.append(
            SolutionStep(
                index=idx,
                title=f"Formula & Symbolic Solve: {s.formula.name}",
                explanation=(
                    f"Using {s.formula.name} ({s.formula.domain_topic}), rearrange for `{s.target_var}` "
                    f"and substitute SI values to obtain `{s.numeric_value} {s.unit}`."
                ),
                math_or_code=rf"{s.formula.latex} \implies {s.symbolic_solution_latex} = {s.numeric_value}\,\text{{{s.unit}}}",
                kind="latex",
            )
        )
        idx += 1

    steps.append(
        SolutionStep(
            index=idx,
            title="Dimensional & Physical Validation",
            explanation="; ".join(s.dim_explanation for s in solved_steps),
            math_or_code=" \\land ".join(s.dim_explanation for s in solved_steps),
            kind="text",
            data={"all_dimensions_valid": all_dims_ok},
        )
    )

    first_formula = solved_steps[0].formula
    known_names = ", ".join(VAR_DIMENSIONS.get(k, (None, "", k))[2] for k in knowns.keys() if k in first_formula.variables)
    target_name = VAR_DIMENSIONS.get(first_formula.variables[0] if solved_steps[0].target_var not in VAR_DIMENSIONS else solved_steps[0].target_var, (None, "", solved_steps[0].target_var))[2]
    checkpoints = [
        TutorCheckpoint(
            checkpoint_id=f"phys_{first_formula.formula_id}",
            step_index=2,
            prompt=f"We know {known_names or 'the given quantities'}. Which equation connects them with {target_name}?",
            expected_concepts=[
                first_formula.equation_str.replace(" ", "").lower(),
                first_formula.name.lower(),
                first_formula.formula_id.replace("_", " "),
                *[v.lower() for v in first_formula.variables],
            ],
            choices=[
                first_formula.equation_str,
                "F = m * a" if first_formula.formula_id != "newton_2" else "v = v0 + a * t",
                "KE = 0.5 * m * v**2" if first_formula.formula_id != "kinetic_energy" else "p = m * v",
            ],
            hint=f"Look at the {first_formula.domain_topic} formula relating {', '.join(first_formula.variables)}.",
            reveal=f"Use {first_formula.name}: `{first_formula.equation_str}`.",
        )
    ]

    final_str = f"{final_step.numeric_value} {final_step.unit}".strip()
    return DomainResult(
        domain="physics",
        problem_text=problem_text,
        success=True,
        final_answer=final_str,
        steps=steps,
        verification=VerificationReport(
            verified=all_dims_ok,
            method="SymPy Symbolic Rearrangement + SI Dimensional Analysis",
            summary=f"Dimensional analysis passed ({final_step.dim_explanation}).",
            details={
                "target": target,
                "numeric_value": final_step.numeric_value,
                "unit": final_step.unit,
                "formulas_used": [s.formula.formula_id for s in solved_steps],
            },
        ),
        checkpoints=checkpoints,
        difficulty="beginner" if len(chain) == 1 else "intermediate",
        metadata={
            "knowns": {k: {"value": q.si_value, "unit": q.si_unit} for k, q in knowns.items()},
            "formulas_used": [s.formula.name for s in solved_steps],
        },
    )
