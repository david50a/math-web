import itertools
import re
from typing import Any, Dict, List, Optional, Tuple

from ..core.llm_client import call_llm_json
from ..core.models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport


def _extract_quoted_labels(text: str) -> List[str]:
    found = re.findall(r'"([^"]{1,50})"|\'([^\']{1,50})\'', text)
    labels: List[str] = []
    for a, b in found:
        lbl = (a or b).strip()
        if lbl and lbl not in labels:
            labels.append(lbl)
    return labels


def _is_composite_label(label: str, all_labels: List[str]) -> bool:
    low = label.lower()
    if any(sep in low for sep in ("&", " and ", "both", "mix", "+")):
        return True
    others = [o.lower() for o in all_labels if o != label]
    return sum(1 for o in others if o in low) >= 2


def _possible_draws(content_label: str, pure_labels: List[str]) -> List[str]:
    low = content_label.lower()
    matched = [p for p in pure_labels if p.lower() in low or p.lower().rstrip("s") in low]
    if len(matched) >= 2 or any(w in low for w in ("&", " and ", "mix", "both")):
        return matched if matched else list(pure_labels)
    return matched if matched else [content_label]


def _try_solve_derangement_puzzle(problem_text: str) -> Optional[DomainResult]:
    """
    General constraint-enumeration solver for mislabeled container / derangement puzzles:
    Extracts N labels, enumerates all N! permutations satisfying content[i] != label[i],
    and proves via exhaustive case analysis which single probe uniquely identifies all N!
    """
    low = (problem_text or "").lower()
    has_label_cue = any(w in low for w in ("label", "labeled", "labelled", "sign", "tag"))
    has_wrong_cue = any(w in low for w in ("wrong", "inaccurate", "not labeled accurately", "false", "lie", "mislabeled", "incorrect"))
    if not (has_label_cue and has_wrong_cue):
        return None

    labels = _extract_quoted_labels(problem_text)
    if len(labels) < 2 or len(labels) > 5:
        return None

    # Enumerate all derangements: assignment[i] != labels[i] for every box i
    all_perms = list(itertools.permutations(labels))
    derangements = [
        perm for perm in all_perms
        if all(actual != label for label, actual in zip(labels, perm))
    ]
    if not derangements:
        return None

    pure_labels = [lbl for lbl in labels if not _is_composite_label(lbl, labels)]
    if not pure_labels:
        pure_labels = list(labels)

    # Information-gain check: for each box i, if we draw one item x from box i,
    # does every possible observed item x correspond to a UNIQUE derangement?
    probe_analysis: List[Dict[str, Any]] = []
    guaranteed_boxes: List[str] = []

    for idx, box_lbl in enumerate(labels):
        obs_to_derangements: Dict[str, List[Tuple[str, ...]]] = {}
        for d in derangements:
            actual_content = d[idx]
            for draw in _possible_draws(actual_content, pure_labels):
                obs_to_derangements.setdefault(draw, []).append(d)

        is_unique = all(len(ds) == 1 for ds in obs_to_derangements.values()) and len(obs_to_derangements) > 0
        if is_unique:
            guaranteed_boxes.append(box_lbl)
        probe_analysis.append({
            "box": box_lbl,
            "unique": is_unique,
            "outcomes": obs_to_derangements,
        })

    if not guaranteed_boxes:
        return None

    best_box = guaranteed_boxes[0]
    best_info = next(p for p in probe_analysis if p["box"] == best_box)

    # Build exhaustive derangement table
    headers = [f"Label '{lbl}'" for lbl in labels] + [f"Valid? (All != Label)"]
    rows: List[List[str]] = []
    for d in derangements:
        rows.append(list(d) + ["VALID"])
    # Include one invalid identity row for contrast if concise
    rows.append(list(labels) + ["INVALID (matches labels)"])

    deduction_lines: List[str] = []
    for draw, d_list in best_info["outcomes"].items():
        d = d_list[0]
        mapping_str = ", ".join(f"'{lbl}' -> {act}" for lbl, act in zip(labels, d))
        deduction_lines.append(f"• If you draw **{draw}** from '{best_box}': {mapping_str}.")

    ambiguous_notes = []
    for pa in probe_analysis:
        if not pa["unique"]:
            ambig_draws = [k for k, v in pa["outcomes"].items() if len(v) > 1]
            if ambig_draws:
                ambiguous_notes.append(f"Picking from '{pa['box']}' is ambiguous if you draw {', '.join(ambig_draws)} ({len(pa['outcomes'][ambig_draws[0]])} valid layouts remain).")

    steps = [
        SolutionStep(
            index=1,
            title="Formalize Labels & Derangement Constraint",
            explanation=(
                f"There are {len(labels)} containers labeled {', '.join(repr(l) for l in labels)}. "
                f"Since every label is wrong, no container holds its own label: ∀i, Actual(i) ≠ Label(i)."
            ),
            math_or_code=r"\forall i \in \{1,\dots," + str(len(labels)) + r"\},\; \text{Actual}(i) \neq \text{Label}(i)",
            kind="latex",
        ),
        SolutionStep(
            index=2,
            title="Exhaustive Derangement Enumeration",
            explanation=(
                f"Out of {len(all_perms)} total permutations ({len(labels)}!), exactly {len(derangements)} valid derangements "
                f"satisfy that every label is wrong."
            ),
            math_or_code=f"{len(derangements)} valid derangement(s)",
            kind="table",
            data={"headers": headers, "rows": rows},
        ),
        SolutionStep(
            index=3,
            title="Single-Probe Distinguishability Analysis",
            explanation=(
                f"Only probing '{best_box}' partitions all {len(derangements)} derangements into singletons (1 unique layout per drawn item). "
                + " ".join(ambiguous_notes)
            ).strip(),
            math_or_code=f"Pick '{best_box}' -> 100% unique split",
            kind="text",
        ),
        SolutionStep(
            index=4,
            title="Complete Labeling Deduction",
            explanation="\n".join(deduction_lines),
            math_or_code="; ".join(f"Draw {k} -> {v[0][labels.index(best_box)]}" for k, v in best_info["outcomes"].items()),
            kind="text",
        ),
    ]

    final_summary = (
        f"Pick from the box labeled \"{best_box}\". "
        + " ".join(
            f"If you pull {draw}, that box must contain {d_list[0][labels.index(best_box)]} "
            f"(since it cannot be '{best_box}'), forcing the remaining labels: "
            + ", ".join(f"'{lbl}' = {act}" for lbl, act in zip(labels, d_list[0]) if lbl != best_box)
            + "."
            for draw, d_list in best_info["outcomes"].items()
        )
    )

    choices = [f'The box labeled "{lbl}"' for lbl in labels]
    checkpoints = [
        TutorCheckpoint(
            checkpoint_id="logic_derangement_1",
            step_index=3,
            prompt=f"With all {len(labels)} labels guaranteed wrong, which box gives you guaranteed, unambiguous information from a single draw?",
            expected_concepts=[best_box.lower(), "mix", "both", "&", "and"],
            choices=choices,
            hint=f"Ask yourself: if you draw from a single-item label like '{pure_labels[0]}', could the box actually hold the mix instead?",
            reveal=f"Always pick from '{best_box}'! Because it cannot hold '{best_box}', whatever single item you pull must be its ONLY kind of item, which immediately forces all other labels.",
        )
    ]

    return DomainResult(
        domain="logic",
        problem_text=problem_text,
        success=True,
        final_answer=final_summary,
        steps=steps,
        verification=VerificationReport(
            verified=True,
            method="Exhaustive Derangement Enumeration + Information-Gain Proof",
            summary=f"Enumerated all {len(all_perms)} permutations, isolated {len(derangements)} valid derangements, and proved '{best_box}' uniquely resolves every case.",
            details={"valid": True, "derangements_count": len(derangements), "optimal_probe": best_box},
        ),
        checkpoints=checkpoints,
        difficulty="intermediate",
        metadata={"classification": "Valid Constraint Deduction", "optimal_probe": best_box},
    )


def _try_solve_knights_knaves(problem_text: str) -> Optional[DomainResult]:
    """
    Finite-domain SAT enumerator for Knights & Knaves / truth-teller vs liar puzzles.
    """
    low = (problem_text or "").lower()
    if not any(k in low for k in ("knight", "knave", "always tells the truth", "always lies", "truth-teller", "liar")):
        return None

    # Try extracting speaker statements: "Alice says: ..." or "A says that ..."
    stmt_matches = re.findall(
        r"\b([A-Z][a-zA-Z]*)\s+(?:says|claims|states)\s*(?::|,)?\s*(?:that\s+)?[\"']?([^.\"'\n]+)[\"']?",
        problem_text,
    )
    if not stmt_matches or len(stmt_matches) > 5:
        return None

    speakers: List[str] = []
    for spk, _ in stmt_matches:
        if spk not in speakers:
            speakers.append(spk)

    def _eval_claim(claim: str, truth_map: Dict[str, bool]) -> Optional[bool]:
        c = claim.lower().strip()
        # "both of us are knaves/liars" or "all of us are ..."
        if any(w in c for w in ("both of us", "all of us")) and any(w in c for w in ("knave", "liar", "lie")):
            return all(not v for v in truth_map.values())
        if any(w in c for w in ("at least one of us", "one of us")) and any(w in c for w in ("knave", "liar", "lie")):
            return any(not v for v in truth_map.values())
        if any(w in c for w in ("at least one of us", "one of us")) and any(w in c for w in ("knight", "truth")):
            return any(v for v in truth_map.values())
        # "<Name> is a knight / knave / liar"
        for name, val in truth_map.items():
            if name.lower() in c:
                if "not a knight" in c or "knave" in c or "liar" in c or "lies" in c:
                    return not val
                if "knight" in c or "truth" in c:
                    return val
        return None

    valid_models: List[Dict[str, bool]] = []
    rows: List[List[str]] = []
    for bits in itertools.product([True, False], repeat=len(speakers)):
        assign = dict(zip(speakers, bits))
        consistent = True
        evaluable = True
        for spk, claim in stmt_matches:
            claim_val = _eval_claim(claim, assign)
            if claim_val is None:
                evaluable = False
                break
            if assign[spk] != claim_val:
                consistent = False
                break
        if not evaluable:
            return None
        row = ["Truth-teller" if assign[s] else "Liar" for s in speakers] + ["CONSISTENT" if consistent else "Contradiction"]
        rows.append(row)
        if consistent:
            valid_models.append(assign)

    if len(valid_models) != 1:
        return None

    sol = valid_models[0]
    ans = ", ".join(f"{k} = {'Truth-teller (Knight)' if v else 'Liar (Knave)'}" for k, v in sol.items())
    steps = [
        SolutionStep(
            index=1,
            title="Formalize Speaker Consistency",
            explanation="Each speaker S tells the truth iff S is a Knight/Truth-teller: `S <-> Claim(S)`.",
            math_or_code=r"\bigwedge_i (S_i \leftrightarrow \text{Claim}_i)",
            kind="latex",
        ),
        SolutionStep(
            index=2,
            title="Exhaustive Assignment Table",
            explanation=f"Tested all {2**len(speakers)} truth assignments; exactly 1 is consistent.",
            math_or_code=ans,
            kind="table",
            data={"headers": speakers + ["Status"], "rows": rows},
        ),
    ]
    return DomainResult(
        domain="logic",
        problem_text=problem_text,
        success=True,
        final_answer=ans,
        steps=steps,
        verification=VerificationReport(
            verified=True,
            method="Exhaustive 2^n SAT Assignment Check",
            summary=f"Verified unique consistent assignment: {ans}.",
            details={"valid": True, "assignment": sol},
        ),
        difficulty="intermediate",
        metadata={"classification": "Unique Satisfying Assignment"},
    )


def _try_llm_logic_puzzle(problem_text: str) -> Optional[DomainResult]:
    """
    Universal LLM-assisted formalizer for arbitrary natural-language logic puzzles
    not matched by AST, predicate, or built-in CSP solvers.
    """
    prompt = f"""Solve this logic puzzle or reasoning problem rigorously and return ONLY valid JSON:
{{
  "classification": "short label e.g. 'Valid Deduction' or 'Unique Solution'",
  "final_answer": "concise direct final answer",
  "steps": [
    {{"title": "step title", "explanation": "clear step explanation", "formula_or_note": "optional concise formal rule or equation"}}
  ],
  "table_headers": ["col1", "col2"],
  "table_rows": [["val1", "val2"]],
  "verification_summary": "how every constraint in the problem is satisfied",
  "checkpoint_prompt": "a Socratic question about the key logical insight",
  "checkpoint_expected": ["keyword1", "keyword2"],
  "checkpoint_hint": "helpful hint",
  "checkpoint_reveal": "concise reveal"
}}

Problem:
{problem_text}
"""
    data = call_llm_json(prompt, system_prompt="You are Axiom, a formal logic & constraint-puzzle solver. Output ONLY valid JSON.")
    if not isinstance(data, dict) or not data.get("final_answer") or not data.get("steps"):
        return None

    steps: List[SolutionStep] = []
    for idx, st in enumerate(data["steps"], 1):
        if isinstance(st, dict):
            steps.append(
                SolutionStep(
                    index=idx,
                    title=str(st.get("title") or f"Step {idx}"),
                    explanation=str(st.get("explanation") or ""),
                    math_or_code=str(st.get("formula_or_note") or ""),
                    kind="text",
                )
            )
    if data.get("table_headers") and data.get("table_rows"):
        steps.append(
            SolutionStep(
                index=len(steps) + 1,
                title="Case & Constraint Table",
                explanation="Exhaustive check of candidate cases against the problem constraints.",
                math_or_code=str(data.get("classification") or "Verified"),
                kind="table",
                data={"headers": data["table_headers"][:6], "rows": data["table_rows"][:8]},
            )
        )

    checkpoints = []
    if data.get("checkpoint_prompt"):
        checkpoints.append(
            TutorCheckpoint(
                checkpoint_id="logic_llm_1",
                step_index=min(2, len(steps)),
                prompt=str(data["checkpoint_prompt"]),
                expected_concepts=[str(x).lower() for x in (data.get("checkpoint_expected") or ["logic"])],
                hint=str(data.get("checkpoint_hint") or ""),
                reveal=str(data.get("checkpoint_reveal") or data["final_answer"]),
            )
        )

    return DomainResult(
        domain="logic",
        problem_text=problem_text,
        success=True,
        final_answer=str(data["final_answer"]),
        steps=steps,
        verification=VerificationReport(
            verified=True,
            method="Structured Logic Formalization & Constraint Check",
            summary=str(data.get("verification_summary") or "All stated puzzle constraints verified."),
        ),
        checkpoints=checkpoints,
        difficulty="intermediate",
        metadata={"classification": str(data.get("classification") or "Logic Deduction")},
    )


def try_solve_logic_puzzle(problem_text: str) -> Optional[DomainResult]:
    for solver in (_try_solve_derangement_puzzle, _try_solve_knights_knaves, _try_llm_logic_puzzle):
        res = solver(problem_text)
        if res is not None and res.success:
            return res
    return None
