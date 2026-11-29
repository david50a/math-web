import itertools
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .ast_parser import And, Iff, Implies, LogicNode, Not, Or, parse_logic_expr
from .inference import ProofLine, derive_one_step


@dataclass
class LogicProblem:
    mode: str  # 'entailment' | 'classification'
    premises: List[LogicNode]
    conclusion: Optional[LogicNode]


@dataclass
class LogicProofResult:
    mode: str
    valid: bool
    classification: str  # 'Valid Inference' | 'Invalid Inference' | 'Tautology' | 'Contradiction' | 'Contingent'
    proof_lines: List[ProofLine]
    truth_table: Dict[str, Any]
    counterexample: Optional[Dict[str, bool]]


def _preprocess_natural_logic(text: str) -> str:
    s = (text or "").strip()
    # Normalize "If P then Q" -> "P -> Q"
    s = re.sub(r"\bif\s+([^,.]+?)\s*,?\s+then\s+([^,.]+)", r"(\1) -> (\2)", s, flags=re.IGNORECASE)
    return s


def parse_logic_problem(problem_text: str) -> LogicProblem:
    raw = _preprocess_natural_logic(problem_text)

    # Pattern 1: "Premise1, Premise2 |- Conclusion" or "Premise1; Premise2 therefore Conclusion"
    turnstile_split = re.split(r"\s*(?:\|-|⊢|∴|\btherefore\b|\bconclude\b|\bconclusion\s*:)\s*", raw, maxsplit=1, flags=re.IGNORECASE)
    if len(turnstile_split) == 2:
        prem_part, conc_part = turnstile_split[0], turnstile_split[1]
        prem_part = re.sub(r"^\s*premises?\s*:\s*", "", prem_part, flags=re.IGNORECASE)
        conc_part = re.sub(r"[.?]+$", "", conc_part).strip()
        prem_strs = [p.strip() for p in re.split(r"[,;.]|\band\s+(?=[A-Z~¬(])", prem_part) if p.strip()]
        premises = [parse_logic_expr(p) for p in prem_strs]
        conclusion = parse_logic_expr(conc_part)
        return LogicProblem(mode="entailment", premises=premises, conclusion=conclusion)

    # Single expression classification (tautology / contradiction / contingent / equivalence)
    cleaned = re.sub(r"^\s*(?:is|check|prove|evaluate|truth table(?: for| of)?)\s+", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*(?:a\s+tautology|valid|true)\s*\??$", "", cleaned, flags=re.IGNORECASE).strip(" ?.")
    node = parse_logic_expr(cleaned)
    return LogicProblem(mode="classification", premises=[node], conclusion=None)


def build_truth_table(formulas: List[LogicNode], conclusion: Optional[LogicNode] = None) -> Tuple[Dict[str, Any], Optional[Dict[str, bool]], str]:
    vars_set = set()
    for f in formulas:
        vars_set |= f.variables()
    if conclusion is not None:
        vars_set |= conclusion.variables()
    var_names = sorted(vars_set)

    # Cap exhaustive table rows cleanly (up to 6 vars = 64 rows)
    capped = len(var_names) > 6
    eval_vars = var_names[:6] if capped else var_names

    headers = list(eval_vars) + [f.to_str() for f in formulas]
    if conclusion is not None:
        headers.append(conclusion.to_str())

    rows: List[List[str]] = []
    counterexample: Optional[Dict[str, bool]] = None
    true_count = 0
    total_rows = 0

    for vals in itertools.product([True, False], repeat=len(eval_vars)):
        env = dict(zip(eval_vars, vals))
        total_rows += 1
        row_strs = ["T" if env[v] else "F" for v in eval_vars]
        prem_vals = [f.evaluate(env) for f in formulas]
        row_strs.extend("T" if pv else "F" for pv in prem_vals)

        if conclusion is not None:
            conc_val = conclusion.evaluate(env)
            row_strs.append("T" if conc_val else "F")
            if all(prem_vals) and not conc_val and counterexample is None:
                counterexample = env
        else:
            if prem_vals[0]:
                true_count += 1
        rows.append(row_strs)

    if conclusion is not None:
        classification = "Valid Inference" if counterexample is None else "Invalid Inference"
    else:
        if true_count == total_rows:
            classification = "Tautology"
        elif true_count == 0:
            classification = "Contradiction"
        else:
            classification = "Contingent"

    return {"headers": headers, "rows": rows, "truncated": capped}, counterexample, classification


def prove_entailment(problem: LogicProblem, max_iterations: int = 8) -> LogicProofResult:
    table, counterexample, classification = build_truth_table(problem.premises, problem.conclusion)

    known: Dict[LogicNode, ProofLine] = {}
    proof_lines: List[ProofLine] = []
    for p in problem.premises:
        if p not in known:
            line = ProofLine(line_no=len(proof_lines) + 1, formula=p, rule="Premise")
            known[p] = line
            proof_lines.append(line)

    assert problem.conclusion is not None
    found_direct = problem.conclusion in known

    # If conclusion is a conjunction A & B, we can also check if both A and B get derived
    for _ in range(max_iterations):
        if problem.conclusion in known:
            found_direct = True
            break
        if isinstance(problem.conclusion, And) and problem.conclusion.left in known and problem.conclusion.right in known:
            l1 = known[problem.conclusion.left].line_no
            l2 = known[problem.conclusion.right].line_no
            line = ProofLine(line_no=len(proof_lines) + 1, formula=problem.conclusion, rule="Conjunction", cited_lines=(l1, l2))
            known[problem.conclusion] = line
            proof_lines.append(line)
            found_direct = True
            break

        new_items = derive_one_step(known)
        if not new_items:
            break
        for cand, rule, cited in new_items:
            if cand not in known:
                line = ProofLine(line_no=len(proof_lines) + 1, formula=cand, rule=rule, cited_lines=cited)
                known[cand] = line
                proof_lines.append(line)
                if cand == problem.conclusion:
                    found_direct = True
                    break
        if found_direct:
            break

    # Trim unused intermediate lines if direct conclusion reached, or keep full derivation
    if counterexample is None and not found_direct:
        # Semantically valid by truth table even if beyond direct forward rules
        proof_lines.append(
            ProofLine(
                line_no=len(proof_lines) + 1,
                formula=problem.conclusion,
                rule="Semantic Truth-Table Entailment",
                cited_lines=tuple(range(1, len(problem.premises) + 1)),
            )
        )

    return LogicProofResult(
        mode="entailment",
        valid=(counterexample is None),
        classification=classification,
        proof_lines=proof_lines,
        truth_table=table,
        counterexample=counterexample,
    )


def validate_user_proof_step(premises: List[str], candidate_expr: str) -> Dict[str, Any]:
    """Checks whether candidate_expr logically follows from premises and identifies matching rule if any."""
    prem_nodes = [parse_logic_expr(p) for p in premises]
    cand_node = parse_logic_expr(candidate_expr)

    known: Dict[LogicNode, ProofLine] = {}
    for idx, pn in enumerate(prem_nodes, 1):
        known[pn] = ProofLine(line_no=idx, formula=pn, rule="Premise")

    if cand_node in known:
        return {"valid": True, "rule": "Premise / Identity", "latex": cand_node.to_latex()}

    for node, rule, cited in derive_one_step(known):
        if node == cand_node:
            return {
                "valid": True,
                "rule": rule,
                "cited_lines": list(cited),
                "latex": cand_node.to_latex(),
            }

    _, counterexample, _ = build_truth_table(prem_nodes, cand_node)
    if counterexample is None:
        return {
            "valid": True,
            "rule": "Valid Semantic Consequence",
            "cited_lines": list(range(1, len(prem_nodes) + 1)),
            "latex": cand_node.to_latex(),
        }

    return {
        "valid": False,
        "rule": None,
        "counterexample": counterexample,
        "reason": f"Does not follow from premises; counterexample: {counterexample}",
    }
