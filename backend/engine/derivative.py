from typing import List, Optional, Tuple
from math_models import (
    MathStep,
    Node,
    Const,
    Var,
    Add,
    Mul,
    Pow,
    Sin,
    Cos,
    Tan,
    Sec,
    Csc,
    Cot,
    Exp,
    Ln,
    Arcsin,
    Arccos,
    Arctan,
    Abs,
    Sinh,
    Cosh,
    Tanh,
    depends_on,
    to_string,
    to_latex,
    simplify,
)


def _apply_chain_if_needed(outer_deriv: Node, inner: Node, wrt: str, steps: List[MathStep], rule_label: str, original: Node) -> Tuple[Node, List[MathStep]]:
    """Multiply outer derivative by inner derivative (skipping trivial * 1 when inner is Var(wrt))."""
    if isinstance(inner, Var) and inner.name == wrt:
        simplified = simplify(outer_deriv)
        steps.append(MathStep(f"Differentiate {to_string(original)} using {rule_label}", to_latex(simplified), "equation", data=original))
        return simplified, steps

    inner_derive, inner_steps = derive(inner, wrt=wrt)
    steps.extend(inner_steps)
    res = Mul(outer_deriv, inner_derive)
    simplified = simplify(res)
    steps.append(MathStep(f"Deriving {to_string(original)} with {rule_label} and Chain Rule", to_latex(simplified), "equation", data=original))
    return simplified, steps


def derive(node: Node, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """
    Symbolically differentiate `node` with respect to variable `wrt`,
    returning `(simplified_derivative_node, math_steps)`.
    """
    steps: List[MathStep] = []

    if isinstance(node, Const):
        res = Const(0)
        steps.append(MathStep(f"The derivative of constant {to_string(node)} is 0", to_latex(res), "equation", data=node))
        return res, steps

    if isinstance(node, Var):
        if node.name == wrt:
            res = Const(1)
            steps.append(MathStep(f"The derivative of {node.name} with respect to {wrt} is 1", to_latex(res), "equation", data=node))
        else:
            res = Const(0)
            steps.append(MathStep(f"Treating {node.name} as constant with respect to {wrt}, its derivative is 0", to_latex(res), "equation", data=node))
        return res, steps

    if isinstance(node, Add):
        left_derive, left_steps = derive(node.left, wrt=wrt)
        right_derive, right_steps = derive(node.right, wrt=wrt)
        steps.extend(left_steps)
        steps.extend(right_steps)
        res = Add(left_derive, right_derive)
        simplified = simplify(res)
        steps.append(MathStep(f"Deriving {to_string(node)} with Sum Rule", to_latex(simplified), "equation", data=node))
        return simplified, steps

    if isinstance(node, Mul):
        left_has_var = depends_on(node.left, wrt)
        right_has_var = depends_on(node.right, wrt)

        # Constant Multiple Rule (avoids noisy (c)' = 0 product-rule steps)
        if not left_has_var and not right_has_var:
            res = Const(0)
            steps.append(MathStep(f"Constant expression {to_string(node)} has derivative 0", to_latex(res), "equation", data=node))
            return res, steps
        if not left_has_var:
            right_derive, right_steps = derive(node.right, wrt=wrt)
            steps.extend(right_steps)
            simplified = simplify(Mul(node.left, right_derive))
            steps.append(MathStep(f"Apply Constant Multiple Rule to {to_string(node)}", to_latex(simplified), "equation", data=node))
            return simplified, steps
        if not right_has_var:
            left_derive, left_steps = derive(node.left, wrt=wrt)
            steps.extend(left_steps)
            simplified = simplify(Mul(left_derive, node.right))
            steps.append(MathStep(f"Apply Constant Multiple Rule to {to_string(node)}", to_latex(simplified), "equation", data=node))
            return simplified, steps

        # Quotient Rule: u * v^(-1) -> (u'v - uv') / v^2
        if isinstance(node.right, Pow) and node.right.exp == -1 and depends_on(node.right.base, wrt):
            return quotient_rule(node, wrt=wrt)

        # General Product Rule
        return product_rule(node, wrt=wrt)

    if isinstance(node, Pow):
        return power_rule(node, wrt=wrt)

    if isinstance(node, (Sin, Cos, Tan, Sec, Csc, Cot, Exp, Ln, Arcsin, Arccos, Arctan, Abs, Sinh, Cosh, Tanh)):
        return chain_rule(node, wrt=wrt)

    raise TypeError(f"Unknown node type: {type(node)}")


def power_rule(node: Node, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """Differentiate u(x)^n using the Power Rule (and Chain Rule if u != x)."""
    if not isinstance(node, Pow):
        raise TypeError("power_rule requires a Pow node")

    steps: List[MathStep] = []
    if not depends_on(node.base, wrt):
        res = Const(0)
        steps.append(MathStep(f"Base of {to_string(node)} is constant with respect to {wrt}, derivative is 0", to_latex(res), "equation", data=node))
        return res, steps

    outer = Mul(Const(float(node.exp)), Pow(node.base, node.exp - 1))
    return _apply_chain_if_needed(outer, node.base, wrt, steps, "Power Rule", node)


def product_rule(node: Node, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """Differentiate u * v using the Product Rule: (u*v)' = u'v + uv'."""
    if not isinstance(node, Mul):
        raise TypeError("product_rule requires a Mul node")

    steps: List[MathStep] = []
    left_derive, left_steps = derive(node.left, wrt=wrt)
    right_derive, right_steps = derive(node.right, wrt=wrt)
    steps.extend(left_steps)
    steps.extend(right_steps)
    res = Add(Mul(left_derive, node.right), Mul(node.left, right_derive))
    simplified = simplify(res)
    steps.append(MathStep(f"Deriving {to_string(node)} with Product Rule", to_latex(simplified), "equation", data=node))
    return simplified, steps


def quotient_rule(node: Node, denominator: Optional[Node] = None, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """
    Differentiate u / v using the Quotient Rule: (u/v)' = (u'v - uv') / v^2.
    Accepts either `quotient_rule(Mul(u, Pow(v, -1)))` or `quotient_rule(u, v)`.
    """
    steps: List[MathStep] = []
    if denominator is not None:
        u, v = node, denominator
        orig = Mul(u, Pow(v, -1))
    elif isinstance(node, Mul) and isinstance(node.right, Pow) and node.right.exp == -1:
        u, v = node.left, node.right.base
        orig = node
    elif isinstance(node, Mul) and isinstance(node.left, Pow) and node.left.exp == -1:
        u, v = node.right, node.left.base
        orig = node
    else:
        raise TypeError("quotient_rule requires Mul(u, Pow(v, -1)) or explicit (numerator, denominator)")

    u_prime, u_steps = derive(u, wrt=wrt)
    v_prime, v_steps = derive(v, wrt=wrt)
    steps.extend(u_steps)
    steps.extend(v_steps)

    numerator = Add(Mul(u_prime, v), Mul(Const(-1.0), Mul(u, v_prime)))
    denom_sq = Pow(v, -2)
    res = Mul(numerator, denom_sq)
    simplified = simplify(res)
    steps.append(MathStep(f"Deriving {to_string(orig)} with Quotient Rule: (u'v - uv') / v^2", to_latex(simplified), "equation", data=orig))
    return simplified, steps


def chain_rule(node: Node, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """Differentiate elementary unary functions f(u) using the Chain Rule f'(u) * u'."""
    steps: List[MathStep] = []
    if isinstance(node, Sin):
        return _apply_chain_if_needed(Cos(node.inner), node.inner, wrt, steps, "Sine Rule", node)
    if isinstance(node, Cos):
        return _apply_chain_if_needed(Mul(Const(-1.0), Sin(node.inner)), node.inner, wrt, steps, "Cosine Rule", node)
    if isinstance(node, Tan):
        return _apply_chain_if_needed(Pow(Sec(node.inner), 2), node.inner, wrt, steps, "Tangent Rule", node)
    if isinstance(node, Sec):
        return _apply_chain_if_needed(Mul(Sec(node.inner), Tan(node.inner)), node.inner, wrt, steps, "Secant Rule", node)
    if isinstance(node, Csc):
        return _apply_chain_if_needed(Mul(Const(-1.0), Mul(Csc(node.inner), Cot(node.inner))), node.inner, wrt, steps, "Cosecant Rule", node)
    if isinstance(node, Cot):
        return _apply_chain_if_needed(Mul(Const(-1.0), Pow(Csc(node.inner), 2)), node.inner, wrt, steps, "Cotangent Rule", node)
    if isinstance(node, Exp):
        return _apply_chain_if_needed(Exp(node.inner), node.inner, wrt, steps, "Exponential Rule", node)
    if isinstance(node, Ln):
        return _apply_chain_if_needed(Pow(node.inner, -1), node.inner, wrt, steps, "Natural Logarithm Rule", node)
    if isinstance(node, Arcsin):
        # d/du arcsin(u) = (1 - u^2)^(-1/2)
        outer = Pow(Add(Const(1.0), Mul(Const(-1.0), Pow(node.inner, 2))), -0.5)
        return _apply_chain_if_needed(outer, node.inner, wrt, steps, "Arcsin Rule", node)
    if isinstance(node, Arccos):
        # d/du arccos(u) = -(1 - u^2)^(-1/2)
        outer = Mul(Const(-1.0), Pow(Add(Const(1.0), Mul(Const(-1.0), Pow(node.inner, 2))), -0.5))
        return _apply_chain_if_needed(outer, node.inner, wrt, steps, "Arccos Rule", node)
    if isinstance(node, Arctan):
        # d/du arctan(u) = (1 + u^2)^(-1)
        outer = Pow(Add(Const(1.0), Pow(node.inner, 2)), -1)
        return _apply_chain_if_needed(outer, node.inner, wrt, steps, "Arctan Rule", node)
    if isinstance(node, Sinh):
        return _apply_chain_if_needed(Cosh(node.inner), node.inner, wrt, steps, "Hyperbolic Sine Rule", node)
    if isinstance(node, Cosh):
        return _apply_chain_if_needed(Sinh(node.inner), node.inner, wrt, steps, "Hyperbolic Cosine Rule", node)
    if isinstance(node, Tanh):
        # d/du tanh(u) = 1 / cosh^2(u)
        return _apply_chain_if_needed(Pow(Cosh(node.inner), -2), node.inner, wrt, steps, "Hyperbolic Tangent Rule", node)
    if isinstance(node, Abs):
        # d/du |u| = u / |u|
        return _apply_chain_if_needed(Mul(node.inner, Pow(Abs(node.inner), -1)), node.inner, wrt, steps, "Absolute Value Rule", node)
    raise TypeError(f"chain_rule does not support node type: {type(node)}")


def nth_derivative(node: Node, order: int = 2, wrt: str = 'x') -> Tuple[Node, List[MathStep]]:
    """Compute the n-th symbolic derivative with respect to `wrt`."""
    if order < 0:
        raise ValueError("Derivative order must be non-negative")
    if order == 0:
        return simplify(node), [MathStep("0-th derivative is the original expression", to_latex(node), "equation", data=node)]

    current = simplify(node)
    all_steps: List[MathStep] = []
    for k in range(1, order + 1):
        current, step_list = derive(current, wrt=wrt)
        all_steps.extend(step_list)
        if order > 1:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(k, "th")
            all_steps.append(
                MathStep(
                    f"Completed {k}{suffix} derivative with respect to {wrt}",
                    rf"f^{{({k})}}({wrt}) = {to_latex(current)}",
                    "equation",
                    data=current,
                )
            )
        if isinstance(current, Const) and current.value == 0:
            if k < order:
                all_steps.append(
                    MathStep(
                        f"Derivative reached 0 at order {k}; all higher derivatives up to order {order} are 0",
                        rf"f^{{({order})}}({wrt}) = 0",
                        "equation",
                        data=current,
                    )
                )
            break
    return current, all_steps


if __name__ == "__main__":
    expr = Add(
        Add(Pow(Var(), 2), Mul(Const(3), Var())),
        Sin(Var()),
    )
    solution, steps = derive(expr)
    print("Steps:")
    for step in steps:
        print(f"- {step.description}: {step.latex}")
    print("\nResult:")
    print(to_string(solution))
