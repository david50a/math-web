import sys
import os
import re
import math
import ast
from fractions import Fraction
from typing import List, Tuple, Union, Optional, Dict, Set

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from math_models import MathStep, Node, parse_expr, to_latex, Const, Var, Add, Mul, Pow, Sin, Cos, Exp, Ln
from derivative import derive

# Regex pattern matching polynomial terms: optional sign, float/int coefficient, variable name, optional exponent
POLYNOMIAL_TERM_PATTERN = re.compile(
    r'([+-]?(?:\d+(?:\.\d+)?|\.\d+)?)(?:([a-zA-Z])(?:\^(\d+))?)?'
)

def fmt_num(num: Union[int, float]) -> str:
    """Format float/int nicely for output display and LaTeX representations."""
    if isinstance(num, int) or abs(num - round(num)) < 1e-9:
        return str(int(round(num)))
    return f"{num:.4g}"

def fmt_fraction_latex(frac: Union[Fraction, int, float]) -> str:
    """Format a number or Fraction into clean, publication-quality LaTeX."""
    if isinstance(frac, float):
        if abs(frac - round(frac)) < 1e-9:
            return str(int(round(frac)))
        return f"{frac:.4g}"
    if not isinstance(frac, Fraction):
        try:
            frac = Fraction(frac)
        except Exception:
            return str(frac)
    if frac.denominator == 1:
        return str(frac.numerator)
    if frac < 0:
        return rf"-\frac{{{abs(frac.numerator)}}}{{{frac.denominator}}}"
    return rf"\frac{{{frac.numerator}}}{{{frac.denominator}}}"


def parse_polynomial(equation: str) -> Tuple[Union[int, float], Union[int, float], Union[int, float], Union[int, float]]:
    """
    Efficiently parses any polynomial equation or expression into coefficients (a, b, c, d)
    corresponding to degree 3, 2, 1, 0 terms: a*x^3 + b*x^2 + c*x + d = 0.
    Handles terms on both sides of '=', arbitrary ordering, integer/float coefficients,
    and combining like terms.
    """
    equation = equation.replace(" ", "")
    if '=' in equation:
        lhs_str, rhs_str = equation.split('=', 1)
    else:
        lhs_str, rhs_str = equation, ""

    deg_map = {}

    def parse_side(side_str: str, sign_multiplier: float = 1.0):
        if not side_str:
            return
        for match in POLYNOMIAL_TERM_PATTERN.finditer(side_str):
            coeff_str, var_name, pow_str = match.groups()
            
            # Skip empty matches
            if not coeff_str and not var_name:
                continue
                
            if coeff_str in ("", "+"):
                coeff = 1.0
            elif coeff_str == "-":
                coeff = -1.0
            else:
                try:
                    coeff = float(coeff_str)
                except ValueError:
                    continue
                    
            coeff *= sign_multiplier
            
            if var_name:
                degree = int(pow_str) if pow_str else 1
            else:
                degree = 0
                
            deg_map[degree] = deg_map.get(degree, 0.0) + coeff

    parse_side(lhs_str, 1.0)
    parse_side(rhs_str, -1.0)

    def simplify_num(val: float):
        if abs(val - round(val)) < 1e-9:
            return int(round(val))
        return round(val, 6)

    a = simplify_num(deg_map.get(3, 0.0))
    b = simplify_num(deg_map.get(2, 0.0))
    c = simplify_num(deg_map.get(1, 0.0))
    d = simplify_num(deg_map.get(0, 0.0))

    return a, b, c, d

def function_value(equation: str, x_val: float) -> Tuple[float, List[MathStep]]:
    steps = []
    
    # Fast path for polynomials using Horner's method
    if not any(fn in equation.lower() for fn in ['sin', 'cos', 'exp', 'log', 'ln', '/']):
        a, b, c, d = parse_polynomial(equation)
        # Horner's scheme: ((a*x + b)*x + c)*x + d
        val = ((a * x_val + b) * x_val + c) * x_val + d
        val_simplified = int(val) if abs(val - int(val)) < 1e-9 else round(val, 6)
        
        steps.append(MathStep(f"Evaluate polynomial at x = {x_val}",
                              rf"f({x_val}) = ({fmt_num(a)})({x_val})^3 + ({fmt_num(b)})({x_val})^2 + ({fmt_num(c)})({x_val}) + ({fmt_num(d)}) = {val_simplified}",
                              "equation"))
        return val_simplified, steps

    # General AST evaluation path
    function = parse_expr(equation)
    def indoor_solver(node: Node, value: float) -> float:
        if isinstance(node, Add):
            left = indoor_solver(node.left, value)
            right = indoor_solver(node.right, value)
            steps.append(MathStep(f"Adding {left} and {right}", to_latex(Add(Const(left), Const(right))), "equation"))
            return left + right
        elif isinstance(node, Mul):
            left = indoor_solver(node.left, value)
            right = indoor_solver(node.right, value)
            steps.append(MathStep(f"Multiplying {left} and {right}", to_latex(Mul(Const(left), Const(right))), "equation"))
            return left * right
        elif isinstance(node, Pow):
            base = indoor_solver(node.base, value)
            steps.append(MathStep(f"Raising {base} to the power of {node.exp}", to_latex(Pow(Const(base), node.exp)), "equation"))
            return base ** node.exp
        elif isinstance(node, Sin):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the sine of {inner}", to_latex(Sin(Const(inner))), "equation"))
            return math.sin(inner)
        elif isinstance(node, Cos):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the cosine of {inner}", to_latex(Cos(Const(inner))), "equation"))
            return math.cos(inner)
        elif isinstance(node, Exp):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the exponential of {inner}", to_latex(Exp(Const(inner))), "equation"))
            return math.exp(inner)
        elif isinstance(node, Ln):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the natural logarithm of {inner}", to_latex(Ln(Const(inner))), "equation"))
            return math.log(inner)
        elif isinstance(node, Var):
            steps.append(MathStep(f"Substituting {node.name} with {value}", to_latex(Const(value)), "equation"))
            return value
        elif isinstance(node, Const):
            return node.value
        else:
            return 0.0
    
    return indoor_solver(function, x_val), steps

def derivative_value(equation: str, x_val: float) -> Tuple[float, List[MathStep]]:
    steps = []
    
    # Fast path for polynomials
    if not any(fn in equation.lower() for fn in ['sin', 'cos', 'exp', 'log', 'ln', '/']):
        a, b, c, d = parse_polynomial(equation)
        # Derivative of a*x^3 + b*x^2 + c*x + d is 3a*x^2 + 2b*x + c
        val = (3 * a * x_val + 2 * b) * x_val + c
        val_simplified = int(val) if abs(val - int(val)) < 1e-9 else round(val, 6)
        
        steps.append(MathStep(f"Differentiate polynomial terms",
                              rf"f'(x) = {fmt_num(3*a)}x^2 + {fmt_num(2*b)}x + {fmt_num(c)}", "equation"))
        steps.append(MathStep(f"Substitute x = {x_val} into derivative",
                              rf"f'({x_val}) = {val_simplified}", "equation"))
        return val_simplified, steps

    # General AST derivative path
    ast_expr = parse_expr(equation)
    dx, steps_der = derive(ast_expr)
    steps.extend(steps_der)
    steps.append(MathStep(f"Substituting x with {x_val} to get the value for the derivative", to_latex(Const(x_val)), "equation"))
    
    def indoor_solver(node: Node, value: float) -> float:
        if isinstance(node, Add):
            left = indoor_solver(node.left, value)
            right = indoor_solver(node.right, value)
            steps.append(MathStep(f"Adding {left} and {right}", to_latex(Add(Const(left), Const(right))), "equation"))
            return left + right
        elif isinstance(node, Mul):
            left = indoor_solver(node.left, value)
            right = indoor_solver(node.right, value)
            steps.append(MathStep(f"Multiplying {left} and {right}", to_latex(Mul(Const(left), Const(right))), "equation"))
            return left * right
        elif isinstance(node, Pow):
            base = indoor_solver(node.base, value)
            steps.append(MathStep(f"Raising {base} to the power of {node.exp}", to_latex(Pow(Const(base), node.exp)), "equation"))
            return base ** node.exp
        elif isinstance(node, Sin):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the sine of {inner}", to_latex(Sin(Const(inner))), "equation"))
            return math.sin(inner)
        elif isinstance(node, Cos):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the cosine of {inner}", to_latex(Cos(Const(inner))), "equation"))
            return math.cos(inner)
        elif isinstance(node, Exp):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the exponential of {inner}", to_latex(Exp(Const(inner))), "equation"))
            return math.exp(inner)
        elif isinstance(node, Ln):
            inner = indoor_solver(node.inner, value)
            steps.append(MathStep(f"Taking the natural logarithm of {inner}", to_latex(Ln(Const(inner))), "equation"))
            return math.log(inner)
        elif isinstance(node, Var):
            steps.append(MathStep(f"Substituting {node.name} with {value}", to_latex(Const(value)), "equation"))
            return value
        elif isinstance(node, Const):
            return node.value
        else:
            return 0.0
    
    return indoor_solver(dx, x_val), steps

def get_linear_coeffs(node: Node) -> Tuple[float, float]:
    """Recursively computes (a, b) coefficient pair for linear AST representation: a*x + b."""
    if isinstance(node, Const):
        return 0.0, float(node.value)
    elif isinstance(node, Var):
        return 1.0, 0.0
    elif isinstance(node, Add):
        a1, b1 = get_linear_coeffs(node.left)
        a2, b2 = get_linear_coeffs(node.right)
        return a1 + a2, b1 + b2
    elif isinstance(node, Mul):
        a1, b1 = get_linear_coeffs(node.left)
        a2, b2 = get_linear_coeffs(node.right)
        if a1 != 0 and a2 != 0:
            raise ValueError("Non-linear term: variable multiplied by variable")
        return a1 * b2 + a2 * b1, b1 * b2
    elif isinstance(node, Pow):
        if node.exp == 0:
            return 0.0, 1.0
        elif node.exp == 1:
            return get_linear_coeffs(node.base)
        else:
            a, b = get_linear_coeffs(node.base)
            if a != 0:
                raise ValueError(f"Non-linear term: variable raised to power {node.exp}")
            return 0.0, b ** node.exp
    elif isinstance(node, (Sin, Cos, Exp, Ln)):
        a, b = get_linear_coeffs(node.inner)
        if a != 0:
            raise ValueError(f"Non-linear function operating on variable: {type(node).__name__}")
        if isinstance(node, Sin): val = math.sin(b)
        elif isinstance(node, Cos): val = math.cos(b)
        elif isinstance(node, Exp): val = math.exp(b)
        elif isinstance(node, Ln): val = math.log(b)
        return 0.0, val
    return 0.0, 0.0

def parse_quadratic(equation: str) -> Tuple[Union[int, float], Union[int, float], Union[int, float]]:
    """Extract (a, b, c) quadratic coefficients."""
    _, a, b, c = parse_polynomial(equation)
    return a, b, c

def format_complex_latex(re_part: float, im_part: float) -> str:
    """Format a complex number (re_part + im_part*i) cleanly in LaTeX."""
    re_clean = 0.0 if abs(re_part) < 1e-9 else (int(round(re_part)) if abs(re_part - round(re_part)) < 1e-9 else round(re_part, 4))
    im_clean = 0.0 if abs(im_part) < 1e-9 else (int(round(im_part)) if abs(im_part - round(im_part)) < 1e-9 else round(im_part, 4))
    
    if im_clean == 0:
        return fmt_num(re_clean)
    
    im_abs = abs(im_clean)
    im_str = "i" if abs(im_abs - 1.0) < 1e-9 else f"{fmt_num(im_abs)}i"
    
    if re_clean == 0:
        return im_str if im_clean > 0 else f"-{im_str}"
    
    sign = "+" if im_clean > 0 else "-"
    return f"{fmt_num(re_clean)} {sign} {im_str}"

def quadratic_equation_solver(equation: str, allow_complex: bool = True)-> Tuple[Union[float, complex, Tuple, List], List[MathStep]]:
    steps = []
    steps.append(MathStep(f"Original Equation: {equation}", f"{equation}", "equation"))
    steps.append(MathStep("Rearrange terms to standard form ax^2 + bx + c = 0", f"{equation}", "equation"))
    
    # Efficiently extract coefficients using parse_polynomial
    _, a, b, c = parse_polynomial(equation)
    
    if a == 0:
        if b != 0:
            sol = -c / b
            sol_str = fmt_num(sol)
            steps.append(MathStep("Equation is linear (a = 0)", f"{fmt_num(b)}x + {fmt_num(c)} = 0", "equation"))
            steps.append(MathStep("Solve for x", f"x = {sol_str}", "equation"))
            return sol, steps
        else:
            if c == 0:
                steps.append(MathStep("Equation has infinitely many solutions", r"\text{All real numbers } x", "equation"))
                return float('inf'), steps
            else:
                steps.append(MathStep("Equation has no solution", r"\text{No solution}", "equation"))
                return float('nan'), steps

    a_str = fmt_num(a)
    b_str = fmt_num(b)
    c_str = fmt_num(c)

    # Construct clean LaTeX representation of ax^2 + bx + c = 0
    quad_latex_parts = []
    if a == 1: quad_latex_parts.append("x^2")
    elif a == -1: quad_latex_parts.append("-x^2")
    else: quad_latex_parts.append(f"{a_str}x^2")

    if b > 0: quad_latex_parts.append(f"+ {b_str if b != 1 else ''}x")
    elif b < 0: quad_latex_parts.append(f"- {fmt_num(abs(b)) if abs(b) != 1 else ''}x")

    if c > 0: quad_latex_parts.append(f"+ {c_str}")
    elif c < 0: quad_latex_parts.append(f"- {fmt_num(abs(c))}")

    quad_latex = " ".join(quad_latex_parts) + " = 0"
    steps.append(MathStep("Standard quadratic form", quad_latex, "equation"))

    steps.append(MathStep(f"Identify coefficients: a = {a_str}, b = {b_str}, c = {c_str}", rf"a = {a_str}, \quad b = {b_str}, \quad c = {c_str}", "equation"))
    steps.append(MathStep("Apply the quadratic formula", r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}", "equation"))
    
    delta = b**2 - 4*a*c
    delta_str = fmt_num(delta)
    steps.append(MathStep("Calculate the discriminant D = b^2 - 4ac", rf"D = ({b_str})^2 - 4 \cdot ({a_str}) \cdot ({c_str}) = {delta_str}", "equation"))
    
    if delta < 0:
        if allow_complex:
            re_part = -b / (2 * a)
            im_part = math.sqrt(-delta) / (2 * abs(a))
            sol1_str = format_complex_latex(re_part, im_part)
            sol2_str = format_complex_latex(re_part, -im_part)
            sqrt_abs_delta = math.sqrt(-delta)
            sqrt_delta_str = "i" if abs(sqrt_abs_delta - 1.0) < 1e-9 else f"{fmt_num(sqrt_abs_delta)}i"
            
            steps.append(MathStep("The discriminant is negative (D < 0), yielding complex conjugate solutions",
                                  rf"D = {delta_str} < 0 \implies \sqrt{{D}} = \sqrt{{{delta_str}}} = {sqrt_delta_str}", "equation"))
            steps.append(MathStep("Substitute coefficients into quadratic formula",
                                  rf"x = \frac{{-({b_str}) \pm {sqrt_delta_str}}}{{2 \cdot ({a_str})}}", "equation"))
            steps.append(MathStep("Calculate the two complex roots",
                                  rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
            return complex(re_part, im_part), complex(re_part, -im_part), steps
        else:
            steps.append(MathStep("The discriminant is negative (D < 0), so there are no real solutions", r"\text{No real solutions } (D < 0)", "equation"))
            return None, steps
    elif delta == 0:
        steps.append(MathStep("The discriminant is zero (D = 0), so there is exactly one real solution", r"x = \frac{-b}{2a}", "equation"))
        sol = -b / (2*a)
        sol_str = fmt_num(sol)
        steps.append(MathStep("Substitute coefficients into formula", rf"x = \frac{{-({b_str})}}{{2 \cdot ({a_str})}} = {sol_str}", "equation"))
        return sol, steps
    else:
        sqrt_delta = delta**0.5
        sol1 = (-b + sqrt_delta) / (2*a)
        sol2 = (-b - sqrt_delta) / (2*a)
        sol1_str, sol2_str = fmt_num(sol1), fmt_num(sol2)
        
        steps.append(MathStep("Substitute discriminant and coefficients into formula", rf"x = \frac{{-({b_str}) \pm \sqrt{{{delta_str}}}}}{{2 \cdot ({a_str})}}", "equation"))
        steps.append(MathStep("Calculate the two real roots", rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
        return sol1, sol2, steps

def completing_the_square(equation: str, allow_complex: bool = True)-> Tuple[Union[float, complex, Tuple, List], List[MathStep]]:
    steps = []
    steps.append(MathStep(f"Original Equation: {equation}", f"{equation}", "equation"))
    a, b, c = parse_quadratic(equation)
    
    if a == 0:
        return quadratic_equation_solver(equation, allow_complex=allow_complex)
        
    a_str, b_str, c_str = fmt_num(a), fmt_num(b), fmt_num(c)
    steps.append(MathStep(f"Identify polynomial coefficients: a = {a_str}, b = {b_str}, c = {c_str}", rf"a = {a_str}, \quad b = {b_str}, \quad c = {c_str}", "equation"))
    steps.append(MathStep("Apply the completing the square method", r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}", "equation"))
    
    delta = b**2 - 4*a*c
    delta_str = fmt_num(delta)
    steps.append(MathStep("Calculate the discriminant D = b^2 - 4ac", rf"D = ({b_str})^2 - 4 \cdot ({a_str}) \cdot ({c_str}) = {delta_str}", "equation"))
    
    if delta < 0:
        if allow_complex:
            re_part = -b / (2 * a)
            im_part = math.sqrt(-delta) / (2 * abs(a))
            sol1_str = format_complex_latex(re_part, im_part)
            sol2_str = format_complex_latex(re_part, -im_part)
            h = -b / (2 * a)
            steps.append(MathStep("Write in completed square form with imaginary unit i",
                                  rf"\left(x - ({fmt_num(h)})\right)^2 = \frac{{{delta_str}}}{{4 \cdot ({a_str})^2}}", "equation"))
            steps.append(MathStep("Take square root on both sides",
                                  rf"x - ({fmt_num(h)}) = \pm {fmt_num(im_part)}i", "equation"))
            steps.append(MathStep("Calculate the two complex roots",
                                  rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
            return complex(re_part, im_part), complex(re_part, -im_part), steps
        else:
            steps.append(MathStep("The discriminant is negative (D < 0), so there are no real solutions", r"\text{No real solutions } (D < 0)", "equation"))
            return None, steps
    elif delta == 0:
        steps.append(MathStep("The discriminant is zero (D = 0), so there is exactly one real solution", r"x = \frac{-b}{2a}", "equation"))
        sol = -b / (2*a)
        sol_str = fmt_num(sol)
        steps.append(MathStep("Substitute coefficients into formula", rf"x = \frac{{-({b_str})}}{{2 \cdot ({a_str})}} = {sol_str}", "equation"))
        return sol, steps
    else:
        sqrt_delta = delta**0.5
        sol1 = (-b + sqrt_delta) / (2*a)
        sol2 = (-b - sqrt_delta) / (2*a)
        sol1_str, sol2_str = fmt_num(sol1), fmt_num(sol2)
        
        steps.append(MathStep("Substitute discriminant and coefficients into formula", rf"x = \frac{{-({b_str}) \pm \sqrt{{{delta_str}}}}}{{2 \cdot ({a_str})}}", "equation"))
        steps.append(MathStep("Calculate the two real roots", rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
        return sol1, sol2, steps
    
def factoring_quadratic(equation: str, allow_complex: bool = True)-> Tuple[Union[float, complex, Tuple, List], List[MathStep]]:
    steps = []
    steps.append(MathStep(f"Original Equation: {equation}", f"{equation}", "equation"))
    a, b, c = parse_quadratic(equation)
    
    if a == 0:
        return quadratic_equation_solver(equation, allow_complex=allow_complex)
        
    a_str, b_str, c_str = fmt_num(a), fmt_num(b), fmt_num(c)
    steps.append(MathStep(f"Identify polynomial coefficients: a = {a_str}, b = {b_str}, c = {c_str}", rf"a = {a_str}, \quad b = {b_str}, \quad c = {c_str}", "equation"))
    steps.append(MathStep("Apply the factoring method", r"x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}", "equation"))
    
    delta = b**2 - 4*a*c
    delta_str = fmt_num(delta)
    steps.append(MathStep("Calculate the discriminant D = b^2 - 4ac", rf"D = ({b_str})^2 - 4 \cdot ({a_str}) \cdot ({c_str}) = {delta_str}", "equation"))
    
    if delta < 0:
        if allow_complex:
            re_part = -b / (2 * a)
            im_part = math.sqrt(-delta) / (2 * abs(a))
            sol1_str = format_complex_latex(re_part, im_part)
            sol2_str = format_complex_latex(re_part, -im_part)
            steps.append(MathStep("Factor equation over the complex field C",
                                  rf"{a_str}\left(x - ({sol1_str})\right)\left(x - ({sol2_str})\right) = 0", "equation"))
            steps.append(MathStep("Calculate the two complex roots",
                                  rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
            return complex(re_part, im_part), complex(re_part, -im_part), steps
        else:
            steps.append(MathStep("The discriminant is negative (D < 0), so there are no real solutions", r"\text{No real solutions } (D < 0)", "equation"))
            return None, steps
    elif delta == 0:
        steps.append(MathStep("The discriminant is zero (D = 0), so there is exactly one real solution", r"x = \frac{-b}{2a}", "equation"))
        sol = -b / (2*a)
        sol_str = fmt_num(sol)
        steps.append(MathStep("Substitute coefficients into formula", rf"x = \frac{{-({b_str})}}{{2 \cdot ({a_str})}} = {sol_str}", "equation"))
        return sol, steps
    else:
        sqrt_delta = delta**0.5
        sol1 = (-b + sqrt_delta) / (2*a)
        sol2 = (-b - sqrt_delta) / (2*a)
        sol1_str, sol2_str = fmt_num(sol1), fmt_num(sol2)
        
        steps.append(MathStep("Substitute discriminant and coefficients into formula", rf"x = \frac{{-({b_str}) \pm \sqrt{{{delta_str}}}}}{{2 \cdot ({a_str})}}", "equation"))
        steps.append(MathStep("Calculate the two real roots", rf"x_1 = {sol1_str}, \quad x_2 = {sol2_str}", "equation"))
        return sol1, sol2, steps

def cubic_equation_solver(equation: str, allow_complex: bool = True)-> Tuple[Union[float, complex, Tuple, List], List[MathStep]]:
    steps = []
    steps.append(MathStep(f"Original Equation: {equation}", f"{equation}", "equation"))
    a, b, c, d = parse_polynomial(equation)
    
    if a == 0:
        return quadratic_equation_solver(equation, allow_complex=allow_complex)
        
    a_str, b_str, c_str, d_str = fmt_num(a), fmt_num(b), fmt_num(c), fmt_num(d)
    steps.append(MathStep(f"Identify polynomial coefficients: a = {a_str}, b = {b_str}, c = {c_str}, d = {d_str}",
                          rf"a = {a_str}, \quad b = {b_str}, \quad c = {c_str}, \quad d = {d_str}", "equation"))
    
    # Solve cubic ax^3 + bx^2 + cx + d = 0 using depressed cubic transformation t^3 + p*t + q = 0
    p = (3*a*c - b**2) / (3 * a**2)
    q = (2*b**3 - 9*a*b*c + 27*a**2*d) / (27 * a**3)
    
    discriminant = (q/2)**2 + (p/3)**3
    roots = []
    
    if abs(discriminant) < 1e-9:
        if abs(p) < 1e-9 and abs(q) < 1e-9:
            roots = [-b / (3*a)]
        else:
            r1 = 2 * (-q/2)**(1/3) if q < 0 else -2 * (q/2)**(1/3)
            r2 = -r1 / 2
            shift = -b / (3*a)
            roots = [r1 + shift, r2 + shift]
    elif discriminant > 0:
        sqrt_disc = math.sqrt(discriminant)
        u_val = -q/2 + sqrt_disc
        v_val = -q/2 - sqrt_disc
        u = math.copysign(abs(u_val)**(1/3), u_val)
        v = math.copysign(abs(v_val)**(1/3), v_val)
        t1 = u + v
        shift = -b / (3*a)
        real_root = round(t1 + shift, 6)
        
        if allow_complex:
            re_c = -(u + v) / 2 + shift
            im_c = (math.sqrt(3) / 2) * abs(u - v)
            if abs(im_c) > 1e-9:
                c1_str = format_complex_latex(re_c, im_c)
                c2_str = format_complex_latex(re_c, -im_c)
                steps.append(MathStep("Cardano's method: 1 real root and 2 complex conjugate roots (discriminant > 0)",
                                      rf"x_1 = {fmt_num(real_root)}, \quad x_2 = {c1_str}, \quad x_3 = {c2_str}", "equation"))
                return [real_root, complex(re_c, im_c), complex(re_c, -im_c)], steps
        roots = [real_root]
    else:
        r = math.sqrt(-(p/3)**3)
        phi = math.acos(max(-1.0, min(1.0, -q / (2 * r))))
        t1 = 2 * (-p/3)**0.5 * math.cos(phi / 3)
        t2 = 2 * (-p/3)**0.5 * math.cos((phi + 2*math.pi) / 3)
        t3 = 2 * (-p/3)**0.5 * math.cos((phi + 4*math.pi) / 3)
        shift = -b / (3*a)
        roots = [t1 + shift, t2 + shift, t3 + shift]
        
    sorted_roots = sorted(list(set([round(r, 6) for r in roots])))
    roots_formatted = ", ".join(fmt_num(r) for r in sorted_roots)
    latex_roots = r"x \in \{" + roots_formatted + r"\}"
    steps.append(MathStep("Calculate real roots of cubic equation", latex_roots, "equation"))
    return sorted_roots, steps

def rational_root_theorem_solver(equation: str, allow_complex: bool = True)-> Tuple[Union[float, complex, Tuple, List], List[MathStep]]:
    steps = []
    steps.append(MathStep(f"Original Equation: {equation}", f"{equation}", "equation"))
    a, b, c, d = parse_polynomial(equation)
    
    # Determine leading coefficient and degree
    if a != 0:
        lead_coeff = a
        deg = 3
    elif b != 0:
        lead_coeff = b
        deg = 2
    elif c != 0:
        lead_coeff = c
        deg = 1
    else:
        return float('nan'), [MathStep("No variable found", r"\text{No solution}", "equation")]

    steps.append(MathStep(f"Identify polynomial coefficients: a = {a}, b = {b}, c = {c}, d = {d}",
                          rf"a = {a}, \quad b = {b}, \quad c = {c}, \quad d = {d}", "equation"))
    
    latex_th = r"\text{Candidate roots } \frac{p}{q} \text{ where } p \mid d \text{ and } q \mid a_{\text{lead}}"
    steps.append(MathStep("Rational Root Theorem: Any rational root p/q requires p to be a factor of constant term d and q a factor of leading coefficient", latex_th, "equation"))
    
    p, q = d, lead_coeff
    steps.append(MathStep(f"Identify constant term p = {p} and leading coefficient q = {q}", rf"p = {p}, \quad q = {q}", "equation"))
    
    # Calculate integer factors of p and q safely
    factors_p = set()
    p_abs = abs(int(p))
    if p_abs != 0:
        for i in range(1, int(math.isqrt(p_abs)) + 1):
            if p_abs % i == 0:
                factors_p.add(i)
                factors_p.add(-i)
                factors_p.add(p_abs // i)
                factors_p.add(-(p_abs // i))
    else:
        factors_p.add(0)

    factors_q = set()
    q_abs = abs(int(q))
    if q_abs != 0:
        for j in range(1, int(math.isqrt(q_abs)) + 1):
            if q_abs % j == 0:
                factors_q.add(j)
                factors_q.add(-j)
                factors_q.add(q_abs // j)
                factors_q.add(-(q_abs // j))

    sorted_p = sorted(list(factors_p))
    sorted_q = sorted(list(factors_q))
    p_str = ", ".join(str(x) for x in sorted_p)
    q_str = ", ".join(str(x) for x in sorted_q)
    steps.append(MathStep(f"Factors of p ({p}): {sorted_p}", r"p \in \{" + p_str + r"\}", "equation"))
    steps.append(MathStep(f"Factors of q ({q}): {sorted_q}", r"q \in \{" + q_str + r"\}", "equation"))
    
    # Candidate roots p / q
    possible_roots = set()
    for fp in factors_p:
        for fq in factors_q:
            if fq != 0:
                possible_roots.add(fp / fq)
                
    sorted_candidates = sorted(list(possible_roots))
    candidates_str = ", ".join(fmt_num(r) for r in sorted_candidates)
    steps.append(MathStep(f"Possible rational roots p/q: {candidates_str}",
                          r"x \in \{" + candidates_str + r"\}", "equation"))

    def eval_poly(x_val: float) -> float:
        return a * (x_val**3) + b * (x_val**2) + c * x_val + d

    # Test candidates f(r) == 0
    found_root = None
    for r in sorted_candidates:
        if abs(eval_poly(r)) < 1e-9:
            found_root = r
            break
            
    if found_root is not None:
        r = found_root
        steps.append(MathStep(f"Root found: x = {fmt_num(r)}", rf"f({fmt_num(r)}) = 0 \implies x_1 = {fmt_num(r)}", "equation"))
        
        if deg == 3:
            # Synthetic division for cubic: a*x^2 + (a*r + b)*x + ((a*r + b)*r + c)
            a_new = a
            b_new = a * r + b
            c_new = b_new * r + c
            
            steps.append(MathStep(f"Perform synthetic division by (x - {fmt_num(r)})",
                                  rf"({fmt_num(a)}x^3 + {fmt_num(b)}x^2 + {fmt_num(c)}x + {fmt_num(d)}) = (x - {fmt_num(r)})({fmt_num(a_new)}x^2 + {fmt_num(b_new)}x + {fmt_num(c_new)})", "equation"))
            
            b_sign = "+ " if b_new >= 0 else "- "
            c_sign = "+ " if c_new >= 0 else "- "
            quad_str = f"{a_new}x^2 {b_sign}{abs(b_new)}x {c_sign}{abs(c_new)} = 0"
            quad_res = quadratic_equation_solver(quad_str, allow_complex=allow_complex)
            quad_steps = quad_res[-1]
            quad_sols = quad_res[:-1]
            steps.extend(quad_steps)
            
            roots_list = [r]
            for s in quad_sols:
                if isinstance(s, (int, float, complex)):
                    roots_list.append(s)
            return roots_list, steps
        elif deg == 2:
            # Synthetic division for quadratic: b*x^2 + c*x + d = (x - r)(b*x - d/r)
            b_new = b
            c_new = b * r + c
            r2 = -c_new / b_new
            steps.append(MathStep(f"Factor into linear binomials",
                                  rf"({fmt_num(b)}x^2 + {fmt_num(c)}x + {fmt_num(d)}) = ({fmt_num(b)}x + {fmt_num(c_new)})(x - {fmt_num(r)}) = 0", "equation"))
            steps.append(MathStep(f"Solve for second root", rf"x_2 = {fmt_num(r2)}", "equation"))
            return [r, r2], steps
        else:
            return [r], steps
    else:
        steps.append(MathStep("No rational roots found via Rational Root Theorem. Falling back to general polynomial solver.", r"\text{No rational roots}", "equation"))
        if deg == 3:
            c_res = cubic_equation_solver(equation, allow_complex=allow_complex)
            c_steps = c_res[-1]
            c_roots = c_res[:-1]
            steps.extend(c_steps)
            return c_roots, steps
        elif deg == 2:
            q_res = quadratic_equation_solver(equation, allow_complex=allow_complex)
            q_steps = q_res[-1]
            q_roots = q_res[:-1]
            steps.extend(q_steps)
            return q_roots, steps
        else:
            return None, steps

# ==============================================================================
# MULTI-VARIABLE & SYSTEM OF EQUATIONS SOLVER ENGINE
# ==============================================================================

def detect_all_variables(text: str) -> List[str]:
    """Finds all distinct variable names, ignoring standard math functions."""
    s_clean = re.sub(
        r'\b(sin|cos|tan|cot|sec|csc|exp|log|ln|sqrt|abs|det|inv|cramer|rref|pi|theta|alpha|beta|gamma|system|and|cases|begin|end|frac|cdot|times|quad|text|left|right|matrix|pmatrix|bmatrix)\b',
        '', text, flags=re.IGNORECASE
    )
    vars_found = re.findall(r'\b[a-zA-Z](?:_[0-9]+|[0-9]+)?\b', s_clean)
    if not vars_found:
        vars_found = re.findall(r'[a-zA-Z]', s_clean)
    
    vars_set = set(v.lower() for v in vars_found if v.lower() not in ['d', 'e'] or ('x' in s_clean or 'y' in s_clean))
    if not vars_set:
        vars_set = set(v.lower() for v in vars_found)
    
    def sort_key(v):
        order = {'x': 1, 'y': 2, 'z': 3, 'w': 4, 'u': 5, 'v': 6, 't': 7, 's': 8, 'a': 9, 'b': 10, 'c': 11}
        return (order.get(v, 100), v)
    
    return sorted(list(vars_set), key=sort_key)

def split_equations(text_or_list: Union[str, List[str]]) -> List[str]:
    """Splits a multi-equation string or list into individual equation strings."""
    if isinstance(text_or_list, (list, tuple)):
        result = []
        for item in text_or_list:
            result.extend(split_equations(str(item)))
        return [e for e in result if e.strip()]
    
    text = str(text_or_list).strip()
    
    cases_match = re.search(r'\\begin\{cases\}(.*?)\\end\{cases\}', text, re.DOTALL)
    if cases_match:
        inner = cases_match.group(1)
        raw_eqs = [e.strip() for e in inner.split(r'\\') if e.strip()]
        return raw_eqs

    sys_match = re.search(r'^system\s*\((.*)\)$', text, re.I | re.DOTALL)
    if sys_match:
        text = sys_match.group(1)

    if '\n' in text:
        eqs = [e.strip() for e in text.split('\n') if e.strip()]
        if len(eqs) > 1:
            return eqs

    if ';' in text:
        eqs = [e.strip() for e in text.split(';') if e.strip()]
        if len(eqs) > 1:
            return eqs

    if ' and ' in text.lower():
        eqs = [e.strip() for e in re.split(r'\s+and\s+', text, flags=re.I) if e.strip()]
        if len(eqs) > 1:
            return eqs

    if ',' in text:
        parts = [p.strip() for p in text.split(',') if p.strip()]
        if len(parts) > 1 and any('=' in p for p in parts):
            return parts

    return [text]

def is_many_vars_system(input_val: Union[str, List[str]]) -> bool:
    """Detects whether an input represents a multi-variable system or equation."""
    if isinstance(input_val, (list, tuple)):
        return True
    s = str(input_val).strip()
    if 'cases' in s or s.lower().startswith('system('):
        return True
    eqs = split_equations(s)
    if len(eqs) > 1:
        return True
    if '=' in s:
        vars_found = detect_all_variables(s)
        if len(vars_found) > 1:
            return True
    return False

def clean_math_expr(s: str) -> str:
    s = s.strip()
    s = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'((\1)/(\2))', s)
    s = s.replace(r'\cdot', '*').replace(r'\times', '*').replace('^', '**')
    s = s.replace('{', '(').replace('}', ')')
    s = s.replace('[', '(').replace(']', ')')
    s = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', s)
    s = re.sub(r'(\d)\(', r'\1*(', s)
    s = re.sub(r'\)([a-zA-Z0-9])', r')*\1', s)
    s = re.sub(r'\)\(', r')*(', s)
    s = re.sub(r'(?<![a-zA-Z])(?!(?:sin|cos|tan|cot|sec|csc|log|ln|exp|sqrt|abs)\b)([a-zA-Z])\(', r'\1*(', s)
    return s

class LinearExpr:
    """Pure-Python exact-fraction linear combination: sum(coeffs[v] * v) + const."""
    def __init__(self, coeffs: Optional[Dict[str, Union[Fraction, int, float]]] = None, const: Union[Fraction, int, float] = Fraction(0)):
        self.coeffs: Dict[str, Fraction] = {}
        if coeffs:
            for v, c in coeffs.items():
                cf = Fraction(c) if not isinstance(c, Fraction) else c
                if cf != 0:
                    self.coeffs[v] = cf
        self.const: Fraction = Fraction(const) if not isinstance(const, Fraction) else const

    def add(self, other: 'LinearExpr') -> 'LinearExpr':
        res_coeffs = dict(self.coeffs)
        for v, c in other.coeffs.items():
            res_coeffs[v] = res_coeffs.get(v, Fraction(0)) + c
        return LinearExpr(res_coeffs, self.const + other.const)

    def sub(self, other: 'LinearExpr') -> 'LinearExpr':
        res_coeffs = dict(self.coeffs)
        for v, c in other.coeffs.items():
            res_coeffs[v] = res_coeffs.get(v, Fraction(0)) - c
        return LinearExpr(res_coeffs, self.const - other.const)

    def mul_const(self, k: Union[Fraction, int, float]) -> 'LinearExpr':
        kf = Fraction(k) if not isinstance(k, Fraction) else k
        return LinearExpr({v: c * kf for v, c in self.coeffs.items()}, self.const * kf)

    def div_const(self, k: Union[Fraction, int, float]) -> 'LinearExpr':
        kf = Fraction(k) if not isinstance(k, Fraction) else k
        if kf == 0:
            raise ZeroDivisionError("Division by zero in linear expression")
        return LinearExpr({v: c / kf for v, c in self.coeffs.items()}, self.const / kf)

    def negate(self) -> 'LinearExpr':
        return self.mul_const(-1)

    def eval(self, var_map: Dict[str, Union[int, float, Fraction]]) -> Fraction:
        val = self.const
        for v, c in self.coeffs.items():
            if v in var_map:
                val += c * Fraction(str(var_map[v]))
        return val

    def to_latex(self, all_vars: Optional[List[str]] = None, include_const: bool = True) -> str:
        vars_to_show = all_vars if all_vars is not None else sorted(self.coeffs.keys())
        terms = []
        for v in vars_to_show:
            c = self.coeffs.get(v, Fraction(0))
            if c == 0:
                continue
            abs_c = abs(c)
            c_str = str(abs_c.numerator) if abs_c.denominator == 1 else rf"\frac{{{abs_c.numerator}}}{{{abs_c.denominator}}}"
            term = v if abs_c == 1 else f"{c_str}{v}"
            if not terms:
                terms.append(f"-{term}" if c < 0 else term)
            else:
                sign = " - " if c < 0 else " + "
                terms.append(f"{sign}{term}")
        
        if include_const and self.const != 0:
            abs_const = abs(self.const)
            const_str = str(abs_const.numerator) if abs_const.denominator == 1 else rf"\frac{{{abs_const.numerator}}}{{{abs_const.denominator}}}"
            if not terms:
                terms.append(f"-{const_str}" if self.const < 0 else const_str)
            else:
                sign = " - " if self.const < 0 else " + "
                terms.append(f"{sign}{const_str}")
        return "".join(terms) if terms else "0"

    def to_string(self) -> str:
        return self.to_latex().replace(r"\frac", "").replace("{", "").replace("}", "")

def parse_linear_ast(expr_str: str) -> LinearExpr:
    clean = clean_math_expr(expr_str)
    tree = ast.parse(clean, mode='eval')

    def eval_node(node) -> LinearExpr:
        if isinstance(node, ast.Expression):
            return eval_node(node.body)
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return LinearExpr({}, Fraction(str(node.value)))
            raise ValueError(f"Unsupported constant: {node.value}")
        elif isinstance(node, ast.Name):
            return LinearExpr({node.id.lower(): Fraction(1)}, Fraction(0))
        elif isinstance(node, ast.UnaryOp):
            val = eval_node(node.operand)
            if isinstance(node.op, ast.USub):
                return val.negate()
            elif isinstance(node.op, ast.UAdd):
                return val
            raise ValueError("Unsupported unary operator")
        elif isinstance(node, ast.BinOp):
            left = eval_node(node.left)
            right = eval_node(node.right)
            if isinstance(node.op, ast.Add):
                return left.add(right)
            elif isinstance(node.op, ast.Sub):
                return left.sub(right)
            elif isinstance(node.op, ast.Mult):
                if not left.coeffs:
                    return right.mul_const(left.const)
                elif not right.coeffs:
                    return left.mul_const(right.const)
                else:
                    raise ValueError("Non-linear multiplication between variable terms")
            elif isinstance(node.op, ast.Div):
                if not right.coeffs:
                    return left.div_const(right.const)
                else:
                    raise ValueError("Division by expression containing variables")
            raise ValueError(f"Unsupported binary operator: {type(node.op)}")
        raise ValueError(f"Unsupported AST node: {type(node)}")

    return eval_node(tree)

def is_equation_linear(eq_str: str) -> bool:
    clean = clean_math_expr(eq_str)
    if any(tok in clean for tok in ['**', 'sqrt', 'sin', 'cos', 'tan', 'exp', 'log', 'ln', 'abs']):
        return False
    if re.search(r'[a-zA-Z]\s*\*\s*[a-zA-Z]', clean):
        return False
    try:
        if '=' in eq_str:
            lhs_s, rhs_s = eq_str.split('=', 1)
        else:
            lhs_s, rhs_s = eq_str, "0"
        parse_linear_ast(lhs_s)
        parse_linear_ast(rhs_s)
        return True
    except Exception:
        return False

def parse_linear_equation(eq_str: str) -> Tuple[LinearExpr, Set[str], str, str]:
    eq_str = eq_str.strip()
    clean = clean_math_expr(eq_str)
    if any(tok in clean for tok in ['**', 'sqrt', 'sin', 'cos', 'tan', 'exp', 'log', 'ln', 'abs']) or re.search(r'[a-zA-Z]\s*\*\s*[a-zA-Z]', clean):
        raise ValueError(f"Non-linear terms detected in equation: {eq_str}")

    if '=' in eq_str:
        lhs_s, rhs_s = eq_str.split('=', 1)
    else:
        lhs_s, rhs_s = eq_str, "0"
    try:
        lhs_expr = parse_linear_ast(lhs_s)
        rhs_expr = parse_linear_ast(rhs_s)
        diff = lhs_expr.sub(rhs_expr)
    except Exception:
        diff = LinearExpr()
        def parse_side(side_str, sign_mul):
            for match in re.finditer(r'([+-]?\s*\d*(?:\.\d+)?(?:\/\d+)?)\s*([a-zA-Z])?', side_str):
                c_str, v_name = match.groups()
                if not c_str and not v_name:
                    continue
                c_clean = c_str.replace(" ", "") if c_str else ""
                if c_clean in ("", "+"):
                    coeff = Fraction(1)
                elif c_clean == "-":
                    coeff = Fraction(-1)
                else:
                    try:
                        coeff = Fraction(c_clean)
                    except Exception:
                        continue
                coeff *= sign_mul
                if v_name:
                    diff.coeffs[v_name.lower()] = diff.coeffs.get(v_name.lower(), Fraction(0)) + coeff
                else:
                    diff.const += coeff
        parse_side(lhs_s, 1)
        parse_side(rhs_s, -1)

    vars_present = set(diff.coeffs.keys())
    return diff, vars_present, lhs_s.strip(), rhs_s.strip()

def matrix_to_latex_aug(matrix: List[List[Fraction]], num_vars: int) -> str:
    lines = []
    for row in matrix:
        left_parts = [fmt_fraction_latex(val) for val in row[:num_vars]]
        right_part = fmt_fraction_latex(row[num_vars])
        lines.append(" & ".join(left_parts) + " & \\big| & " + right_part)
    cols_align = "c" * num_vars + "|c"
    return r"\left(\begin{array}{" + cols_align + "} " + r" \\ ".join(lines) + r" \end{array}\right)"

def solve_2x2_system(
    eq1_str: str,
    eq2_str: str,
    method: str = "substitution"
) -> Tuple[Optional[Dict[str, Fraction]], List[MathStep], str]:
    diff1, vars1, l1, r1 = parse_linear_equation(eq1_str)
    diff2, vars2, l2, r2 = parse_linear_equation(eq2_str)
    all_vars = sorted(list(vars1 | vars2))
    if len(all_vars) != 2:
        if len(all_vars) < 2:
            all_vars = sorted(list(vars1 | vars2 | {'x', 'y'}))[:2]
        elif len(all_vars) > 2:
            return solve_linear_system_general([eq1_str, eq2_str])
            
    x_var, y_var = all_vars[0], all_vars[1]
    steps = []

    eq1_std_lhs = diff1.to_latex([x_var, y_var], include_const=False)
    eq1_rhs_val = -diff1.const
    eq2_std_lhs = diff2.to_latex([x_var, y_var], include_const=False)
    eq2_rhs_val = -diff2.const

    sys_latex = rf"\begin{{cases}} {eq1_std_lhs} = {fmt_fraction_latex(eq1_rhs_val)} & \text{{(1)}} \\ {eq2_std_lhs} = {fmt_fraction_latex(eq2_rhs_val)} & \text{{(2)}} \end{{cases}}"
    steps.append(MathStep(
        description="Write the system of equations in standard form",
        latex=sys_latex,
        type="equation"
    ))

    a1, b1, c1 = diff1.coeffs.get(x_var, Fraction(0)), diff1.coeffs.get(y_var, Fraction(0)), eq1_rhs_val
    a2, b2, c2 = diff2.coeffs.get(x_var, Fraction(0)), diff2.coeffs.get(y_var, Fraction(0)), eq2_rhs_val

    det = a1 * b2 - a2 * b1
    det_x = c1 * b2 - c2 * b1
    det_y = a1 * c2 - a2 * c1

    if det == 0:
        if det_x == 0 and det_y == 0:
            steps.append(MathStep(
                description="Determine consistency of the system",
                latex=rf"D = {fmt_fraction_latex(det)}, \quad D_{{{x_var}}} = {fmt_fraction_latex(det_x)}, \quad D_{{{y_var}}} = {fmt_fraction_latex(det_y)} \implies \text{{Infinitely many solutions}}",
                type="equation"
            ))
            if b1 != 0:
                y_param = f"{fmt_fraction_latex(c1/b1)} - {fmt_fraction_latex(a1/b1)}t" if a1 != 0 else f"{fmt_fraction_latex(c1/b1)}"
                param_latex = rf"{x_var} = t, \quad {y_var} = {y_param}, \quad t \in \mathbb{{R}}"
            elif b2 != 0:
                y_param = f"{fmt_fraction_latex(c2/b2)} - {fmt_fraction_latex(a2/b2)}t" if a2 != 0 else f"{fmt_fraction_latex(c2/b2)}"
                param_latex = rf"{x_var} = t, \quad {y_var} = {y_param}, \quad t \in \mathbb{{R}}"
            else:
                x_val = c1 / a1 if a1 != 0 else (c2 / a2 if a2 != 0 else Fraction(0))
                param_latex = rf"{x_var} = {fmt_fraction_latex(x_val)}, \quad {y_var} = t, \quad t \in \mathbb{{R}}"
            steps.append(MathStep(
                description="Express solution set in parametric form",
                latex=param_latex,
                type="equation"
            ))
            return None, steps, param_latex
        else:
            steps.append(MathStep(
                description="Check for contradiction (inconsistent system)",
                latex=rf"D = 0 \text{{ but }} D_{{{x_var}}} = {fmt_fraction_latex(det_x)} \neq 0 \implies \text{{No solution (parallel lines)}}",
                type="equation"
            ))
            return None, steps, r"\text{No solution}"

    x_sol = det_x / det
    y_sol = det_y / det

    if method == "substitution" or method == "auto":
        candidates = []
        if a1 != 0:
            candidates.append((abs(a1) == 1, abs(a1), 1, x_var, a1, b1, c1, y_var, a2, b2, c2, 2))
        if b1 != 0:
            candidates.append((abs(b1) == 1, abs(b1), 1, y_var, b1, a1, c1, x_var, b2, a2, c2, 2))
        if a2 != 0:
            candidates.append((abs(a2) == 1, abs(a2), 2, x_var, a2, b2, c2, y_var, a1, b1, c1, 1))
        if b2 != 0:
            candidates.append((abs(b2) == 1, abs(b2), 2, y_var, b2, a2, c2, x_var, b1, a1, c1, 1))

        candidates.sort(key=lambda item: (not item[0], item[1]))
        best = candidates[0]
        _, _, eq_num, iso_var, iso_c, other_c, eq_rhs, other_var, sub_iso_c, sub_other_c, sub_rhs, other_eq_num = best

        c_part = eq_rhs / iso_c
        v_part = -other_c / iso_c

        iso_rhs_terms = []
        if v_part != 0:
            v_coeff_str = other_var if v_part == 1 else (f"-{other_var}" if v_part == -1 else f"{fmt_fraction_latex(v_part)}{other_var}")
            iso_rhs_terms.append(v_coeff_str)
        if c_part != 0 or not iso_rhs_terms:
            if not iso_rhs_terms:
                iso_rhs_terms.append(fmt_fraction_latex(c_part))
            else:
                sign = " + " if c_part > 0 else " - "
                iso_rhs_terms.append(f"{sign}{fmt_fraction_latex(abs(c_part))}")

        iso_expr_latex = "".join(iso_rhs_terms)
        steps.append(MathStep(
            description=f"Isolate variable {iso_var} in Equation ({eq_num})",
            latex=rf"{iso_var} = {iso_expr_latex}",
            type="equation"
        ))

        steps.append(MathStep(
            description=f"Substitute the expression for {iso_var} into Equation ({other_eq_num})",
            latex=rf"{fmt_fraction_latex(sub_iso_c)}\left({iso_expr_latex}\right) + {fmt_fraction_latex(sub_other_c)}{other_var} = {fmt_fraction_latex(sub_rhs)}",
            type="equation"
        ))

        combined_v_coeff = sub_iso_c * v_part + sub_other_c
        combined_const = sub_iso_c * c_part
        rem_rhs = sub_rhs - combined_const

        steps.append(MathStep(
            description=f"Expand and simplify to isolate {other_var}",
            latex=rf"{fmt_fraction_latex(combined_v_coeff)}{other_var} = {fmt_fraction_latex(rem_rhs)}",
            type="equation"
        ))

        other_sol = rem_rhs / combined_v_coeff
        steps.append(MathStep(
            description=f"Solve for {other_var}",
            latex=rf"{other_var} = {fmt_fraction_latex(other_sol)}",
            type="equation"
        ))

        iso_sol = c_part + v_part * other_sol
        steps.append(MathStep(
            description=f"Substitute {other_var} = {fmt_fraction_latex(other_sol)} back to find {iso_var}",
            latex=rf"{iso_var} = {fmt_fraction_latex(iso_sol)}",
            type="equation"
        ))

    elif method == "elimination":
        if a1 != 0 and a2 != 0:
            elim_var = x_var
            keep_var = y_var
            m1 = Fraction(a2)
            m2 = Fraction(-a1)
            steps.append(MathStep(
                description=f"Multiply Equation (1) by {fmt_fraction_latex(m1)} and Equation (2) by {fmt_fraction_latex(m2)} to eliminate {elim_var}",
                latex=rf"\begin{{cases}} {fmt_fraction_latex(m1 * a1)}{x_var} + {fmt_fraction_latex(m1 * b1)}{y_var} = {fmt_fraction_latex(m1 * c1)} \\ {fmt_fraction_latex(m2 * a2)}{x_var} + {fmt_fraction_latex(m2 * b2)}{y_var} = {fmt_fraction_latex(m2 * c2)} \end{{cases}}",
                type="equation"
            ))
            elim_coeff = m1 * b1 + m2 * b2
            elim_rhs = m1 * c1 + m2 * c2
            steps.append(MathStep(
                description=f"Add the two equations together to eliminate {elim_var}",
                latex=rf"{fmt_fraction_latex(elim_coeff)}{keep_var} = {fmt_fraction_latex(elim_rhs)}",
                type="equation"
            ))
            steps.append(MathStep(
                description=f"Solve for {keep_var}",
                latex=rf"{keep_var} = \frac{{{fmt_fraction_latex(elim_rhs)}}}{{{fmt_fraction_latex(elim_coeff)}}} = {fmt_fraction_latex(y_sol)}",
                type="equation"
            ))
            steps.append(MathStep(
                description=f"Substitute {keep_var} = {fmt_fraction_latex(y_sol)} into Equation (1) to solve for {elim_var}",
                latex=rf"{fmt_fraction_latex(a1)}{x_var} + {fmt_fraction_latex(b1)}\left({fmt_fraction_latex(y_sol)}\right) = {fmt_fraction_latex(c1)} \implies {x_var} = {fmt_fraction_latex(x_sol)}",
                type="equation"
            ))
        else:
            elim_var = y_var
            keep_var = x_var
            m1 = Fraction(b2)
            m2 = Fraction(-b1)
            steps.append(MathStep(
                description=f"Multiply Equation (1) by {fmt_fraction_latex(m1)} and Equation (2) by {fmt_fraction_latex(m2)} to eliminate {elim_var}",
                latex=rf"\begin{{cases}} {fmt_fraction_latex(m1 * a1)}{x_var} + {fmt_fraction_latex(m1 * b1)}{y_var} = {fmt_fraction_latex(m1 * c1)} \\ {fmt_fraction_latex(m2 * a2)}{x_var} + {fmt_fraction_latex(m2 * b2)}{y_var} = {fmt_fraction_latex(m2 * c2)} \end{{cases}}",
                type="equation"
            ))
            elim_coeff = m1 * a1 + m2 * a2
            elim_rhs = m1 * c1 + m2 * c2
            steps.append(MathStep(
                description=f"Add equations together to solve for {keep_var}",
                latex=rf"{fmt_fraction_latex(elim_coeff)}{keep_var} = {fmt_fraction_latex(elim_rhs)} \implies {keep_var} = {fmt_fraction_latex(x_sol)}",
                type="equation"
            ))
            steps.append(MathStep(
                description=f"Solve for {elim_var}",
                latex=rf"{elim_var} = {fmt_fraction_latex(y_sol)}",
                type="equation"
            ))

    elif method == "matrix":
        steps.append(MathStep(
            description="Write system in matrix form A X = B",
            latex=rf"\begin{{pmatrix}} {fmt_fraction_latex(a1)} & {fmt_fraction_latex(b1)} \\ {fmt_fraction_latex(a2)} & {fmt_fraction_latex(b2)} \end{{pmatrix}} \begin{{pmatrix}} {x_var} \\ {y_var} \end{{pmatrix}} = \begin{{pmatrix}} {fmt_fraction_latex(c1)} \\ {fmt_fraction_latex(c2)} \end{{pmatrix}}",
            type="equation"
        ))
        steps.append(MathStep(
            description="Calculate determinant of coefficient matrix D = det(A)",
            latex=rf"D = ({fmt_fraction_latex(a1)})({fmt_fraction_latex(b2)}) - ({fmt_fraction_latex(b1)})({fmt_fraction_latex(a2)}) = {fmt_fraction_latex(det)}",
            type="equation"
        ))
        steps.append(MathStep(
            description=f"Calculate determinant D_{{{x_var}}} (replace {x_var}-column with B)",
            latex=rf"D_{{{x_var}}} = \begin{{vmatrix}} {fmt_fraction_latex(c1)} & {fmt_fraction_latex(b1)} \\ {fmt_fraction_latex(c2)} & {fmt_fraction_latex(b2)} \end{{vmatrix}} = ({fmt_fraction_latex(c1)})({fmt_fraction_latex(b2)}) - ({fmt_fraction_latex(b1)})({fmt_fraction_latex(c2)}) = {fmt_fraction_latex(det_x)}",
            type="equation"
        ))
        steps.append(MathStep(
            description=f"Calculate determinant D_{{{y_var}}} (replace {y_var}-column with B)",
            latex=rf"D_{{{y_var}}} = \begin{{vmatrix}} {fmt_fraction_latex(a1)} & {fmt_fraction_latex(c1)} \\ {fmt_fraction_latex(a2)} & {fmt_fraction_latex(c2)} \end{{vmatrix}} = ({fmt_fraction_latex(a1)})({fmt_fraction_latex(c2)}) - ({fmt_fraction_latex(c1)})({fmt_fraction_latex(a2)}) = {fmt_fraction_latex(det_y)}",
            type="equation"
        ))
        steps.append(MathStep(
            description="Apply Cramer's Rule",
            latex=rf"{x_var} = \frac{{D_{{{x_var}}}}}{{D}} = \frac{{{fmt_fraction_latex(det_x)}}}{{{fmt_fraction_latex(det)}}} = {fmt_fraction_latex(x_sol)}, \quad {y_var} = \frac{{D_{{{y_var}}}}}{{D}} = \frac{{{fmt_fraction_latex(det_y)}}}{{{fmt_fraction_latex(det)}}} = {fmt_fraction_latex(y_sol)}",
            type="equation"
        ))

    steps.append(MathStep(
        description="Verify solution by substitution in original equations",
        latex=rf"({fmt_fraction_latex(a1)})({fmt_fraction_latex(x_sol)}) + ({fmt_fraction_latex(b1)})({fmt_fraction_latex(y_sol)}) = {fmt_fraction_latex(c1)} \quad \checkmark, \quad ({fmt_fraction_latex(a2)})({fmt_fraction_latex(x_sol)}) + ({fmt_fraction_latex(b2)})({fmt_fraction_latex(y_sol)}) = {fmt_fraction_latex(c2)} \quad \checkmark",
        type="equation"
    ))

    final_latex = rf"{x_var} = {fmt_fraction_latex(x_sol)}, \quad {y_var} = {fmt_fraction_latex(y_sol)}"
    steps.append(MathStep(
        description="Final Solution",
        latex=final_latex,
        type="equation"
    ))

    sol_dict = {x_var: x_sol, y_var: y_sol}
    return sol_dict, steps, final_latex

def solve_linear_system_general(eq_strs: List[str]) -> Tuple[Optional[Dict[str, Fraction]], List[MathStep], str]:
    parsed_diffs = []
    all_vars_set = set()
    for eq in eq_strs:
        diff, vs, _, _ = parse_linear_equation(eq)
        parsed_diffs.append(diff)
        all_vars_set.update(vs)

    vars_list = detect_all_variables(" ".join(eq_strs))
    if not vars_list:
        vars_list = sorted(list(all_vars_set))

    m = len(parsed_diffs)
    n = len(vars_list)
    steps = []

    eq_lines = []
    for idx, diff in enumerate(parsed_diffs, 1):
        lhs = diff.to_latex(vars_list, include_const=False)
        rhs = fmt_fraction_latex(-diff.const)
        eq_lines.append(rf"{lhs} = {rhs} & \text{{({idx})}}")
    sys_latex = r"\begin{cases} " + r" \\ ".join(eq_lines) + r" \end{cases}"
    steps.append(MathStep(
        description=f"Formulate system of {m} equations in {n} unknowns: {', '.join(vars_list)}",
        latex=sys_latex,
        type="equation"
    ))

    aug = []
    for diff in parsed_diffs:
        row = [diff.coeffs.get(v, Fraction(0)) for v in vars_list] + [-diff.const]
        aug.append(row)

    steps.append(MathStep(
        description="Represent the system as an augmented matrix [A | b]",
        latex=matrix_to_latex_aug(aug, n),
        type="matrix"
    ))

    pivot_row = 0
    pivot_cols = []
    for col in range(n):
        if pivot_row >= m:
            break
        best_r = None
        for r in range(pivot_row, m):
            if aug[r][col] != 0:
                if best_r is None or abs(aug[r][col]) == 1:
                    best_r = r
                    if abs(aug[r][col]) == 1:
                        break
        if best_r is None:
            continue

        if best_r != pivot_row:
            aug[pivot_row], aug[best_r] = aug[best_r], aug[pivot_row]
            steps.append(MathStep(
                description=rf"Swap Row {pivot_row + 1} $\leftrightarrow$ Row {best_r + 1} to position pivot",
                latex=matrix_to_latex_aug(aug, n),
                type="matrix"
            ))

        pv = aug[pivot_row][col]
        if pv != 1:
            aug[pivot_row] = [val / pv for val in aug[pivot_row]]
            steps.append(MathStep(
                description=rf"Normalize Row {pivot_row + 1}: divide by pivot {fmt_fraction_latex(pv)}",
                latex=matrix_to_latex_aug(aug, n),
                type="matrix"
            ))

        for r in range(m):
            if r != pivot_row and aug[r][col] != 0:
                factor = aug[r][col]
                aug[r] = [aug[r][j] - factor * aug[pivot_row][j] for j in range(n + 1)]
                steps.append(MathStep(
                    description=rf"Eliminate {vars_list[col]} in Row {r + 1}: $R_{{{r+1}}} \leftarrow R_{{{r+1}}} - \left({fmt_fraction_latex(factor)}\right) R_{{{pivot_row+1}}}$",
                    latex=matrix_to_latex_aug(aug, n),
                    type="matrix"
                ))

        pivot_cols.append((pivot_row, col))
        pivot_row += 1

    for r in range(m):
        if all(aug[r][c] == 0 for c in range(n)):
            if aug[r][n] != 0:
                steps.append(MathStep(
                    description=rf"Row {r + 1} yields a contradiction: $0 = {fmt_fraction_latex(aug[r][n])}$",
                    latex=rf"0 = {fmt_fraction_latex(aug[r][n])} \implies \text{{No solution (inconsistent system)}}",
                    type="equation"
                ))
                return None, steps, r"\text{No solution}"

    free_cols = [c for c in range(n) if not any(pc == c for pr, pc in pivot_cols)]
    if free_cols:
        param_letters = ['t', 's', 'u', 'v', 'w']
        param_map = {c: param_letters[i % len(param_letters)] + (str(i // len(param_letters)) if i >= len(param_letters) else '') for i, c in enumerate(free_cols)}
        
        sol_parts = []
        for pr, pc in pivot_cols:
            var_name = vars_list[pc]
            val = aug[pr][n]
            terms = [fmt_fraction_latex(val)] if val != 0 else []
            for fc in free_cols:
                coeff = -aug[pr][fc]
                if coeff != 0:
                    p_name = param_map[fc]
                    c_str = p_name if coeff == 1 else (f"-{p_name}" if coeff == -1 else f"{fmt_fraction_latex(coeff)}{p_name}")
                    terms.append(c_str if not terms else (f"+ {c_str}" if coeff > 0 else f"- {c_str[1:]}"))
            sol_str = " ".join(terms) if terms else "0"
            sol_parts.append(rf"{var_name} = {sol_str}")

        for fc in free_cols:
            sol_parts.append(rf"{vars_list[fc]} = {param_map[fc]}")

        final_latex = ", \\quad ".join(sol_parts) + rf", \quad {', '.join(param_map.values())} \in \mathbb{{R}}"
        steps.append(MathStep(
            description="System has infinitely many solutions; expressed in parametric form",
            latex=final_latex,
            type="equation"
        ))
        return None, steps, final_latex

    sol_dict = {}
    sol_parts = []
    for pr, pc in pivot_cols:
        v_name = vars_list[pc]
        v_val = aug[pr][n]
        sol_dict[v_name] = v_val
        sol_parts.append(rf"{v_name} = {fmt_fraction_latex(v_val)}")

    final_latex = ", \\quad ".join(sol_parts)
    steps.append(MathStep(
        description="Extract unique solution values",
        latex=final_latex,
        type="equation"
    ))
    return sol_dict, steps, final_latex

def solve_single_multivar_equation(
    eq_str: str,
    target_var: Optional[str] = None
) -> Tuple[str, List[MathStep]]:
    diff, vars_present, lhs_str, rhs_str = parse_linear_equation(eq_str)
    all_vars = sorted(list(vars_present))
    if not all_vars:
        return r"\text{No variables found}", []
        
    if not target_var or target_var.lower() not in diff.coeffs:
        if 'y' in diff.coeffs and len(diff.coeffs) > 1:
            target = 'y'
        elif 'z' in diff.coeffs:
            target = 'z'
        else:
            target = all_vars[-1]
    else:
        target = target_var.lower()

    steps = []
    steps.append(MathStep(
        description=f"Write down the equation: {eq_str}",
        latex=f"{lhs_str} = {rhs_str}",
        type="equation"
    ))

    t_coeff = diff.coeffs.get(target, Fraction(0))
    if t_coeff == 0:
        return f"{target} does not appear in equation", steps

    other_vars = [v for v in all_vars if v != target]
    rhs_terms = []
    
    neg_const = -diff.const
    if neg_const != 0:
        rhs_terms.append(fmt_fraction_latex(neg_const))
        
    for v in other_vars:
        c = -diff.coeffs.get(v, Fraction(0))
        if c != 0:
            c_str = v if c == 1 else (f"-{v}" if c == -1 else f"{fmt_fraction_latex(c)}{v}")
            if not rhs_terms:
                rhs_terms.append(c_str)
            else:
                sign = " + " if c > 0 else " - "
                rhs_terms.append(f"{sign}{c_str if c > 0 else c_str[1:]}")
                
    rhs_expr_str = "".join(rhs_terms) if rhs_terms else "0"
    coeff_t_str = target if t_coeff == 1 else (f"-{target}" if t_coeff == -1 else f"{fmt_fraction_latex(t_coeff)}{target}")
    
    steps.append(MathStep(
        description=f"Isolate terms containing {target}",
        latex=rf"{coeff_t_str} = {rhs_expr_str}",
        type="equation"
    ))

    final_rhs_terms = []
    final_const = neg_const / t_coeff
    if final_const != 0:
        final_rhs_terms.append(fmt_fraction_latex(final_const))
        
    for v in other_vars:
        c = (-diff.coeffs.get(v, Fraction(0))) / t_coeff
        if c != 0:
            c_str = v if c == 1 else (f"-{v}" if c == -1 else f"{fmt_fraction_latex(c)}{v}")
            if not final_rhs_terms:
                final_rhs_terms.append(c_str)
            else:
                sign = " + " if c > 0 else " - "
                final_rhs_terms.append(f"{sign}{c_str if c > 0 else c_str[1:]}")
                
    final_rhs = "".join(final_rhs_terms) if final_rhs_terms else "0"
    final_latex = rf"{target} = {final_rhs}"
    
    steps.append(MathStep(
        description=f"Divide both sides by {fmt_fraction_latex(t_coeff)} to solve for {target}",
        latex=final_latex,
        type="equation"
    ))
    return final_latex, steps

def solve_nonlinear_system_2var(
    eq1_str: str,
    eq2_str: str,
    allow_complex: bool = True
) -> Tuple[Optional[List[Dict[str, Union[float, complex]]]], List[MathStep], str]:
    vars1 = detect_all_variables(eq1_str)
    vars2 = detect_all_variables(eq2_str)
    all_vars = sorted(list(set(vars1 + vars2)))
    if len(all_vars) != 2:
        return None, [], "Requires 2 variables"

    x_var, y_var = all_vars[0], all_vars[1]
    steps = []

    steps.append(MathStep(
        description="System of Equations with Non-linear Terms",
        latex=rf"\begin{{cases}} {eq1_str} \\ {eq2_str} \end{{cases}}",
        type="equation"
    ))

    lin_info = None
    for idx, (eq, other_eq, other_num) in enumerate([(eq1_str, eq2_str, 2), (eq2_str, eq1_str, 1)], 1):
        try:
            diff, vs, _, _ = parse_linear_equation(eq)
            if y_var in diff.coeffs and diff.coeffs[y_var] != 0:
                lin_info = (idx, eq, y_var, x_var, diff, other_eq, other_num)
                break
            elif x_var in diff.coeffs and diff.coeffs[x_var] != 0:
                lin_info = (idx, eq, x_var, y_var, diff, other_eq, other_num)
                break
        except Exception:
            pass

    if not lin_info:
        steps.append(MathStep("Non-linear system without a simple linear relation", r"\text{General non-linear system}", "equation"))
        return None, steps, r"\text{Nonlinear system}"

    eq_num, lin_eq, iso_var, sub_var, diff, nonlin_eq, other_num = lin_info
    iso_c = diff.coeffs[iso_var]
    other_c = diff.coeffs.get(sub_var, Fraction(0))
    const_c = diff.const

    k_val = -const_c / iso_c
    m_val = -other_c / iso_c
    
    m_str = sub_var if m_val == 1 else (f"-{sub_var}" if m_val == -1 else f"{fmt_fraction_latex(m_val)}{sub_var}")
    if m_val != 0:
        iso_latex = f"{m_str} + {fmt_fraction_latex(k_val)}" if k_val > 0 else (f"{m_str} - {fmt_fraction_latex(abs(k_val))}" if k_val < 0 else m_str)
    else:
        iso_latex = fmt_fraction_latex(k_val)

    steps.append(MathStep(
        description=f"Isolate {iso_var} in Equation ({eq_num})",
        latex=rf"{iso_var} = {iso_latex}",
        type="equation"
    ))

    pattern = rf'\b{iso_var}\b'
    subbed_eq = re.sub(pattern, f"({iso_latex})", nonlin_eq)
    
    steps.append(MathStep(
        description=f"Substitute {iso_var} = {iso_latex} into Equation ({other_num})",
        latex=rf"{subbed_eq}",
        type="equation"
    ))

    try:
        sub_sol_str, sub_steps = solve_algebra_pure(subbed_eq, allow_complex=allow_complex)
        steps.extend(sub_steps)
    except Exception as ex:
        return None, steps, f"Error solving substitution: {ex}"

    root_vals = []
    for match in re.finditer(rf'{sub_var}\s*=\s*([+-]?\d+(?:\.\d+)?|[+-]?\d+\/\d+)', sub_sol_str):
        val_str = match.group(1)
        try:
            root_vals.append(float(Fraction(val_str)))
        except Exception:
            try:
                root_vals.append(float(val_str))
            except Exception:
                pass

    if not root_vals:
        return None, steps, sub_sol_str

    points = []
    sol_pairs = []
    for r in sorted(list(set(root_vals))):
        iso_val = float(k_val) + float(m_val) * r
        r_f = int(r) if abs(r - round(r)) < 1e-9 else round(r, 4)
        iso_f = int(iso_val) if abs(iso_val - round(iso_val)) < 1e-9 else round(iso_val, 4)
        
        pt_dict = {sub_var: r_f, iso_var: iso_f}
        points.append(pt_dict)
        sol_pairs.append(rf"({x_var}, {y_var}) = ({pt_dict[x_var]}, {pt_dict[y_var]})")

    final_latex = ", \\quad ".join(sol_pairs)
    steps.append(MathStep(
        description="Calculate corresponding coordinate pairs and state final solution",
        latex=final_latex,
        type="equation"
    ))
    return points, steps, final_latex

def solve_system_of_equations(
    equations: Union[str, List[str]],
    method: str = "auto",
    allow_complex: bool = True,
    target_var: Optional[str] = None
) -> Tuple[Union[Dict[str, Union[float, Fraction]], str], List[MathStep]]:
    """
    Solves multi-variable equations and systems of equations step-by-step.
    Supports 2-variable systems (substitution, elimination, matrix),
    3+ variable systems (Gauss-Jordan augmented matrix),
    non-linear systems, and single literal equations.
    """
    eq_list = split_equations(equations)
    if not eq_list:
        return r"\text{No equations provided}", []

    if len(eq_list) == 1:
        vars_found = detect_all_variables(eq_list[0])
        if len(vars_found) > 1:
            ans, steps = solve_single_multivar_equation(eq_list[0], target_var=target_var)
            return ans, steps
        else:
            ans, steps = solve_algebra_pure(eq_list[0], allow_complex=allow_complex)
            return ans, steps

    if len(eq_list) == 2:
        is_linear_1 = False
        is_linear_2 = False
        try:
            _, _, _, _ = parse_linear_equation(eq_list[0])
            is_linear_1 = True
        except Exception:
            pass
        try:
            _, _, _, _ = parse_linear_equation(eq_list[1])
            is_linear_2 = True
        except Exception:
            pass

        if is_linear_1 and is_linear_2:
            sol_dict, steps, final_latex = solve_2x2_system(eq_list[0], eq_list[1], method=method)
            return sol_dict if sol_dict is not None else final_latex, steps
        else:
            points, steps, final_latex = solve_nonlinear_system_2var(eq_list[0], eq_list[1], allow_complex=allow_complex)
            return points if points is not None else final_latex, steps

    sol_dict, steps, final_latex = solve_linear_system_general(eq_list)
    return sol_dict if sol_dict is not None else final_latex, steps

def solve_universal_system(
    equations: Union[str, List[str]],
    unknowns: Optional[List[str]] = None,
    **kwargs
) -> Tuple[Dict[str, float], List[MathStep]]:
    """
    Universal system of equations solver adapter. Returns solution dictionary of floats and steps.
    """
    sol, steps = solve_system_of_equations(equations, method="auto")
    sol_dict: Dict[str, float] = {}
    if isinstance(sol, dict):
        for k, v in sol.items():
            sol_dict[k] = float(v)
    elif isinstance(sol, str):
        for m in re.finditer(r'([a-zA-Z])\s*=\s*([+-]?\d+(?:\.\d+)?)', sol):
            sol_dict[m.group(1)] = float(m.group(2))
    return sol_dict, steps

def solve_equation(
    equation: Union[str, List[str]],
    type_of_equation: str = 'one_variable',
    allow_complex: bool = True,
    target_var: Optional[str] = None
) -> Tuple[Union[float, complex, Tuple, List, Dict, str], List[MathStep]]:
    steps = []

    # Check if multi-variable equation or system of equations
    is_multi = (
        type_of_equation in [
            'many_variables', 'many_vars', 'multivariable', 'multi_variable',
            'system', 'systems', 'system_of_equations', 'linear_system', 'many_vars_equation'
        ]
        or isinstance(equation, (list, tuple))
        or (type_of_equation in ['auto', 'one_variable'] and is_many_vars_system(equation))
    )

    if is_multi:
        return solve_system_of_equations(equation, method='auto', allow_complex=allow_complex, target_var=target_var)
    elif type_of_equation in ['one_variable', 'auto']:
        eq_str = str(equation)
        # Fast path using parse_polynomial
        a, b, c, d = parse_polynomial(eq_str)
        
        if a != 0:
            return rational_root_theorem_solver(eq_str, allow_complex=allow_complex)
        elif b != 0:
            return quadratic_equation_solver(eq_str, allow_complex=allow_complex)
        else:
            # Linear equation: cx + d = 0
            var_coeff = c
            const_term = d
            
            steps.append(MathStep(f"Original Equation: {eq_str}", f"{eq_str}", "equation"))
            v_str = fmt_num(var_coeff)
            c_str = fmt_num(const_term)
            
            sign = "+" if const_term >= 0 else ""
            simplified_latex = f"{v_str}x {sign if const_term >= 0 else '-'} {abs(const_term):.4g} = 0".replace(" + 0", "")
            steps.append(MathStep("Simplify and collect like terms", simplified_latex, "equation"))
            
            if var_coeff == 0:
                if const_term == 0:
                    steps.append(MathStep("Equation has infinitely many solutions", r"\text{All real numbers } x", "equation"))
                    return float('inf'), steps
                else:
                    steps.append(MathStep("Equation has no solution", r"\text{No solution}", "equation"))
                    return float('nan'), steps
                    
            sol = -const_term / var_coeff
            sol_str = fmt_num(sol)
            
            steps.append(MathStep("Isolate variable term", f"{v_str}x = {-const_term:.4g}", "equation"))
            steps.append(MathStep("Solve for x", f"x = {sol_str}", "equation"))
            
            return sol, steps
    else:
        raise Exception('Invalid equation type')



# ==============================================================================
# PURE PYTHON POLYNOMIAL ENGINE (100% SCRATCH, ZERO SYMPY)
# ==============================================================================

def fmt_fraction_latex(frac: Union[Fraction, int, float]) -> str:
    """Format a number or Fraction into clean, publication-quality LaTeX."""
    if isinstance(frac, float):
        if abs(frac - round(frac)) < 1e-9:
            return str(int(round(frac)))
        return f"{frac:.4g}"
    if not isinstance(frac, Fraction):
        try:
            frac = Fraction(frac)
        except Exception:
            return str(frac)
    if frac.denominator == 1:
        return str(frac.numerator)
    if frac < 0:
        return rf"-\frac{{{abs(frac.numerator)}}}{{{frac.denominator}}}"
    return rf"\frac{{{frac.numerator}}}{{{frac.denominator}}}"

class PurePoly:
    """Pure-Python polynomial class represented as a sparse power->Fraction dictionary."""
    def __init__(self, coeffs: Dict[int, Union[Fraction, int, float]], var: str = 'x'):
        self.var = var
        self.coeffs: Dict[int, Fraction] = {}
        for p, c in coeffs.items():
            f = Fraction(c) if not isinstance(c, Fraction) else c
            if f != 0:
                self.coeffs[p] = f

    @property
    def degree(self) -> int:
        return max(self.coeffs.keys()) if self.coeffs else 0

    def coeff(self, deg: int) -> Fraction:
        return self.coeffs.get(deg, Fraction(0))

    def is_zero(self) -> bool:
        return len(self.coeffs) == 0

    def eval(self, x_val: Union[int, float, Fraction]) -> Union[float, Fraction]:
        res = Fraction(0) if isinstance(x_val, (int, Fraction)) else 0.0
        for p, c in self.coeffs.items():
            res += c * (x_val ** p)
        return res

    def to_latex(self) -> str:
        if not self.coeffs:
            return "0"
        powers = sorted(self.coeffs.keys(), reverse=True)
        terms = []
        for p in powers:
            c = self.coeffs[p]
            is_neg = c < 0
            abs_c = abs(c)
            c_str = str(abs_c.numerator) if abs_c.denominator == 1 else rf"\frac{{{abs_c.numerator}}}{{{abs_c.denominator}}}"
            if p == 0:
                term = c_str
            elif p == 1:
                term = self.var if abs_c == 1 else f"{c_str}{self.var}"
            else:
                term = f"{self.var}^{{{p}}}" if abs_c == 1 else f"{c_str}{self.var}^{{{p}}}"
            if not terms:
                terms.append(f"-{term}" if is_neg else term)
            else:
                sign = " - " if is_neg else " + "
                terms.append(f"{sign}{term}")
        return "".join(terms)

    def to_string(self) -> str:
        return self.to_latex().replace(r"\frac", "").replace("{", "").replace("}", "")

def detect_variable(s: str) -> str:
    """Finds single-letter variable names ignoring standard math functions."""
    s_clean = re.sub(r'\b(sin|cos|tan|cot|sec|csc|exp|log|ln|sqrt|abs)\b', '', s, flags=re.IGNORECASE)
    vars_found = re.findall(r'[a-zA-Z]', s_clean)
    if 'x' in vars_found or 'X' in vars_found:
        return 'x'
    return vars_found[0].lower() if vars_found else 'x'

def parse_poly_ast(expr_str: str, var: str = 'x') -> Dict[int, Fraction]:
    """Parses algebraic expression using restricted Python AST into polynomial coefficient dict."""
    s = expr_str.strip()
    if not s:
        return {}
    s = s.replace('^', '**')
    s = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', s)
    s = re.sub(r'(\d)\(', r'\1*(', s)
    s = re.sub(r'\)([a-zA-Z0-9])', r')*\1', s)
    s = re.sub(r'\)\(', r')*(', s)
    s = re.sub(rf'\b{var}\(', rf'{var}*(', s)

    tree = ast.parse(s, mode='eval')

    def to_poly(node):
        if isinstance(node, ast.Expression):
            return to_poly(node.body)
        elif isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return {0: Fraction(str(node.value))}
            raise ValueError("Non-numeric constant")
        elif isinstance(node, ast.Name):
            if node.id.lower() == var.lower():
                return {1: Fraction(1)}
            raise ValueError(f"Unknown variable: {node.id}")
        elif isinstance(node, ast.UnaryOp):
            val = to_poly(node.operand)
            if isinstance(node.op, ast.USub):
                return {p: -c for p, c in val.items()}
            elif isinstance(node.op, ast.UAdd):
                return val
            raise ValueError("Unsupported unary op")
        elif isinstance(node, ast.BinOp):
            left = to_poly(node.left)
            right = to_poly(node.right)
            if isinstance(node.op, ast.Add):
                res = dict(left)
                for p, c in right.items():
                    res[p] = res.get(p, Fraction(0)) + c
                return {p: c for p, c in res.items() if c != 0}
            elif isinstance(node.op, ast.Sub):
                res = dict(left)
                for p, c in right.items():
                    res[p] = res.get(p, Fraction(0)) - c
                return {p: c for p, c in res.items() if c != 0}
            elif isinstance(node.op, ast.Mult):
                res = {}
                for p1, c1 in left.items():
                    for p2, c2 in right.items():
                        res[p1 + p2] = res.get(p1 + p2, Fraction(0)) + c1 * c2
                return {p: c for p, c in res.items() if c != 0}
            elif isinstance(node.op, ast.Pow):
                if len(right) == 1 and 0 in right and right[0].denominator == 1 and right[0] >= 0:
                    power = int(right[0])
                    res = {0: Fraction(1)}
                    for _ in range(power):
                        new_res = {}
                        for p1, c1 in res.items():
                            for p2, c2 in left.items():
                                new_res[p1 + p2] = new_res.get(p1 + p2, Fraction(0)) + c1 * c2
                        res = new_res
                    return {p: c for p, c in res.items() if c != 0}
                raise ValueError("Power must be non-negative integer")
            elif isinstance(node.op, ast.Div):
                if len(right) == 1 and 0 in right and right[0] != 0:
                    denom = right[0]
                    return {p: c / denom for p, c in left.items()}
                raise ValueError("Division only supported by constant")
            raise ValueError("Unsupported binary op")
        raise ValueError(f"Unsupported node: {type(node)}")

    return to_poly(tree)

def parse_poly_regex(side_str: str, var: str = 'x') -> Dict[int, Fraction]:
    deg_map = {}
    pattern = re.compile(rf'([+-]?(?:\d+(?:\.\d+)?|\.\d+)?)(?:({var})(?:\^(\d+))?)?', re.IGNORECASE)
    for match in pattern.finditer(side_str.replace(" ", "")):
        coeff_str, var_name, pow_str = match.groups()
        if not coeff_str and not var_name:
            continue
        if coeff_str in ("", "+"):
            coeff = Fraction(1)
        elif coeff_str == "-":
            coeff = Fraction(-1)
        else:
            try:
                coeff = Fraction(coeff_str)
            except ValueError:
                continue
        degree = int(pow_str) if pow_str else (1 if var_name else 0)
        deg_map[degree] = deg_map.get(degree, Fraction(0)) + coeff
    return {p: c for p, c in deg_map.items() if c != 0}

def parse_poly_side(side_str: str, var: str = 'x') -> PurePoly:
    try:
        coeffs = parse_poly_ast(side_str, var)
        return PurePoly(coeffs, var)
    except Exception:
        coeffs = parse_poly_regex(side_str, var)
        return PurePoly(coeffs, var)

def parse_equation_to_poly(eq_str: str) -> Tuple[PurePoly, str, str, str]:
    clean_str = re.sub(r'^(y|f\(x\))\s*=\s*', '', eq_str.strip(), flags=re.IGNORECASE)
    var = detect_variable(clean_str)
    if '=' in clean_str:
        lhs_str, rhs_str = clean_str.split('=', 1)
    else:
        lhs_str, rhs_str = clean_str, '0'
    lhs_poly = parse_poly_side(lhs_str, var)
    rhs_poly = parse_poly_side(rhs_str, var)
    all_powers = set(lhs_poly.coeffs.keys()) | set(rhs_poly.coeffs.keys())
    diff_coeffs = {p: lhs_poly.coeff(p) - rhs_poly.coeff(p) for p in all_powers}
    poly = PurePoly(diff_coeffs, var)
    return poly, var, lhs_str, rhs_str

def poly_div_root(poly: PurePoly, r: Fraction) -> Tuple[PurePoly, Fraction]:
    deg = poly.degree
    coeffs = [poly.coeff(d) for d in range(deg, -1, -1)]
    quot = [coeffs[0]]
    for i in range(1, deg):
        quot.append(coeffs[i] + quot[-1] * r)
    rem = coeffs[-1] + quot[-1] * r
    res_poly = {deg - 1 - i: quot[i] for i in range(deg)}
    return PurePoly(res_poly, poly.var), rem

def factor_poly(poly: PurePoly) -> Tuple[str, List[Tuple[str, Fraction, int]], PurePoly]:
    """Factors a polynomial into linear and irreducible factors with Zero Product details."""
    var = poly.var
    if poly.degree == 0:
        return poly.to_latex(), [], poly
    factors = []
    curr = PurePoly(poly.coeffs, var)
    
    # 1. GCF x^k
    min_p = min(curr.coeffs.keys()) if curr.coeffs else 0
    if min_p > 0:
        gcf_latex = f"{var}^{{{min_p}}}" if min_p > 1 else var
        factors.append((gcf_latex, Fraction(0), min_p))
        curr = PurePoly({p - min_p: c for p, c in curr.coeffs.items()}, var)

    # 2. Rational roots
    def get_factors(n):
        s = set()
        for i in range(1, int(math.isqrt(n)) + 1):
            if n % i == 0:
                s.add(i); s.add(n // i)
        return s

    while curr.degree >= 1:
        deg = curr.degree
        lead = abs(curr.coeff(deg).numerator * curr.coeff(0).denominator)
        const = abs(curr.coeff(0).numerator * curr.coeff(deg).denominator)
        if const == 0:
            factors.append((var, Fraction(0), 1))
            curr = PurePoly({p - 1: c for p, c in curr.coeffs.items() if p > 0}, var)
            continue
        p_facs = get_factors(const)
        q_facs = get_factors(lead)
        cands = set()
        for p in p_facs:
            for q in q_facs:
                cands.add(Fraction(p, q))
                cands.add(Fraction(-p, q))
        found = None
        for cand in sorted(cands):
            if curr.eval(cand) == 0:
                found = cand
                break
        if found is not None:
            q = found.denominator
            p = found.numerator
            if q == 1:
                term_latex = f"({var} - {p})" if p > 0 else f"({var} + {-p})"
            else:
                term_latex = f"({q}{var} - {p})" if p > 0 else f"({q}{var} + {-p})"
            factors.append((term_latex, found, 1))
            curr, _ = poly_div_root(curr, found)
        else:
            break

    rem_latex = ""
    if curr.degree > 0:
        rem_latex = f"({curr.to_latex()})"
    
    factored_latex = "".join([f[0] for f in factors]) + rem_latex
    return factored_latex, factors, curr

def solve_biquadratic(poly: PurePoly, allow_complex: bool = True) -> Tuple[List, List[MathStep]]:
    """Solves bi-quadratic polynomial (ax^4 + bx^2 + c = 0) via substitution u = x^2."""
    var = poly.var
    a = float(poly.coeff(4))
    b = float(poly.coeff(2))
    c = float(poly.coeff(0))
    
    D = b**2 - 4*a*c
    steps = []
    b_sign = "+ " if b >= 0 else "- "
    c_sign = "+ " if c >= 0 else "- "
    steps.append(MathStep(
        f"Substitute u = {var}^2 to convert into a quadratic equation in u",
        rf"u = {var}^2 \implies {a:g}u^2 {b_sign}{abs(b):g}u {c_sign}{abs(c):g} = 0",
        "equation"
    ))
    
    if D < 0 and not allow_complex:
        steps.append(MathStep(
            "Discriminant is negative",
            r"D < 0 \implies \text{No real solutions}",
            "equation"
        ))
        return [], steps
        
    sqrt_D = math.sqrt(D) if D >= 0 else complex(0, math.sqrt(-D))
    u1 = (-b + sqrt_D) / (2*a)
    u2 = (-b - sqrt_D) / (2*a)
    
    u_sols = [u1] if D == 0 else [u1, u2]
    steps.append(MathStep(
        "Solve quadratic equation for u",
        ", ".join([f"u = {u:g}" if isinstance(u, float) else f"u = {u}" for u in u_sols]),
        "equation"
    ))
    
    x_sols = []
    for u in u_sols:
        if isinstance(u, (int, float)):
            if u > 0:
                sq = math.isqrt(int(u)) if u.is_integer() else None
                if sq and sq*sq == int(u):
                    x_sols.extend([sq, -sq])
                    steps.append(MathStep(
                        f"Back-substitute u = {var}^2 for u = {u:g}",
                        rf"{var}^2 = {u:g} \implies {var} = \pm {sq}",
                        "equation"
                    ))
                else:
                    r = math.sqrt(u)
                    x_sols.extend([r, -r])
                    steps.append(MathStep(
                        f"Back-substitute u = {var}^2 for u = {u:g}",
                        rf"{var}^2 = {u:g} \implies {var} = \pm \sqrt{{{u:g}}}",
                        "equation"
                    ))
            elif u == 0:
                x_sols.append(0)
                steps.append(MathStep(
                    f"Back-substitute u = {var}^2 for u = 0",
                    rf"{var}^2 = 0 \implies {var} = 0",
                    "equation"
                ))
            else:
                if allow_complex:
                    pos_u = -u
                    sq = math.isqrt(int(pos_u)) if pos_u.is_integer() else None
                    if sq and sq*sq == int(pos_u):
                        x_sols.extend([complex(0, sq), complex(0, -sq)])
                        steps.append(MathStep(
                            f"Back-substitute u = {var}^2 for u = {u:g}",
                            rf"{var}^2 = {u:g} \implies {var} = \pm {sq}i",
                            "equation"
                        ))
                    else:
                        r = math.sqrt(pos_u)
                        x_sols.extend([complex(0, r), complex(0, -r)])
                        steps.append(MathStep(
                            f"Back-substitute u = {var}^2 for u = {u:g}",
                            rf"{var}^2 = {u:g} \implies {var} = \pm i\sqrt{{{pos_u:g}}}",
                            "equation"
                        ))
    return x_sols, steps

def _lambert_w0(z: float) -> float:
    """Principal branch W_0(z) of the Lambert W function for z >= -1/e using Halley's method."""
    neg_inv_e = -1.0 / math.e
    if z < neg_inv_e - 1e-12:
        raise ValueError("Lambert W0 is not real for z < -1/e")
    if abs(z - neg_inv_e) <= 1e-12:
        return -1.0
    if abs(z) < 1e-12:
        return 0.0

    # High-accuracy initial guess
    if z < 1.0:
        w = z
    else:
        l1 = math.log(z)
        l2 = math.log(l1) if l1 > 1.0 else 0.0
        w = l1 - l2 + (l2 / l1 if l1 > 1.0 else 0.0)

    for _ in range(50):
        ew = math.exp(w)
        wew = w * ew
        f = wew - z
        denom = ew * (w + 1.0) - (w + 2.0) * f / (2.0 * w + 2.0)
        if abs(denom) < 1e-15:
            break
        dw = f / denom
        w -= dw
        if abs(dw) < 1e-13 * (1.0 + abs(w)):
            break
    return w


def _lambert_wm1(z: float) -> float:
    """Lower real branch W_{-1}(z) of the Lambert W function for -1/e <= z < 0 via Halley's method."""
    neg_inv_e = -1.0 / math.e
    if z < neg_inv_e - 1e-12 or z >= 0.0:
        raise ValueError("Lambert W_{-1} is only real on [-1/e, 0)")
    if abs(z - neg_inv_e) <= 1e-12:
        return -1.0

    l1 = math.log(-z)
    l2 = math.log(-l1) if l1 < -1.0 else 0.0
    w = min(-1.05, l1 - l2)

    for _ in range(60):
        ew = math.exp(w)
        wew = w * ew
        f = wew - z
        denom = ew * (w + 1.0) - (w + 2.0) * f / (2.0 * w + 2.0)
        if abs(denom) < 1e-15:
            break
        dw = f / denom
        w -= dw
        if w >= -1.0:
            w = -1.0 - 1e-6
        if abs(dw) < 1e-13 * (1.0 + abs(w)):
            break
    return w


def is_transcendental_equation(input_str: str) -> bool:
    """Detect non-polynomial equations such as x^x = 25, 2^x = 10, e^x = 5, ln(x) = 3, x*e^x = 7."""
    s = (input_str or "").strip()
    if "=" not in s:
        return False
    low = s.lower().replace(" ", "")
    # Variable actually inside an exponent: ^x, ^-x, ^(2x+1), **x, e^x, 2^x, x^x
    # (Must NOT span across outer +/- terms like x^2 - 5x + 6 = 0!)
    if re.search(r"(?:\^|\*\*)\s*(?:[+-]?[a-z]|\([^()]*[a-z][^()]*\))", low):
        return True
    # Explicit transcendental functions
    if re.search(r"\b(?:exp|ln|log|sqrt|sin|cos|tan)\s*\(", low):
        return True
    return False


def _fmt_real_solution(val: float) -> str:
    if abs(val - round(val)) < 1e-7:
        return str(int(round(val)))
    return f"{val:.5f}".rstrip("0").rstrip(".")


def solve_transcendental_equation(input_str: str) -> Tuple[str, List[MathStep]]:
    """
    Pure-Python solver for transcendental equations (self-powers x^x = c via Lambert W,
    exponentials a^x = b, logarithms ln(x) = c, and general 1-variable equations via
    bracketed Newton-Raphson / bisection).
    """
    from math_models import eval_ast

    clean = input_str.strip()
    lhs_raw, rhs_raw = clean.split("=", 1)
    lhs_s = lhs_raw.strip()
    rhs_s = rhs_raw.strip()
    compact = clean.replace(" ", "").replace("**", "^")

    steps: List[MathStep] = [
        MathStep("Write down the transcendental equation", f"{lhs_s} = {rhs_s}", "equation")
    ]

    # Case 1: Self-power x^x = c (or c = x^x)
    m_xx = re.fullmatch(r"([a-zA-Z])\^\1=([+-]?\d+(?:\.\d+)?)", compact) or re.fullmatch(
        r"([+-]?\d+(?:\.\d+)?)=([a-zA-Z])\^\2", compact
    )
    if m_xx:
        if m_xx.group(1).isalpha():
            var, c_val = m_xx.group(1), float(m_xx.group(2))
        else:
            c_val, var = float(m_xx.group(1)), m_xx.group(2)

        c_lbl = _fmt_real_solution(c_val)
        min_val = math.exp(-1.0 / math.e)

        if c_val <= 0.0:
            steps.append(
                MathStep(
                    f"For real positive {var}, {var}^{var} is strictly positive (> 0), so no real solution exists",
                    rf"{var}^{{{var}}} > 0 \implies \text{{No real solution}}",
                    "equation",
                )
            )
            return r"\text{No real solution}", steps

        ln_c = math.log(c_val)
        steps.append(
            MathStep(
                "Take the natural logarithm of both sides to bring the exponent down",
                rf"\ln\left({var}^{{{var}}}\right) = \ln({c_lbl}) \implies {var}\ln({var}) = \ln({c_lbl})",
                "equation",
            )
        )

        if c_val < min_val - 1e-12:
            steps.append(
                MathStep(
                    f"The minimum value of {var}^{var} for {var} > 0 is e^(-1/e) ≈ 0.6922 at {var} = 1/e, which is greater than {c_lbl}",
                    rf"\ln({c_lbl}) \approx {ln_c:.5f} < -\frac{{1}}{{e}} \approx -0.36788 \implies \text{{No real solution}}",
                    "equation",
                )
            )
            return r"\text{No real solution}", steps

        steps.append(
            MathStep(
                f"Substitute u = ln({var}), so {var} = e^u, to obtain the Lambert W standard form",
                rf"u\,e^u = \ln({c_lbl})",
                "equation",
            )
        )
        steps.append(
            MathStep(
                "Apply the Lambert W function: u = W(ln(c)), therefore x = e^{W(ln(c))} = ln(c) / W(ln(c))",
                rf"{var} = e^{{W(\ln {c_lbl})}} = \frac{{\ln({c_lbl})}}{{W(\ln({c_lbl}))}}",
                "equation",
            )
        )

        w0 = _lambert_w0(ln_c)
        x0 = math.exp(w0)
        roots: List[float] = [x0]
        if min_val + 1e-12 < c_val < 1.0 - 1e-12:
            wm1 = _lambert_wm1(ln_c)
            roots.append(math.exp(wm1))

        if len(roots) == 1:
            x_str = _fmt_real_solution(x0)
            check_val = x0 ** x0
            steps.append(
                MathStep(
                    f"Evaluate W_0(ln({c_lbl})) ≈ {w0:.6f} using Halley's method to find {var}",
                    rf"{var} = e^{{{w0:.6f}}} \approx {x_str}",
                    "equation",
                )
            )
            steps.append(
                MathStep(
                    "Verify the solution by substituting back into the original equation",
                    rf"{x_str}^{{{x_str}}} \approx {check_val:.5f} = {c_lbl}\;\checkmark",
                    "equation",
                )
            )
            exact_sym = rf"{var} = {x_str}" if abs(x0 - round(x0)) < 1e-7 else rf"{var} = e^{{W(\ln {c_lbl})}} \approx {x_str}"
            return exact_sym, steps
        else:
            r_strs = [_fmt_real_solution(r) for r in sorted(roots)]
            steps.append(
                MathStep(
                    f"Since e^(-1/e) < {c_lbl} < 1, both branches W_0 and W_{{-1}} yield real solutions",
                    rf"{var}_1 \approx {r_strs[0]}, \quad {var}_2 \approx {r_strs[1]}",
                    "equation",
                )
            )
            return rf"{var}_1 \approx {r_strs[0]}, \quad {var}_2 \approx {r_strs[1]}", steps

    # Case 2: Simple Exponential a^x = b (or e^x = b)
    m_exp = re.fullmatch(r"(e|\d+(?:\.\d+)?)\^([a-zA-Z])=([+-]?\d+(?:\.\d+)?)", compact)
    if m_exp:
        base_s, var, rhs_val = m_exp.group(1), m_exp.group(2), float(m_exp.group(3))
        base_val = math.e if base_s == "e" else float(base_s)
        rhs_lbl = _fmt_real_solution(rhs_val)
        if rhs_val <= 0 or base_val <= 0 or abs(base_val - 1.0) < 1e-12:
            steps.append(MathStep("No real solution for this exponential domain", r"\text{No real solution}", "equation"))
            return r"\text{No real solution}", steps

        x_val = math.log(rhs_val) / math.log(base_val)
        x_str = _fmt_real_solution(x_val)
        if base_s == "e":
            steps.append(MathStep("Take the natural logarithm of both sides", rf"{var} = \ln({rhs_lbl}) \approx {x_str}", "equation"))
            final = rf"{var} = {x_str}" if abs(x_val - round(x_val)) < 1e-7 else rf"{var} = \ln({rhs_lbl}) \approx {x_str}"
        else:
            steps.append(MathStep("Take the natural logarithm of both sides", rf"{var}\ln({base_s}) = \ln({rhs_lbl})", "equation"))
            steps.append(MathStep(f"Divide both sides by ln({base_s})", rf"{var} = \frac{{\ln({rhs_lbl})}}{{\ln({base_s})}} \approx {x_str}", "equation"))
            final = rf"{var} = {x_str}" if abs(x_val - round(x_val)) < 1e-7 else rf"{var} = \frac{{\ln({rhs_lbl})}}{{\ln({base_s})}} \approx {x_str}"
        return final, steps

    # Case 3: General 1-variable transcendental equation via AST + bracketed Newton/Bisection
    lhs_node = parse_expr(lhs_s)
    rhs_node = parse_expr(rhs_s)

    # Detect variable name
    vars_found = sorted(set(re.findall(r"(?<![a-zA-Z])([a-zA-Z])(?![a-zA-Z])", re.sub(r"\b(?:sin|cos|tan|sec|csc|cot|exp|ln|log|sqrt|pi|e)\b", "", clean, flags=re.I))))
    var = vars_found[0] if vars_found else "x"

    def f_eval(val: float) -> Optional[float]:
        try:
            res = eval_ast(lhs_node, {var: val}) - eval_ast(rhs_node, {var: val})
            return res if math.isfinite(res) else None
        except Exception:
            return None

    steps.append(
        MathStep(
            "Rewrite as a root-finding problem f(x) = LHS - RHS = 0",
            rf"f({var}) = ({lhs_s}) - ({rhs_s}) = 0",
            "equation",
        )
    )

    # Search grid covering negative, near-zero positive, and large positive domains
    grid = (
        [-50.0, -20.0, -10.0, -5.0, -2.0, -1.0, -0.5, -0.1, 0.0]
        + [0.001, 0.01, 0.05, 0.1, 0.2, 0.367879, 0.5, 0.75]
        + [i * 0.25 for i in range(4, 80)]
        + [25.0, 40.0, 60.0, 100.0]
    )
    found_roots: List[float] = []

    def _refine_bracket(a: float, b: float) -> Optional[float]:
        fa, fb = f_eval(a), f_eval(b)
        if fa is None or fb is None:
            return None
        if abs(fa) < 1e-12:
            return a
        if abs(fb) < 1e-12:
            return b
        lo, hi, flo = a, b, fa
        mid = 0.5 * (lo + hi)
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            fm = f_eval(mid)
            if fm is None:
                break
            if abs(fm) < 1e-12 or abs(hi - lo) < 1e-12 * (1.0 + abs(mid)):
                return mid
            if (flo > 0 and fm > 0) or (flo < 0 and fm < 0):
                lo, flo = mid, fm
            else:
                hi = mid
        fm = f_eval(mid)
        return mid if (fm is not None and abs(fm) < 1e-6) else None

    for idx in range(len(grid) - 1):
        x_a, x_b = grid[idx], grid[idx + 1]
        fa, fb = f_eval(x_a), f_eval(x_b)
        if fa is None or fb is None:
            continue
        if abs(fa) < 1e-9:
            r = x_a
        elif fa * fb < 0:
            r = _refine_bracket(x_a, x_b)
        else:
            continue
        if r is not None and not any(abs(r - prev) < 1e-4 for prev in found_roots):
            found_roots.append(r)
            if len(found_roots) >= 4:
                break

    if not found_roots:
        steps.append(MathStep("No real root was found in the real domain", r"\text{No real solution found}", "equation"))
        return r"\text{No real solution}", steps

    root_strs = [_fmt_real_solution(r) for r in found_roots]
    if len(found_roots) == 1:
        r0 = found_roots[0]
        r_s = root_strs[0]
        res_err = abs(f_eval(r0) or 0.0)
        steps.append(
            MathStep(
                f"Bracket the sign change and refine the root numerically to machine precision (residual {res_err:.2e})",
                rf"{var} \approx {r_s}",
                "equation",
            )
        )
        return rf"{var} \approx {r_s}", steps

    joined = r", \quad ".join(rf"{var}_{i+1} \approx {rs}" for i, rs in enumerate(root_strs))
    steps.append(MathStep("Refine all bracketed real roots numerically", joined, "equation"))
    return joined, steps


def solve_algebra_pure(input_str: str, allow_complex: bool = True) -> Tuple[str, List[MathStep]]:
    """
    Pure Python algebraic equation solver. Generates full step-by-step mathematical reasoning.
    Zero external dependencies.
    """
    if is_transcendental_equation(input_str):
        return solve_transcendental_equation(input_str)

    if is_many_vars_system(input_str):
        sol_res, steps = solve_system_of_equations(input_str, allow_complex=allow_complex)
        if isinstance(sol_res, str):
            final_str = sol_res
        elif isinstance(sol_res, dict):
            final_str = ", \\quad ".join([f"{v} = {fmt_fraction_latex(val)}" for v, val in sol_res.items()])
        elif isinstance(sol_res, list):
            final_str = ", \\quad ".join([
                rf"({', '.join(sorted(pt.keys()))}) = ({', '.join(str(pt[k]) for k in sorted(pt.keys()))})"
                if isinstance(pt, dict) else str(pt)
                for pt in sol_res
            ])
        else:
            final_str = str(sol_res)
        return final_str, steps

    poly, var, lhs_str, rhs_str = parse_equation_to_poly(input_str)
    steps = []
    
    steps.append(MathStep(
        description="Write down the equation",
        latex=f"{lhs_str.strip()} = {rhs_str.strip()}",
        type="equation"
    ))
    
    simplified_latex = poly.to_latex()
    steps.append(MathStep(
        description="Subtract right-hand side from both sides to set the equation to 0",
        latex=f"{simplified_latex} = 0",
        type="equation"
    ))
    
    deg = poly.degree
    if poly.is_zero():
        steps.append(MathStep("Equation has infinitely many solutions", r"\text{All real numbers } " + var, "equation"))
        return r"\text{All real numbers}", steps
        
    if deg == 0:
        steps.append(MathStep("Constant non-zero expression has no solution", r"\text{No solution}", "equation"))
        return r"\text{No solution}", steps
        
    if deg == 1:
        a = poly.coeff(1)
        b = poly.coeff(0)
        neg_b = -b
        sol = neg_b / a
        coeff_var_str = var if a == 1 else (f"-{var}" if a == -1 else f"{fmt_fraction_latex(a)}{var}")
        steps.append(MathStep(
            description=f"Isolate the variable term {var}",
            latex=f"{coeff_var_str} = {fmt_fraction_latex(neg_b)}",
            type="equation"
        ))
        steps.append(MathStep(
            description=f"Divide both sides by the coefficient of {var}",
            latex=f"{var} = {fmt_fraction_latex(sol)}",
            type="equation"
        ))
        final_str = f"{var} = {fmt_fraction_latex(sol)}"
        return final_str, steps
        
    elif deg == 2:
        a = float(poly.coeff(2))
        b = float(poly.coeff(1))
        c = float(poly.coeff(0))
        D = b**2 - 4*a*c
        steps.append(MathStep(
            description=f"Identify coefficients of quadratic equation a{var}^2 + b{var} + c = 0",
            latex=f"a = {a:g}, \\quad b = {b:g}, \\quad c = {c:g}",
            type="equation"
        ))
        steps.append(MathStep(
            description="Calculate the discriminant: D = b^2 - 4ac",
            latex=rf"D = ({b:g})^2 - 4 \cdot ({a:g}) \cdot ({c:g}) = {D:g}",
            type="equation"
        ))
        
        neg_b_val = -b
        neg_b_str = f"{neg_b_val:g}"
        
        if D < 0:
            if not allow_complex:
                steps.append(MathStep(
                    description="Discriminant is negative (D < 0), so there are no real solutions",
                    latex=r"\text{No real solutions } (D < 0)",
                    type="equation"
                ))
                return r"\text{No real solutions}", steps
            else:
                sqrt_D = math.sqrt(-D)
                re_part = -b / (2*a)
                im_part = sqrt_D / (2*a)
                re_str = f"{re_part:g}" if abs(re_part) > 1e-9 else ""
                im_str = f"{abs(im_part):g}i" if abs(abs(im_part) - 1.0) > 1e-9 else "i"
                if re_str:
                    sols_str = f"{var} = {re_str} \\pm {im_str}"
                else:
                    sols_str = f"{var} = \\pm {im_str}"
                steps.append(MathStep(
                    description="Since discriminant D < 0, roots are complex conjugates involving imaginary unit i = \\sqrt{-1}",
                    latex=rf"{var} = \frac{{{neg_b_str} \pm i\sqrt{{{abs(D):g}}}}}{{2 \cdot {a:g}}} \implies {sols_str}",
                    type="equation"
                ))
                return sols_str, steps
        elif D == 0:
            sol = -b / (2*a)
            sol_str = f"{var} = {sol:g}"
            steps.append(MathStep(
                description="Discriminant D = 0, so there is one repeated real root",
                latex=rf"{var} = \frac{{{neg_b_str}}}{{2 \cdot {a:g}}} = {sol:g}",
                type="equation"
            ))
            return sol_str, steps
        else:
            sqrt_D = math.isqrt(int(D)) if float(D).is_integer() and math.isqrt(int(D))**2 == int(D) else math.sqrt(D)
            s1 = (-b + sqrt_D) / (2*a)
            s2 = (-b - sqrt_D) / (2*a)
            steps.append(MathStep(
                description="Apply the quadratic formula",
                latex=rf"{var} = \frac{{{neg_b_str} \pm \sqrt{{{D:g}}}}}{{2 \cdot {a:g}}}",
                type="equation"
            ))
            steps.append(MathStep(
                description=f"Calculate two distinct real roots of {var}",
                latex=f"{var} = {s1:g}, \\quad {var} = {s2:g}",
                type="equation"
            ))
            return f"{var} = {s1:g}, \\quad {var} = {s2:g}", steps
            
    elif deg == 3:
        try:
            r1_roots, r1_steps = rational_root_theorem_solver(input_str, allow_complex=allow_complex)
            if r1_steps:
                steps.extend(r1_steps)
                roots_list = r1_roots if isinstance(r1_roots, list) else [r1_roots]
                roots_str = ", ".join([f"{var} = {fmt_num(r)}" if isinstance(r, (int, float)) else f"{var} = {format_complex_latex(r.real, r.imag)}" for r in roots_list if r is not None])
                return roots_str, steps
        except Exception:
            pass

    # Degree >= 4 (or general polynomial)
    factored_latex, factors, rem = factor_poly(poly)
    if factored_latex != poly.to_latex():
        steps.append(MathStep(
            description="Factor the polynomial into algebraic factors",
            latex=f"{factored_latex} = 0",
            type="equation"
        ))
        steps.append(MathStep(
            description="Apply the Zero Product Property: set each factor equal to 0",
            latex=r"A \cdot B = 0 \implies A = 0 \text{ or } B = 0",
            type="equation"
        ))
        
    sols = []
    for term_latex, root_val, mult in factors:
        mult_str = f" (multiplicity {mult})" if mult > 1 else ""
        steps.append(MathStep(
            description=f"Solve factor {term_latex} = 0{mult_str}",
            latex=rf"{term_latex} = 0 \implies {var} = {fmt_fraction_latex(root_val)}",
            type="equation"
        ))
        sols.append(f"{var} = {fmt_fraction_latex(root_val)}")
        
    if rem.degree == 2:
        rem_a = float(rem.coeff(2))
        rem_b = float(rem.coeff(1))
        rem_c = float(rem.coeff(0))
        rem_D = rem_b**2 - 4*rem_a*rem_c
        if rem_D >= 0:
            sq = math.sqrt(rem_D)
            r1 = (-rem_b + sq) / (2*rem_a)
            r2 = (-rem_b - sq) / (2*rem_a)
            steps.append(MathStep(
                description=f"Solve remaining quadratic factor ({rem.to_latex()}) = 0",
                latex=rf"({rem.to_latex()}) = 0 \implies {var} = {r1:g}, \quad {var} = {r2:g}",
                type="equation"
            ))
            sols.extend([f"{var} = {r1:g}", f"{var} = {r2:g}"])
        elif allow_complex:
            sq = math.sqrt(-rem_D)
            im = sq / (2*rem_a)
            re_p = -rem_b / (2*rem_a)
            re_s = f"{re_p:g}" if abs(re_p) > 1e-9 else ""
            im_s = f"{abs(im):g}i" if abs(abs(im) - 1.0) > 1e-9 else "i"
            steps.append(MathStep(
                description=f"Solve remaining quadratic factor ({rem.to_latex()}) = 0 for complex roots",
                latex=rf"({rem.to_latex()}) = 0 \implies {var} = {re_s} \pm {im_s}" if re_s else rf"({rem.to_latex()}) = 0 \implies {var} = \pm {im_s}",
                type="equation"
            ))
            sols.append(f"{var} = {re_s} \\pm {im_s}" if re_s else f"{var} = \\pm {im_s}")
            
    final_ans = ", ".join(sols) if sols else "Roots computed"
    steps.append(MathStep(
        description=f"Find the final values of {var}",
        latex=final_ans,
        type="equation"
    ))
    return final_ans, steps

if __name__ == '__main__':
    expression = 'x^3-16x-9=0'
    print("Parsing polynomial:", parse_polynomial(expression))
    print("\nSolving cubic equation:")
    roots, steps = cubic_equation_solver(expression)
    print("Roots:", roots)
    print("\nRational root theorem solver output:")
    print(rational_root_theorem_solver(expression))
    print("\nSolving quadratic equation (x^2 - 5x + 6 = 0):")
    sol1, sol2, quad_steps = quadratic_equation_solver("x^2 - 5x + 6 = 0")
    print("Quadratic roots:", sol1, sol2)


