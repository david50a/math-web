from ..core.models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport
from .predicate import try_solve_predicate_logic
from .prover import build_truth_table, parse_logic_problem, prove_entailment
from .puzzle_solver import try_solve_logic_puzzle


def solve_logic(problem_text: str, explanation_style: str = "guided") -> DomainResult:
    pred_res = try_solve_predicate_logic(problem_text)
    if pred_res is not None:
        return pred_res

    try:
        problem = parse_logic_problem(problem_text)
    except Exception as exc:
        puzzle_res = try_solve_logic_puzzle(problem_text)
        if puzzle_res is not None:
            return puzzle_res
        return DomainResult(
            domain="logic",
            problem_text=problem_text,
            success=False,
            final_answer=None,
            steps=[
                SolutionStep(
                    index=1,
                    title="Logic Parse Error",
                    explanation=f"Could not parse propositional formula or logic puzzle: {exc}. Example propositional format: `P -> Q, P |- Q`.",
                    kind="text",
                )
            ],
            verification=VerificationReport(
                verified=False,
                method="Propositional AST Parser & Puzzle Solver",
                summary=str(exc),
            ),
            difficulty="beginner",
        )

    if problem.mode == "entailment":
        res = prove_entailment(problem)
        legend_note = ""
        if problem.symbol_legend:
            legend_note = " Symbol legend: " + "; ".join(f"{k} = '{v}'" for k, v in sorted(problem.symbol_legend.items())) + "."
        steps = [
            SolutionStep(
                index=1,
                title="Parsed Premises & Conclusion",
                explanation=f"Premises: {', '.join(p.to_str() for p in problem.premises)}. Conclusion: {problem.conclusion.to_str()}.{legend_note}",
                math_or_code=r",\; ".join(p.to_latex() for p in problem.premises) + rf" \vdash {problem.conclusion.to_latex()}",
                kind="latex",
            )
        ]

        proof_lines_text = "\n".join(
            f"{ln.line_no}. {ln.formula.to_str()}   [{ln.rule}"
            + (f" on lines {', '.join(map(str, ln.cited_lines))}]" if ln.cited_lines else "]")
            for ln in res.proof_lines
        )
        steps.append(
            SolutionStep(
                index=2,
                title="Formal Inference Derivation",
                explanation=proof_lines_text,
                math_or_code=" \\\\ ".join(
                    rf"{ln.line_no}.\ {ln.formula.to_latex()}\quad\text{{({ln.rule})}}"
                    for ln in res.proof_lines
                ),
                kind="latex",
                data=[
                    {"line": ln.line_no, "formula": ln.formula.to_str(), "rule": ln.rule, "cited": list(ln.cited_lines)}
                    for ln in res.proof_lines
                ],
            )
        )

        steps.append(
            SolutionStep(
                index=3,
                title="Exhaustive Truth-Table Validation",
                explanation=(
                    "Every valuation making all premises true also makes the conclusion true."
                    if res.valid
                    else f"Counterexample found where all premises are True and conclusion is False: {res.counterexample}"
                ),
                math_or_code=res.classification,
                kind="table",
                data=res.truth_table,
            )
        )

        # Pick first derived rule (non-Premise) for Socratic checkpoint
        derived_rules = [ln for ln in res.proof_lines if ln.rule != "Premise"]
        checkpoints = []
        if derived_rules:
            first_rule = derived_rules[0]
            rule_name = first_rule.rule
            checkpoints.append(
                TutorCheckpoint(
                    checkpoint_id="logic_rule_1",
                    step_index=2,
                    prompt=f"We have {len(problem.premises)} premise(s). Which inference rule justifies concluding `{first_rule.formula.to_str()}`?",
                    expected_concepts=[rule_name.lower(), *(w.lower() for w in rule_name.split() if len(w) > 3)],
                    choices=[
                        rule_name,
                        "Modus Tollens" if rule_name != "Modus Tollens" else "Modus Ponens",
                        "Disjunctive Syllogism" if rule_name != "Disjunctive Syllogism" else "Hypothetical Syllogism",
                    ],
                    hint=f"Look at lines {', '.join(map(str, first_rule.cited_lines))} and how their operators match.",
                    reveal=f"{rule_name} applied to line(s) {', '.join(map(str, first_rule.cited_lines))} yields `{first_rule.formula.to_str()}`.",
                )
            )

        return DomainResult(
            domain="logic",
            problem_text=problem_text,
            success=True,
            final_answer=res.classification,
            steps=steps,
            verification=VerificationReport(
                verified=True,
                method="Natural Deduction + Exhaustive Truth Table",
                summary=(
                    f"Valid argument verified by {len(res.proof_lines)} proof line(s) and truth table."
                    if res.valid
                    else f"Invalid argument disproved by counterexample {res.counterexample}."
                ),
                details={
                    "valid": res.valid,
                    "counterexample": res.counterexample,
                },
            ),
            checkpoints=checkpoints,
            difficulty="intermediate" if len(problem.premises) >= 2 else "beginner",
            metadata={"classification": res.classification},
        )

    # Classification / truth table mode
    target_node = problem.premises[0]
    table, _, classification = build_truth_table([target_node], None)
    steps = [
        SolutionStep(
            index=1,
            title="Parsed Logical AST",
            explanation=f"Canonical formula: `{target_node.to_str()}` over variables {', '.join(sorted(target_node.variables()))}.",
            math_or_code=target_node.to_latex(),
            kind="latex",
        ),
        SolutionStep(
            index=2,
            title=f"Truth Table Classification: {classification}",
            explanation=f"Evaluated all {len(table['rows'])} truth assignments.",
            math_or_code=classification,
            kind="table",
            data=table,
        ),
    ]
    checkpoints = [
        TutorCheckpoint(
            checkpoint_id="logic_classify_1",
            step_index=2,
            prompt=f"After evaluating all rows of `{target_node.to_str()}`, is it a Tautology, Contradiction, or Contingent formula?",
            expected_concepts=[classification.lower()],
            choices=["Tautology", "Contradiction", "Contingent"],
            hint="A Tautology is True in every row; a Contradiction is False in every row; Contingent is mixed.",
            reveal=f"`{target_node.to_str()}` is a {classification}.",
        )
    ]
    return DomainResult(
        domain="logic",
        problem_text=problem_text,
        success=True,
        final_answer=classification,
        steps=steps,
        verification=VerificationReport(
            verified=True,
            method="Exhaustive Truth Table Evaluation",
            summary=f"Evaluated {len(table['rows'])} truth assignments: {classification}.",
            details={"classification": classification},
        ),
        checkpoints=checkpoints,
        difficulty="beginner",
        metadata={"classification": classification},
    )
