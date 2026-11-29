import re
from dataclasses import dataclass
from typing import Dict, List, Set


class LogicNode:
    def evaluate(self, env: Dict[str, bool]) -> bool:
        raise NotImplementedError

    def variables(self) -> Set[str]:
        raise NotImplementedError

    def to_str(self, parens: bool = False) -> str:
        raise NotImplementedError

    def to_latex(self, parens: bool = False) -> str:
        raise NotImplementedError

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and repr(self) == repr(other)

    def __hash__(self) -> int:
        return hash(repr(self))


@dataclass(frozen=True)
class PropVar(LogicNode):
    name: str

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return bool(env[self.name])

    def variables(self) -> Set[str]:
        return {self.name}

    def to_str(self, parens: bool = False) -> str:
        return self.name

    def to_latex(self, parens: bool = False) -> str:
        return self.name


@dataclass(frozen=True)
class Not(LogicNode):
    operand: LogicNode

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return not self.operand.evaluate(env)

    def variables(self) -> Set[str]:
        return self.operand.variables()

    def to_str(self, parens: bool = False) -> str:
        inner = self.operand.to_str(parens=not isinstance(self.operand, (PropVar, Not)))
        return f"~{inner}"

    def to_latex(self, parens: bool = False) -> str:
        inner = self.operand.to_latex(parens=not isinstance(self.operand, (PropVar, Not)))
        return rf"\neg {inner}"


@dataclass(frozen=True)
class And(LogicNode):
    left: LogicNode
    right: LogicNode

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return self.left.evaluate(env) and self.right.evaluate(env)

    def variables(self) -> Set[str]:
        return self.left.variables() | self.right.variables()

    def to_str(self, parens: bool = False) -> str:
        s = f"{self.left.to_str(parens=True)} & {self.right.to_str(parens=True)}"
        return f"({s})" if parens else s

    def to_latex(self, parens: bool = False) -> str:
        s = rf"{self.left.to_latex(parens=True)} \land {self.right.to_latex(parens=True)}"
        return f"({s})" if parens else s


@dataclass(frozen=True)
class Or(LogicNode):
    left: LogicNode
    right: LogicNode

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return self.left.evaluate(env) or self.right.evaluate(env)

    def variables(self) -> Set[str]:
        return self.left.variables() | self.right.variables()

    def to_str(self, parens: bool = False) -> str:
        s = f"{self.left.to_str(parens=True)} | {self.right.to_str(parens=True)}"
        return f"({s})" if parens else s

    def to_latex(self, parens: bool = False) -> str:
        s = rf"{self.left.to_latex(parens=True)} \lor {self.right.to_latex(parens=True)}"
        return f"({s})" if parens else s


@dataclass(frozen=True)
class Implies(LogicNode):
    left: LogicNode
    right: LogicNode

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return (not self.left.evaluate(env)) or self.right.evaluate(env)

    def variables(self) -> Set[str]:
        return self.left.variables() | self.right.variables()

    def to_str(self, parens: bool = False) -> str:
        s = f"{self.left.to_str(parens=True)} -> {self.right.to_str(parens=True)}"
        return f"({s})" if parens else s

    def to_latex(self, parens: bool = False) -> str:
        s = rf"{self.left.to_latex(parens=True)} \to {self.right.to_latex(parens=True)}"
        return f"({s})" if parens else s


@dataclass(frozen=True)
class Iff(LogicNode):
    left: LogicNode
    right: LogicNode

    def evaluate(self, env: Dict[str, bool]) -> bool:
        return self.left.evaluate(env) == self.right.evaluate(env)

    def variables(self) -> Set[str]:
        return self.left.variables() | self.right.variables()

    def to_str(self, parens: bool = False) -> str:
        s = f"{self.left.to_str(parens=True)} <-> {self.right.to_str(parens=True)}"
        return f"({s})" if parens else s

    def to_latex(self, parens: bool = False) -> str:
        s = rf"{self.left.to_latex(parens=True)} \leftrightarrow {self.right.to_latex(parens=True)}"
        return f"({s})" if parens else s


_TOKEN_SPEC = [
    ("IFF", r"<->|<=>|↔|\\leftrightarrow|\\iff|\biff\b"),
    ("IMPLIES", r"->|=>|→|\\to|\\rightarrow|\bimplies\b"),
    ("AND", r"&&|&|∧|\\land|\band\b"),
    ("OR", r"\|\||\||∨|\\lor|\bor\b"),
    ("NOT", r"¬|~|!|\\neg|\\lnot|\bnot\b"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("VAR", r"[A-Za-z][A-Za-z0-9_]*"),
    ("SKIP", r"\s+"),
]
_TOKEN_RE = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in _TOKEN_SPEC), re.IGNORECASE)


def tokenize_logic(expr: str) -> List[tuple[str, str]]:
    tokens: List[tuple[str, str]] = []
    pos = 0
    while pos < len(expr):
        m = _TOKEN_RE.match(expr, pos)
        if not m:
            raise ValueError(f"Unexpected character in logic expression at index {pos}: '{expr[pos:]}'")
        kind = m.lastgroup
        val = m.group()
        if kind != "SKIP":
            tokens.append((kind, val))
        pos = m.end()
    return tokens


class _LogicParser:
    def __init__(self, tokens: List[tuple[str, str]]):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self, expected_kind: str = None):
        tok = self.peek()
        if tok is None:
            raise ValueError("Unexpected end of logic expression")
        if expected_kind and tok[0] != expected_kind:
            raise ValueError(f"Expected {expected_kind}, got {tok}")
        self.pos += 1
        return tok

    def parse(self) -> LogicNode:
        node = self._parse_iff()
        if self.pos < len(self.tokens):
            raise ValueError(f"Unexpected trailing token: {self.tokens[self.pos]}")
        return node

    def _parse_iff(self) -> LogicNode:
        left = self._parse_implies()
        while self.peek() and self.peek()[0] == "IFF":
            self.consume("IFF")
            right = self._parse_implies()
            left = Iff(left, right)
        return left

    def _parse_implies(self) -> LogicNode:
        left = self._parse_or()
        if self.peek() and self.peek()[0] == "IMPLIES":
            self.consume("IMPLIES")
            right = self._parse_implies()  # right-associative
            return Implies(left, right)
        return left

    def _parse_or(self) -> LogicNode:
        left = self._parse_and()
        while self.peek() and self.peek()[0] == "OR":
            self.consume("OR")
            right = self._parse_and()
            left = Or(left, right)
        return left

    def _parse_and(self) -> LogicNode:
        left = self._parse_not()
        while self.peek() and self.peek()[0] == "AND":
            self.consume("AND")
            right = self._parse_not()
            left = And(left, right)
        return left

    def _parse_not(self) -> LogicNode:
        if self.peek() and self.peek()[0] == "NOT":
            self.consume("NOT")
            return Not(self._parse_not())
        return self._parse_atom()

    def _parse_atom(self) -> LogicNode:
        tok = self.peek()
        if not tok:
            raise ValueError("Unexpected end of expression while parsing atom")
        if tok[0] == "LPAREN":
            self.consume("LPAREN")
            node = self._parse_iff()
            self.consume("RPAREN")
            return node
        if tok[0] == "VAR":
            self.consume("VAR")
            return PropVar(tok[1])
        raise ValueError(f"Unexpected token while parsing atom: {tok}")


def parse_logic_expr(expr: str) -> LogicNode:
    cleaned = (expr or "").strip()
    if not cleaned:
        raise ValueError("Empty logic expression")
    tokens = tokenize_logic(cleaned)
    return _LogicParser(tokens).parse()
