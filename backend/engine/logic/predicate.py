import re
from typing import Optional

from ..core.models import DomainResult, SolutionStep, TutorCheckpoint, VerificationReport


def looks_like_predicate_logic(text: str) -> bool:
    t = (text or "").lower()
    return any(
        k in t
        for k in (
            "forall",
            "exists",
            "∀",
            "∃",
            "all ",
            "every ",
            "no ",
            "some ",
        )
    ) and ("|-" in text or "therefore" in t or "conclude" in t or "∴" in text)


def _norm_pred_name(s: str) -> str:
    w = re.sub(r"[^a-zA-Z0-9_]", "", s.strip())
    return w.capitalize() if w else "P"


def try_solve_predicate_logic(problem_text: str) -> Optional[DomainResult]:
    """
    Solves Milestone-6 First-Order / Syllogistic Predicate Logic arguments:
    1) Formal quantifiers: `forall x (Human(x) -> Mortal(x)), Human(socrates) |- Mortal(socrates)`
    2) Natural-language universal/negative syllogisms:
       `All humans are mortal. Socrates is human. Therefore Socrates is mortal.`
    """
    if not looks_like_predicate_logic(problem_text):
        return None

    parts = re.split(
        r"\s*(?:\|-|⊢|∴|\btherefore\b|\bconclude\b)\s*",
        problem_text.strip(),
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    if len(parts) != 2:
        return None

    prem_raw, conc_raw = parts[0].strip(), parts[1].strip(" .?")
    prem_list = [p.strip() for p in re.split(r"[.;\n]|,(?![^()]*\))", prem_raw) if p.strip()]

    # Track universal rules (P -> Q) and negated universal rules (P -> ~Q), plus ground facts
    universal_rules: list[tuple[str, str, bool]] = []  # (antecedent_pred, consequent_pred, negated)
    facts: set[tuple[str, str, bool]] = set()  # (pred, entity, negated)

    # Parse formal & English premises
    for p in prem_list:
        # Formal: forall x (P(x) -> Q(x))
        m_fa = re.match(
            r"^(?:forall|∀)\s*[a-zA-Z]\s*\(?\s*([A-Za-z_]\w*)\([a-zA-Z]\)\s*(?:->|→)\s*(~|¬)?([A-Za-z_]\w*)\([a-zA-Z]\)\s*\)?$",
            p,
            re.IGNORECASE,
        )
        if m_fa:
            universal_rules.append((m_fa.group(1).lower(), m_fa.group(3).lower(), bool(m_fa.group(2))))
            continue

        # Ground atom: P(a) or ~P(a)
        m_atom = re.match(r"^(~|¬)?([A-Za-z_]\w*)\(\s*([A-Za-z_]\w*)\s*\)$", p)
        if m_atom:
            facts.add((m_atom.group(2).lower(), m_atom.group(3).lower(), bool(m_atom.group(1))))
            continue

        # Natural language: "All X are Y" / "Every X is Y" / "No X is Y"
        m_all = re.match(r"^(?:all|every)\s+([a-zA-Z]+?)(?:s)?\s+(?:are|is)\s+(not\s+)?([a-zA-Z]+?)(?:s)?$", p, re.IGNORECASE)
        if m_all:
            universal_rules.append((m_all.group(1).lower(), m_all.group(3).lower(), bool(m_all.group(2))))
            continue

        m_no = re.match(r"^no\s+([a-zA-Z]+?)(?:s)?\s+(?:are|is)\s+([a-zA-Z]+?)(?:s)?$", p, re.IGNORECASE)
        if m_no:
            universal_rules.append((m_no.group(1).lower(), m_no.group(2).lower(), True))
            continue

        # Natural language ground fact: "Socrates is human" / "Socrates is a human" / "Socrates is not mortal"
        m_is = re.match(r"^([a-zA-Z]+)\s+is\s+(not\s+)?(?:an?\s+)?([a-zA-Z]+?)(?:s)?$", p, re.IGNORECASE)
        if m_is:
            facts.add((m_is.group(3).lower(), m_is.group(1).lower(), bool(m_is.group(2))))
            continue

    # Parse target conclusion
    target_fact = None
    m_c_atom = re.match(r"^(~|¬)?([A-Za-z_]\w*)\(\s*([A-Za-z_]\w*)\s*\)$", conc_raw)
    if m_c_atom:
        target_fact = (m_c_atom.group(2).lower(), m_c_atom.group(3).lower(), bool(m_c_atom.group(1)))
    else:
        m_c_is = re.match(r"^([a-zA-Z]+)\s+is\s+(not\s+)?(?:an?\s+)?([a-zA-Z]+?)(?:s)?$", conc_raw, re.IGNORECASE)
        if m_c_is:
            target_fact = (m_c_is.group(3).lower(), m_c_is.group(1).lower(), bool(m_c_is.group(2)))

    if not universal_rules or target_fact is None:
        return None

    # Forward-chain Universal Instantiation + Modus Ponens + Modus Tollens + Universal Chaining
    proof_lines = []
    line_no = 1
    for ant, con, neg in universal_rules:
        con_txt = rf"\neg {_norm_pred_name(con)}(x)" if neg else rf"{_norm_pred_name(con)}(x)"
        proof_lines.append((line_no, rf"\forall x\,({_norm_pred_name(ant)}(x) \to {con_txt})", "Premise (Universal)"))
        line_no += 1
    for pred, ent, neg in sorted(facts):
        txt = rf"\neg {_norm_pred_name(pred)}({ent})" if neg else rf"{_norm_pred_name(pred)}({ent})"
        proof_lines.append((line_no, txt, "Premise (Ground Fact)"))
        line_no += 1

    derived = set(facts)
    changed = True
    while changed and target_fact not in derived:
        changed = False
        for ant, con, neg in universal_rules:
            for pred, ent, f_neg in list(derived):
                # Modus Ponens: P(a), forall x (P(x) -> (~)Q(x)) |- (~)Q(a)
                if pred == ant and not f_neg:
                    new_fact = (con, ent, neg)
                    if new_fact not in derived:
                        inst_con = rf"\neg {_norm_pred_name(con)}({ent})" if neg else rf"{_norm_pred_name(con)}({ent})"
                        proof_lines.append((
                            line_no,
                            rf"{_norm_pred_name(ant)}({ent}) \to {inst_con}",
                            f"Universal Instantiation (x := {ent})",
                        ))
                        line_no += 1
                        derived.add(new_fact)
                        proof_lines.append((line_no, inst_con, "Modus Ponens"))
                        line_no += 1
                        changed = True
                # Modus Tollens: ~Q(a), forall x (P(x) -> Q(x)) |- ~P(a) (or Q(a) with P->~Q)
                if pred == con and f_neg != neg:
                    new_fact = (ant, ent, True)
                    if new_fact not in derived:
                        inst_con = rf"\neg {_norm_pred_name(con)}({ent})" if neg else rf"{_norm_pred_name(con)}({ent})"
                        neg_ant = rf"\neg {_norm_pred_name(ant)}({ent})"
                        proof_lines.append((
                            line_no,
                            rf"{_norm_pred_name(ant)}({ent}) \to {inst_con}",
                            f"Universal Instantiation (x := {ent})",
                        ))
                        line_no += 1
                        derived.add(new_fact)
                        proof_lines.append((line_no, neg_ant, "Modus Tollens"))
                        line_no += 1
                        changed = True

    is_valid = target_fact in derived
    classification = "Valid Predicate Inference" if is_valid else "Not Entailed by Premises"

    proof_text = "\n".join(f"{n}. {expr}  [{rule}]" for n, expr, rule in proof_lines)
    steps = [
        SolutionStep(
            index=1,
            title="Predicate Logic Formalization",
            explanation="Translated universal rules and ground facts into first-order logic predicates.",
            math_or_code=" \\\\ ".join(expr for _, expr, _ in proof_lines[: len(universal_rules) + len(facts)]),
            kind="latex",
        ),
        SolutionStep(
            index=2,
            title="Universal Instantiation & Modus Ponens Proof",
            explanation=proof_text,
            math_or_code=" \\\\ ".join(rf"{n}.\ {expr}\quad\text{{({rule})}}" for n, expr, rule in proof_lines),
            kind="latex",
        ),
    ]

    checkpoints = [
        TutorCheckpoint(
            checkpoint_id="pred_logic_1",
            step_index=2,
            prompt="To apply a universal statement `∀x (P(x) -> Q(x))` to a specific individual `a`, which inference step must we perform first?",
            expected_concepts=["universal instantiation", "instantiate", "substitute", "plug in", "modus ponens"],
            choices=[
                "Universal Instantiation (substitute `x := a`), then Modus Ponens",
                "Truth Table over 2^x rows",
            ],
            hint="Quantified variables (`∀x`) must be instantiated to a concrete constant `a` before Modus Ponens applies.",
            reveal="Universal Instantiation turns `∀x (P(x) -> Q(x))` into `P(a) -> Q(a)`, then Modus Ponens yields `Q(a)`.",
        )
    ]

    return DomainResult(
        domain="logic",
        problem_text=problem_text,
        success=True,
        final_answer=classification,
        steps=steps,
        verification=VerificationReport(
            verified=is_valid,
            method="First-Order Universal Instantiation + Modus Ponens",
            summary=(
                f"Conclusion `{_norm_pred_name(target_fact[0])}({target_fact[1]})` derived in {len(proof_lines)} lines."
                if is_valid
                else "Conclusion could not be derived from the given predicate premises."
            ),
            details={"valid": is_valid, "predicate_mode": True},
        ),
        checkpoints=checkpoints,
        difficulty="intermediate",
        metadata={"classification": classification, "predicate_mode": True},
    )
