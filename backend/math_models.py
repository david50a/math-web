from dataclasses import dataclass
from typing import Dict, List, Union, Tuple, Any, Optional
import math
import re
import ast


@dataclass
class MathStep:
    description: str
    latex: str
    type: str  # 'matrix', 'equation', 'text'
    data: Any = None


class Node:
    pass


@dataclass
class Const(Node):
    value: float


@dataclass
class Var(Node):
    name: str = 'x'


@dataclass
class Add(Node):
    left: Node
    right: Node


@dataclass
class Mul(Node):
    left: Node
    right: Node


@dataclass
class Pow(Node):
    base: Node
    exp: Union[int, float]


@dataclass
class Sin(Node):
    inner: Node


@dataclass
class Cos(Node):
    inner: Node


@dataclass
class Tan(Node):
    inner: Node


@dataclass
class Sec(Node):
    inner: Node


@dataclass
class Csc(Node):
    inner: Node


@dataclass
class Cot(Node):
    inner: Node


@dataclass
class Exp(Node):
    inner: Node


@dataclass
class Ln(Node):
    inner: Node


@dataclass
class Arcsin(Node):
    inner: Node


@dataclass
class Arccos(Node):
    inner: Node


@dataclass
class Arctan(Node):
    inner: Node


@dataclass
class Abs(Node):
    inner: Node


@dataclass
class Sinh(Node):
    inner: Node


@dataclass
class Cosh(Node):
    inner: Node


@dataclass
class Tanh(Node):
    inner: Node


_UNARY_NODE_TYPES = (Sin, Cos, Tan, Sec, Csc, Cot, Exp, Ln, Arcsin, Arccos, Arctan, Abs, Sinh, Cosh, Tanh)

_KNOWN_FUNCTIONS = (
    'arcsin', 'arccos', 'arctan',
    'asin', 'acos', 'atan',
    'sinh', 'cosh', 'tanh',
    'sin', 'cos', 'tan', 'sec', 'csc', 'cot',
    'sqrt', 'exp', 'ln', 'log', 'abs',
)


def _clean_zero(val: float) -> float:
    return 0.0 if abs(val) < 1e-12 else float(val)


def _fmt_const_str(val: float) -> str:
    val = _clean_zero(val)
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    if abs(val - math.pi) < 1e-9:
        return "pi"
    if abs(val + math.pi) < 1e-9:
        return "-pi"
    return f"{val:.6g}"


def _fmt_const_latex(val: float) -> str:
    val = _clean_zero(val)
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    if abs(val - math.pi) < 1e-9:
        return r"\pi"
    if abs(val + math.pi) < 1e-9:
        return r"-\pi"
    return f"{val:.4g}"


def depends_on(node: Node, var_name: Optional[str] = None) -> bool:
    """Return True if node contains Var(var_name) (or any Var when var_name is None)."""
    if isinstance(node, Const):
        return False
    if isinstance(node, Var):
        return True if var_name is None else (node.name == var_name)
    if isinstance(node, (Add, Mul)):
        return depends_on(node.left, var_name) or depends_on(node.right, var_name)
    if isinstance(node, Pow):
        return depends_on(node.base, var_name)
    if isinstance(node, _UNARY_NODE_TYPES):
        return depends_on(node.inner, var_name)
    return False


def eval_ast(node: Node, values: Union[float, Dict[str, float]] = 0.0) -> float:
    """Evaluate a math_models AST numerically at x=values or using a variable map."""
    if isinstance(node, Const):
        return float(node.value)
    if isinstance(node, Var):
        if isinstance(values, dict):
            if node.name not in values:
                raise KeyError(f"No value provided for variable '{node.name}'")
            return float(values[node.name])
        return float(values)
    if isinstance(node, Add):
        return eval_ast(node.left, values) + eval_ast(node.right, values)
    if isinstance(node, Mul):
        return eval_ast(node.left, values) * eval_ast(node.right, values)
    if isinstance(node, Pow):
        return float(eval_ast(node.base, values) ** node.exp)
    if isinstance(node, Sin):
        return math.sin(eval_ast(node.inner, values))
    if isinstance(node, Cos):
        return math.cos(eval_ast(node.inner, values))
    if isinstance(node, Tan):
        return math.tan(eval_ast(node.inner, values))
    if isinstance(node, Sec):
        return 1.0 / math.cos(eval_ast(node.inner, values))
    if isinstance(node, Csc):
        return 1.0 / math.sin(eval_ast(node.inner, values))
    if isinstance(node, Cot):
        return 1.0 / math.tan(eval_ast(node.inner, values))
    if isinstance(node, Exp):
        return math.exp(eval_ast(node.inner, values))
    if isinstance(node, Ln):
        return math.log(eval_ast(node.inner, values))
    if isinstance(node, Arcsin):
        return math.asin(eval_ast(node.inner, values))
    if isinstance(node, Arccos):
        return math.acos(eval_ast(node.inner, values))
    if isinstance(node, Arctan):
        return math.atan(eval_ast(node.inner, values))
    if isinstance(node, Abs):
        return abs(eval_ast(node.inner, values))
    if isinstance(node, Sinh):
        return math.sinh(eval_ast(node.inner, values))
    if isinstance(node, Cosh):
        return math.cosh(eval_ast(node.inner, values))
    if isinstance(node, Tanh):
        return math.tanh(eval_ast(node.inner, values))
    raise TypeError(f"Unknown node type: {type(node)}")


def to_string(node: Node) -> str:
    if isinstance(node, Const):
        return _fmt_const_str(node.value)
    if isinstance(node, Var):
        return node.name
    if isinstance(node, Add):
        return f"({to_string(node.left)} + {to_string(node.right)})"
    if isinstance(node, Mul):
        return f"({to_string(node.left)} * {to_string(node.right)})"
    if isinstance(node, Pow):
        exp_val = node.exp
        if isinstance(exp_val, float) and abs(exp_val - round(exp_val)) < 1e-9:
            exp_val = int(round(exp_val))
        return f"({to_string(node.base)}^{exp_val})"
    if isinstance(node, Sin):
        return f"sin({to_string(node.inner)})"
    if isinstance(node, Cos):
        return f"cos({to_string(node.inner)})"
    if isinstance(node, Tan):
        return f"tan({to_string(node.inner)})"
    if isinstance(node, Sec):
        return f"sec({to_string(node.inner)})"
    if isinstance(node, Csc):
        return f"csc({to_string(node.inner)})"
    if isinstance(node, Cot):
        return f"cot({to_string(node.inner)})"
    if isinstance(node, Exp):
        return f"e^({to_string(node.inner)})"
    if isinstance(node, Ln):
        return f"ln({to_string(node.inner)})"
    if isinstance(node, Arcsin):
        return f"arcsin({to_string(node.inner)})"
    if isinstance(node, Arccos):
        return f"arccos({to_string(node.inner)})"
    if isinstance(node, Arctan):
        return f"arctan({to_string(node.inner)})"
    if isinstance(node, Abs):
        return f"abs({to_string(node.inner)})"
    if isinstance(node, Sinh):
        return f"sinh({to_string(node.inner)})"
    if isinstance(node, Cosh):
        return f"cosh({to_string(node.inner)})"
    if isinstance(node, Tanh):
        return f"tanh({to_string(node.inner)})"
    raise TypeError(f"Unknown node type: {type(node)}")


def _format_positive_power_latex(base: Node, exp_val: Union[int, float]) -> str:
    if abs(exp_val - 0.5) < 1e-9:
        return rf"\sqrt{{{to_latex(base, 0)}}}"
    if abs(exp_val - 1.0) < 1e-9:
        return to_latex(base, 0)
    if isinstance(exp_val, float) and abs(exp_val - round(exp_val)) < 1e-9:
        exp_val = int(round(exp_val))
    base_str = to_latex(base, 3)
    return rf"{base_str}^{{{exp_val}}}"


def to_latex(node: Node, prec: int = 0) -> str:
    # Operator precedence: Add: 1, Mul: 2, Pow: 3, Atoms: 4
    if isinstance(node, Const):
        return _fmt_const_latex(node.value)
    if isinstance(node, Var):
        if node.name in ("theta", "alpha", "beta", "gamma", "delta", "lambda", "omega", "phi", "sigma"):
            return rf"\{node.name}"
        return node.name
    if isinstance(node, Add):
        # Handle subtraction formatting: A + (-c * B) -> A - c*B
        if isinstance(node.right, Mul) and isinstance(node.right.left, Const) and node.right.left.value < 0:
            pos_const = Const(-node.right.left.value)
            pos_right = node.right.right if abs(pos_const.value - 1.0) < 1e-9 else Mul(pos_const, node.right.right)
            res = f"{to_latex(node.left, 1)} - {to_latex(pos_right, 1)}"
            return f"({res})" if prec > 1 else res
        elif isinstance(node.right, Const) and node.right.value < 0:
            res = f"{to_latex(node.left, 1)} - {to_latex(Const(-node.right.value), 1)}"
            return f"({res})" if prec > 1 else res
        else:
            res = f"{to_latex(node.left, 1)} + {to_latex(node.right, 1)}"
            return f"({res})" if prec > 1 else res
    if isinstance(node, Mul):
        # Handle fraction format A / B^n when right term is Pow(B, -n)
        if isinstance(node.right, Pow) and node.right.exp < 0:
            denom = _format_positive_power_latex(node.right.base, -node.right.exp)
            if isinstance(node.left, Const) and node.left.value < 0:
                num = _fmt_const_latex(-node.left.value)
                return rf"-\frac{{{num}}}{{{denom}}}"
            return rf"\frac{{{to_latex(node.left, 0)}}}{{{denom}}}"
        if isinstance(node.left, Pow) and node.left.exp < 0:
            denom = _format_positive_power_latex(node.left.base, -node.left.exp)
            return rf"\frac{{{to_latex(node.right, 0)}}}{{{denom}}}"
        # Handle -1 * X -> -X
        if isinstance(node.left, Const) and abs(node.left.value + 1.0) < 1e-9:
            r_str = to_latex(node.right, 2)
            res = f"-{r_str}"
            return f"({res})" if prec > 2 else res
        l_str = to_latex(node.left, 2)
        r_str = to_latex(node.right, 2)
        # Omission of \cdot only if left is Const and right doesn't start with a digit, dot, or minus
        if isinstance(node.left, Const) and r_str and not (r_str[0].isdigit() or r_str[0] in ['.', '-']):
            res = f"{l_str}{r_str}"
        else:
            res = rf"{l_str} \cdot {r_str}"
        return f"({res})" if prec > 2 else res
    if isinstance(node, Pow):
        if node.exp < 0:
            denom = _format_positive_power_latex(node.base, -node.exp)
            return rf"\frac{{1}}{{{denom}}}"
        if abs(node.exp - 0.5) < 1e-9:
            return rf"\sqrt{{{to_latex(node.base, 0)}}}"
        exp_val = node.exp
        if isinstance(exp_val, float) and abs(exp_val - round(exp_val)) < 1e-9:
            exp_val = int(round(exp_val))
        base_str = to_latex(node.base, 3)
        return rf"{base_str}^{{{exp_val}}}"
    if isinstance(node, Sin):
        return rf"\sin\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Cos):
        return rf"\cos\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Tan):
        return rf"\tan\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Sec):
        return rf"\sec\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Csc):
        return rf"\csc\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Cot):
        return rf"\cot\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Exp):
        return rf"e^{{{to_latex(node.inner, 0)}}}"
    if isinstance(node, Ln):
        return rf"\ln\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Arcsin):
        return rf"\arcsin\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Arccos):
        return rf"\arccos\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Arctan):
        return rf"\arctan\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Abs):
        return rf"\left|{to_latex(node.inner, 0)}\right|"
    if isinstance(node, Sinh):
        return rf"\sinh\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Cosh):
        return rf"\cosh\left({to_latex(node.inner, 0)}\right)"
    if isinstance(node, Tanh):
        return rf"\tanh\left({to_latex(node.inner, 0)}\right)"
    raise TypeError(f"Unknown node type: {type(node)}")


def _flatten_add(node: Node) -> List[Node]:
    if isinstance(node, Add):
        return _flatten_add(node.left) + _flatten_add(node.right)
    return [node]


def _split_coeff_base(node: Node) -> Tuple[float, Optional[Node]]:
    if isinstance(node, Const):
        return float(node.value), None
    if isinstance(node, Mul) and isinstance(node.left, Const):
        return float(node.left.value), node.right
    return 1.0, node


def _combine_like_terms(terms: List[Node]) -> Node:
    const_sum = 0.0
    ordered_keys: List[str] = []
    buckets: Dict[str, Tuple[float, Node]] = {}

    for term in terms:
        coeff, base = _split_coeff_base(term)
        if base is None:
            const_sum += coeff
        else:
            key = to_string(base)
            if key in buckets:
                prev_c, prev_node = buckets[key]
                buckets[key] = (prev_c + coeff, prev_node)
            else:
                ordered_keys.append(key)
                buckets[key] = (coeff, base)

    rebuilt: List[Node] = []
    for key in ordered_keys:
        coeff, base = buckets[key]
        coeff = _clean_zero(coeff)
        if coeff == 0.0:
            continue
        if abs(coeff - 1.0) < 1e-9:
            rebuilt.append(base)
        else:
            rebuilt.append(Mul(Const(coeff), base))

    const_sum = _clean_zero(const_sum)
    if const_sum != 0.0:
        rebuilt.append(Const(const_sum))

    if not rebuilt:
        return Const(0)
    acc = rebuilt[0]
    for item in rebuilt[1:]:
        acc = Add(acc, item)
    return acc


def _combine_power_mul(l: Node, r: Node) -> Optional[Node]:
    """Combine identical bases in multiplication: u*u -> u^2, u^a * u^b -> u^(a+b)."""
    if isinstance(l, Pow) and isinstance(r, Pow) and l.base == r.base:
        return simplify(Pow(l.base, _clean_zero(l.exp + r.exp)))
    if isinstance(l, Pow) and l.base == r:
        return simplify(Pow(l.base, _clean_zero(l.exp + 1)))
    if isinstance(r, Pow) and r.base == l:
        return simplify(Pow(r.base, _clean_zero(r.exp + 1)))
    if l == r and not isinstance(l, Const):
        return simplify(Pow(l, 2))
    return None


def simplify(node: Node) -> Node:
    if isinstance(node, Const):
        return Const(_clean_zero(node.value))

    if isinstance(node, Add):
        l, r = simplify(node.left), simplify(node.right)
        if isinstance(l, Const) and abs(l.value) < 1e-12:
            return r
        if isinstance(r, Const) and abs(r.value) < 1e-12:
            return l
        if isinstance(l, Const) and isinstance(r, Const):
            return Const(_clean_zero(l.value + r.value))
        terms = _flatten_add(l) + _flatten_add(r)
        return _combine_like_terms(terms)

    if isinstance(node, Mul):
        l, r = simplify(node.left), simplify(node.right)
        if (isinstance(l, Const) and abs(l.value) < 1e-12) or (isinstance(r, Const) and abs(r.value) < 1e-12):
            return Const(0)
        if isinstance(l, Const) and abs(l.value - 1.0) < 1e-9:
            return r
        if isinstance(r, Const) and abs(r.value - 1.0) < 1e-9:
            return l
        if isinstance(l, Const) and isinstance(r, Const):
            return Const(_clean_zero(l.value * r.value))
        # Canonicalize constant factor to the left: u * c -> c * u
        if isinstance(r, Const) and not isinstance(l, Const):
            return simplify(Mul(r, l))
        # Fold nested constants: c1 * (c2 * u) -> (c1 * c2) * u
        if isinstance(l, Const) and isinstance(r, Mul) and isinstance(r.left, Const):
            return simplify(Mul(Const(_clean_zero(l.value * r.left.value)), r.right))
        # Fold (c1 * u) * (c2 * v) -> (c1 * c2) * (u * v)
        if isinstance(l, Mul) and isinstance(l.left, Const) and isinstance(r, Mul) and isinstance(r.left, Const):
            return simplify(Mul(Const(_clean_zero(l.left.value * r.left.value)), simplify(Mul(l.right, r.right))))
        # Pull constant from left product: (c * u) * v -> c * (u * v)
        if isinstance(l, Mul) and isinstance(l.left, Const):
            combined_uv = _combine_power_mul(l.right, r)
            if combined_uv is not None:
                return simplify(Mul(l.left, combined_uv))
            return Mul(l.left, Mul(l.right, r))
        # Pull constant from right product: u * (c * v) -> c * (u * v)
        if isinstance(r, Mul) and isinstance(r.left, Const):
            return simplify(Mul(r.left, simplify(Mul(l, r.right))))
        # Combine identical bases
        combined = _combine_power_mul(l, r)
        if combined is not None:
            return combined
        return Mul(l, r)

    if isinstance(node, Pow):
        b = simplify(node.base)
        exp_v = _clean_zero(float(node.exp))
        if abs(exp_v) < 1e-12:
            return Const(1)
        if abs(exp_v - 1.0) < 1e-9:
            return b
        if isinstance(b, Const):
            if b.value == 0.0 and exp_v < 0:
                return Pow(b, exp_v)
            if b.value >= 0.0 or abs(exp_v - round(exp_v)) < 1e-9:
                try:
                    val = b.value ** (int(round(exp_v)) if abs(exp_v - round(exp_v)) < 1e-9 else exp_v)
                    if isinstance(val, (int, float)) and math.isfinite(val):
                        return Const(_clean_zero(float(val)))
                except Exception:
                    pass
        if isinstance(b, Pow):
            # Safe exponent multiplication when exponents are integers
            if abs(b.exp - round(b.exp)) < 1e-9 and abs(exp_v - round(exp_v)) < 1e-9:
                return simplify(Pow(b.base, b.exp * exp_v))
        exp_clean: Union[int, float] = int(round(exp_v)) if abs(exp_v - round(exp_v)) < 1e-9 else exp_v
        return Pow(b, exp_clean)

    if isinstance(node, Exp):
        inner = simplify(node.inner)
        if isinstance(inner, Const) and abs(inner.value) < 1e-12:
            return Const(1)
        if isinstance(inner, Ln):
            return inner.inner
        return Exp(inner)

    if isinstance(node, Ln):
        inner = simplify(node.inner)
        if isinstance(inner, Const) and abs(inner.value - 1.0) < 1e-9:
            return Const(0)
        if isinstance(inner, Exp):
            return inner.inner
        return Ln(inner)

    if isinstance(node, Sin):
        return Sin(simplify(node.inner))
    if isinstance(node, Cos):
        return Cos(simplify(node.inner))
    if isinstance(node, Tan):
        return Tan(simplify(node.inner))
    if isinstance(node, Sec):
        return Sec(simplify(node.inner))
    if isinstance(node, Csc):
        return Csc(simplify(node.inner))
    if isinstance(node, Cot):
        return Cot(simplify(node.inner))
    if isinstance(node, Arcsin):
        return Arcsin(simplify(node.inner))
    if isinstance(node, Arccos):
        return Arccos(simplify(node.inner))
    if isinstance(node, Arctan):
        return Arctan(simplify(node.inner))
    if isinstance(node, Abs):
        return Abs(simplify(node.inner))
    if isinstance(node, Sinh):
        return Sinh(simplify(node.inner))
    if isinstance(node, Cosh):
        return Cosh(simplify(node.inner))
    if isinstance(node, Tanh):
        return Tanh(simplify(node.inner))
    return node


def _try_eval_constant_node(node: Node) -> Optional[float]:
    """If node has no variables, evaluate and return its float value; else None."""
    if depends_on(node, None):
        return None
    try:
        val = eval_ast(node, {})
        if math.isfinite(val):
            return float(val)
    except Exception:
        return None
    return None


def _preprocess_expr_str(expr_str: str) -> str:
    s = (expr_str or "").strip()
    # Strip y = or f(x) = prefix
    s = re.sub(r'^(?:[a-zA-Z]\s*\(\s*[a-zA-Z]\s*\)|y)\s*=\s*', '', s)

    # Normalize Unicode operators & symbols
    s = (
        s.replace('²', '^2')
        .replace('³', '^3')
        .replace('×', '*')
        .replace('·', '*')
        .replace('÷', '/')
        .replace('−', '-')
        .replace('–', '-')
        .replace('π', 'pi')
    )

    # Convert function syntax without parentheses: sin x -> sin(x)
    for func in _KNOWN_FUNCTIONS:
        s = re.sub(rf'\b{func}\s+([a-zA-Z0-9_]+)', rf'{func}(\1)', s, flags=re.IGNORECASE)

    # Convert e^(...) or e^x -> exp(...)
    s = re.sub(r'\be\^\(([^()]+)\)', r'exp(\1)', s)
    s = re.sub(r'\be\^([+-]?[a-zA-Z0-9_]+)', r'exp(\1)', s)

    s = s.replace('^', '**')

    # Protect function names before implicit-multiplication rewriting
    protected = list(_KNOWN_FUNCTIONS) + ['pi']
    for idx, name in enumerate(protected):
        s = re.sub(rf'\b{name}\b', f'«FN{idx}»', s, flags=re.IGNORECASE)

    # Implicit multiplication:
    # 1. ) ( -> )*(
    s = re.sub(r'\)\s*\(', ')*(', s)
    # 2. ) var or ) num or ) «FN -> )*...
    s = re.sub(r'\)\s*([a-zA-Z0-9«])', r')*\1', s)
    # 3. digit followed by ( -> digit*(
    s = re.sub(r'(\d)\s*\(', r'\1*(', s)
    # 4. digit followed by letter or opening sentinel « (skip scientific notation like 1e-5 or 2e+3)
    s = re.sub(r'(\d)\s*(?!(?:[eE][+-]?\d))([a-zA-Z«])', r'\1*\2', s)
    # 5. single variable followed by ( or opening sentinel (e.g., x(x+1), x sin(x))
    s = re.sub(r'\b([a-zA-Z])\s*\(', r'\1*(', s)
    s = re.sub(r'\b([a-zA-Z])\s+(«FN\d+»)', r'\1*\2', s)
    # 6. single variable followed by another single variable with space: x y -> x*y
    s = re.sub(r'\b([a-zA-Z])\s+([a-zA-Z])\b', r'\1*\2', s)

    # Restore protected function/constant names
    for idx, name in enumerate(protected):
        s = s.replace(f'«FN{idx}»', name)

    return s.strip()


def parse_expr(expr_str: str) -> Node:
    """Parse a mathematical expression string into a math_models AST."""
    prepared = _preprocess_expr_str(expr_str)
    tree = ast.parse(prepared, mode='eval')

    def transform(node):
        if isinstance(node, ast.Expression):
            return transform(node.body)
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Pow) and isinstance(node.left, ast.Name) and node.left.id == 'e':
                return Exp(transform(node.right))
            left = transform(node.left)
            right = transform(node.right)
            if isinstance(node.op, ast.Add):
                return Add(left, right)
            if isinstance(node.op, ast.Sub):
                return Add(left, Mul(Const(-1.0), right))
            if isinstance(node.op, ast.Mult):
                return Mul(left, right)
            if isinstance(node.op, ast.Div):
                return Mul(left, Pow(right, -1))
            if isinstance(node.op, ast.Pow):
                const_exp = _try_eval_constant_node(right)
                if const_exp is not None:
                    return Pow(left, const_exp)
                # General variable exponent: a^u = exp(u * ln(a))
                return Exp(Mul(right, Ln(left)))
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return Const(float(node.value))
        if isinstance(node, ast.Name):
            low = node.id.lower()
            if low == 'pi':
                return Const(math.pi)
            if node.id == 'e':
                return Const(math.e)
            if re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_]*', node.id):
                return Var(node.id)
            raise ValueError(f"Unknown variable: {node.id}")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or len(node.args) != 1:
                raise ValueError("Only single-argument elementary functions are supported")
            func = node.func.id.lower()
            arg = transform(node.args[0])
            if func == 'sin':
                return Sin(arg)
            if func == 'cos':
                return Cos(arg)
            if func == 'tan':
                return Tan(arg)
            if func == 'sec':
                return Sec(arg)
            if func == 'csc':
                return Csc(arg)
            if func == 'cot':
                return Cot(arg)
            if func == 'exp':
                return Exp(arg)
            if func in ('ln', 'log'):
                return Ln(arg)
            if func in ('arcsin', 'asin'):
                return Arcsin(arg)
            if func in ('arccos', 'acos'):
                return Arccos(arg)
            if func in ('arctan', 'atan'):
                return Arctan(arg)
            if func == 'sqrt':
                return Pow(arg, 0.5)
            if func == 'abs':
                return Abs(arg)
            if func == 'sinh':
                return Sinh(arg)
            if func == 'cosh':
                return Cosh(arg)
            if func == 'tanh':
                return Tanh(arg)
            raise ValueError(f"Unsupported function: {func}")
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.UAdd):
                return transform(node.operand)
            if isinstance(node.op, ast.USub):
                inner = transform(node.operand)
                if isinstance(inner, Const):
                    return Const(-inner.value)
                return Mul(Const(-1.0), inner)
        raise ValueError(f"Unsupported node type: {type(node)}")

    return transform(tree)
