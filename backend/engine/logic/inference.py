from dataclasses import dataclass
from typing import Dict, List, Tuple

from .ast_parser import And, Iff, Implies, LogicNode, Not, Or


@dataclass
class ProofLine:
    line_no: int
    formula: LogicNode
    rule: str
    cited_lines: Tuple[int, ...] = ()


def _negate(node: LogicNode) -> LogicNode:
    if isinstance(node, Not):
        return node.operand
    return Not(node)


def derive_one_step(known: Dict[LogicNode, ProofLine]) -> List[Tuple[LogicNode, str, Tuple[int, ...]]]:
    """Generates valid single-step inferences from currently known ProofLines."""
    items = list(known.items())
    derived: List[Tuple[LogicNode, str, Tuple[int, ...]]] = []

    for f, line in items:
        # Double Negation Elimination: ~~A |- A
        if isinstance(f, Not) and isinstance(f.operand, Not):
            cand = f.operand.operand
            if cand not in known:
                derived.append((cand, "Double Negation Elimination", (line.line_no,)))

        # Simplification: A & B |- A, B
        if isinstance(f, And):
            for part in (f.left, f.right):
                if part not in known:
                    derived.append((part, "Simplification", (line.line_no,)))

        # Biconditional Elimination: A <-> B |- A -> B, B -> A
        if isinstance(f, Iff):
            for imp in (Implies(f.left, f.right), Implies(f.right, f.left)):
                if imp not in known:
                    derived.append((imp, "Biconditional Elimination", (line.line_no,)))

        # De Morgan's Laws: ~(A & B) |- ~A | ~B, ~(A | B) |- ~A & ~B
        if isinstance(f, Not) and isinstance(f.operand, And):
            cand = Or(_negate(f.operand.left), _negate(f.operand.right))
            if cand not in known:
                derived.append((cand, "De Morgan's Law", (line.line_no,)))
        if isinstance(f, Not) and isinstance(f.operand, Or):
            cand = And(_negate(f.operand.left), _negate(f.operand.right))
            if cand not in known:
                derived.append((cand, "De Morgan's Law", (line.line_no,)))

    for f1, l1 in items:
        for f2, l2 in items:
            if l1.line_no == l2.line_no:
                continue

            # Modus Ponens: A -> B, A |- B
            if isinstance(f1, Implies) and f1.left == f2:
                if f1.right not in known:
                    derived.append((f1.right, "Modus Ponens", (l1.line_no, l2.line_no)))

            # Modus Tollens: A -> B, ~B |- ~A
            if isinstance(f1, Implies) and f2 == _negate(f1.right):
                cand = _negate(f1.left)
                if cand not in known:
                    derived.append((cand, "Modus Tollens", (l1.line_no, l2.line_no)))

            # Hypothetical Syllogism: A -> B, B -> C |- A -> C
            if isinstance(f1, Implies) and isinstance(f2, Implies) and f1.right == f2.left:
                cand = Implies(f1.left, f2.right)
                if cand not in known:
                    derived.append((cand, "Hypothetical Syllogism", (l1.line_no, l2.line_no)))

            # Disjunctive Syllogism: A | B, ~A |- B  or  A | B, ~B |- A
            if isinstance(f1, Or):
                if f2 == _negate(f1.left) and f1.right not in known:
                    derived.append((f1.right, "Disjunctive Syllogism", (l1.line_no, l2.line_no)))
                if f2 == _negate(f1.right) and f1.left not in known:
                    derived.append((f1.left, "Disjunctive Syllogism", (l1.line_no, l2.line_no)))

    return derived
