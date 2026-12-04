import re
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import sympy as sp

from .formulas import FORMULA_DB, PhysicsFormula
from .units import VAR_DIMENSIONS, convert_to_si

try:
    from ..word_problem.number_translator import translate_words_to_numbers
except Exception:
    def translate_words_to_numbers(text: str) -> str:
        return text


@dataclass
class ExtractedQuantity:
    var: str
    raw_value: float
    raw_unit: str
    si_value: float
    si_unit: str
    source_phrase: str


@dataclass
class SolvedFormulaStep:
    formula: PhysicsFormula
    target_var: str
    symbolic_solution_latex: str
    numeric_value: float
    unit: str
    dim_ok: bool
    dim_explanation: str


_TARGET_KEYWORDS: List[Tuple[str, str]] = [
    ("elastic potential energy", "PE"),
    ("rotational kinetic energy", "KE"),
    ("kinetic energy", "KE"),
    ("potential energy", "PE"),
    ("centripetal force", "F"),
    ("centripetal acceleration", "a"),
    ("angular acceleration", "alpha"),
    ("initial angular velocity", "omega0"),
    ("angular velocity", "omega"),
    ("moment of inertia", "Irot"),
    ("spring constant", "k"),
    ("wavelength", "lam"),
    ("frequency", "freq"),
    ("period", "T_per"),
    ("torque", "tau"),
    ("density", "rho"),
    ("pressure", "P_pres"),
    ("impulse", "J_imp"),
    ("electric charge", "q_chg"),
    ("charge", "q_chg"),
    ("weight", "F"),
    ("final velocity", "v"),
    ("final speed", "v"),
    ("initial velocity", "v0"),
    ("velocity", "v"),
    ("speed", "v"),
    ("acceleration", "a"),
    ("displacement", "x"),
    ("distance", "x"),
    ("how far", "x"),
    ("stretch", "x"),
    ("compress", "x"),
    ("height", "h"),
    ("how high", "h"),
    ("radius", "r"),
    ("volume", "V_vol"),
    ("area", "area"),
    ("time", "t"),
    ("how long", "t"),
    ("mass", "m"),
    ("force", "F"),
    ("momentum", "p"),
    ("work", "W"),
    ("power", "P"),
    ("voltage", "V"),
    ("current", "I"),
    ("resistance", "R"),
]


def _extract_quantities_and_target(text: str) -> Tuple[Dict[str, ExtractedQuantity], Optional[str]]:
    text = translate_words_to_numbers(text)
    lower = text.lower()
    knowns: Dict[str, ExtractedQuantity] = {}

    # Implicit initial/final conditions
    if any(p in lower for p in ("starts from rest", "from rest", "initially at rest", "dropped")):
        knowns["v0"] = ExtractedQuantity("v0", 0.0, "m/s", 0.0, "m/s", "starts from rest -> v0 = 0")
    if any(p in lower for p in ("comes to a stop", "comes to rest", "stops")):
        knowns["v"] = ExtractedQuantity("v", 0.0, "m/s", 0.0, "m/s", "comes to rest -> v = 0")
    if any(p in lower for p in ("dropped", "free fall", "falls freely")):
        knowns["a"] = ExtractedQuantity("a", 9.81, "m/s^2", 9.81, "m/s^2", "free fall -> a = 9.81 m/s^2")
    if any(p in lower for p in ("weight", "gravity", "gravitational", "on earth")):
        knowns["g"] = ExtractedQuantity("g", 9.81, "m/s^2", 9.81, "m/s^2", "Earth gravity -> g = 9.81 m/s^2")

    # Match "<context> <number> <unit>" and "<var> = <number> <unit>"
    unit_regex = (
        r"(m/s\^2|m/s2|m/s²|km/h|kph|mph|m/s|kg\*m/s|kg\*m\^2|rad/s\^2|rad/s|N/m|N\*m|"
        r"kg/m\^3|g/cm\^3|m\^3|m3|m\^2|m2|cm\^2|"
        r"kilometers|kilometer|meters|meter|seconds|second|minutes|minute|hours|hour|"
        r"newtons|newton|joules|joule|watts|watt|grams|volts|volt|amps|amp|ohms|ohm|hertz|"
        r"pascals|pascal|kpa|pa|atm|liters|liter|coulombs|coulomb|"
        r"km|cm|mm|mi|ft|ms|min|hr|kg|kn|kj|kw|khz|hz|ml|l|m|s|h|g|n|j|w|v|a|c|ω)"
    )

    # Explicit equations like v0 = 10 m/s, a = 2 m/s^2, m = 5 kg
    for m in re.finditer(rf"\b(v0|v_0|v|a|t|x|d|h|r|m|F|KE|PE|W|P|p|V|I|R|k|freq|lam|omega0|omega|alpha|Irot|tau)\s*=\s*(-?\d+(?:\.\d+)?)\s*{unit_regex}?", text):
        raw_var = m.group(1)
        var = {"v_0": "v0", "d": "x"}.get(raw_var, raw_var)
        val = float(m.group(2))
        unit = (m.group(3) or VAR_DIMENSIONS.get(var, (None, "", ""))[1])
        si_val, si_unit, _ = convert_to_si(val, unit)
        knowns[var] = ExtractedQuantity(var, val, unit, si_val, si_unit, m.group(0))

    # Contextual number + unit extraction
    for m in re.finditer(rf"(-?\d+(?:\.\d+)?)\s*{unit_regex}\b", text, re.IGNORECASE):
        val = float(m.group(1))
        unit = m.group(2)
        si_val, si_unit, _ = convert_to_si(val, unit)
        start = max(0, m.start() - 45)
        ctx = lower[start:m.end() + 20]

        var = None
        if si_unit == "m/s":
            if any(w in ctx for w in ("initial", "starts", "begins")) and "v0" not in knowns:
                var = "v0"
            elif "v" not in knowns:
                var = "v"
            elif "v0" not in knowns:
                var = "v0"
        elif si_unit == "m/s^2":
            var = "a"
        elif si_unit == "s":
            var = "t"
        elif si_unit == "m":
            if any(w in ctx for w in ("height", "high", "drop", "cliff", "tower")):
                var = "h" if ("potential" in lower or "pe" in lower) else "x"
            elif any(w in ctx for w in ("wavelength", "wave")):
                var = "lam"
            elif any(w in ctx for w in ("radius", "circle", "circular")):
                var = "r"
            else:
                var = "x"
        elif si_unit == "Hz":
            var = "freq"
        elif si_unit == "rad/s":
            if any(w in ctx for w in ("initial", "starts")) and "omega0" not in knowns:
                var = "omega0"
            else:
                var = "omega"
        elif si_unit == "rad/s^2":
            var = "alpha"
        elif si_unit == "N/m":
            var = "k"
        elif si_unit == "kg*m^2":
            var = "Irot"
        elif si_unit == "N*m":
            var = "tau"
        elif si_unit == "kg":
            var = "m"
        elif si_unit == "N":
            var = "F"
        elif si_unit == "J":
            if "kinetic" in ctx:
                var = "KE"
            elif "potential" in ctx:
                var = "PE"
            else:
                var = "W"
        elif si_unit == "W":
            var = "P"
        elif si_unit == "V":
            var = "V"
        elif si_unit == "A":
            var = "I"
        elif si_unit == "ohm":
            var = "R"
        elif si_unit == "m^2":
            var = "area"
        elif si_unit == "m^3":
            var = "V_vol"
        elif si_unit == "kg/m^3":
            var = "rho"
        elif si_unit == "Pa":
            var = "P_pres"
        elif si_unit == "C":
            var = "q_chg"

        if var and var not in knowns:
            knowns[var] = ExtractedQuantity(var, val, unit, si_val, si_unit, m.group(0))

    # Determine target variable from question phrase
    target: Optional[str] = None
    # Check after question cues first ('find', 'what is', 'calculate', 'determine', '?')
    q_match = re.search(r"(?:find|calculate|determine|compute|what\s+is|what's|how\s+far|how\s+long|how\s+fast|how\s+high)(.*)$", lower)
    search_region = q_match.group(0) if q_match else lower
    for kw, var in _TARGET_KEYWORDS:
        if kw in search_region and var not in knowns:
            target = var
            break
    if target is None:
        for kw, var in _TARGET_KEYWORDS:
            if kw in lower and var not in knowns:
                target = var
                break
    # Fallback: pick missing variable from explicit symbol question "find v"
    if target is None:
        sym_m = re.search(r"(?:find|solve for|calculate)\s+(v0|v|a|t|x|h|r|m|F|KE|PE|W|P|p|V|I|R)\b", text)
        if sym_m:
            target = sym_m.group(1)

    # If the question asks for final velocity 'v' and we only extracted one velocity into 'v',
    # that given velocity is actually the initial velocity 'v0'.
    if target == "v" and "v" in knowns and "v0" not in knowns:
        q_v = knowns.pop("v")
        knowns["v0"] = ExtractedQuantity("v0", q_v.raw_value, q_v.raw_unit, q_v.si_value, q_v.si_unit, q_v.source_phrase)

    return knowns, target


def _solve_formula_symbolically(formula: PhysicsFormula, target_var: str, known_vals: Dict[str, float]) -> SolvedFormulaStep:
    sym_map = {v: sp.Symbol(v, real=True) for v in formula.variables}
    lhs_str, rhs_str = formula.equation_str.split("=")
    eq = sp.Eq(sp.sympify(lhs_str, locals=sym_map), sp.sympify(rhs_str, locals=sym_map))
    target_sym = sym_map[target_var]
    sols = sp.solve(eq, target_sym)
    if not sols:
        raise ValueError(f"Could not rearrange {formula.equation_str} for {target_var}")

    subs = {sym_map[k]: sp.Float(known_vals[k]) for k in formula.variables if k != target_var and k in known_vals}
    numeric_candidates = []
    chosen_sym = sols[0]
    for s in sols:
        val_expr = s.subs(subs)
        try:
            val_f = float(sp.N(val_expr))
            numeric_candidates.append((s, val_f))
        except Exception:
            continue

    if not numeric_candidates:
        raise ValueError(f"Non-real or underdetermined solution for {target_var}")

    # Physical sign selection: time, mass, kinetic energy, radius >= 0
    chosen_sym, chosen_val = numeric_candidates[0]
    if target_var in ("t", "m", "KE", "r", "v") and len(numeric_candidates) > 1:
        non_neg = [pair for pair in numeric_candidates if pair[1] >= 0]
        if non_neg:
            chosen_sym, chosen_val = non_neg[0]

    dim_ok, dim_msg = formula.dim_check({})
    unit = VAR_DIMENSIONS.get(target_var, (None, "", ""))[1]
    sym_latex = f"{sp.latex(target_sym)} = {sp.latex(chosen_sym)}"
    return SolvedFormulaStep(
        formula=formula,
        target_var=target_var,
        symbolic_solution_latex=sym_latex,
        numeric_value=round(chosen_val, 4),
        unit=unit,
        dim_ok=dim_ok,
        dim_explanation=dim_msg,
    )


def _select_formula_chain(known_vars: set[str], target_var: str, text_lower: str) -> Optional[List[Tuple[PhysicsFormula, str]]]:
    """BFS over formula database to find shortest 1-step or 2-step derivation to target_var."""
    # Prefer formulas matching topic hints when multiple 1-step paths exist
    scored_formulas = sorted(
        FORMULA_DB,
        key=lambda f: (
            0 if any(w in text_lower for w in f.domain_topic.lower().split()) else 1,
            len(f.variables),
        ),
    )

    queue = deque([(frozenset(known_vars), [])])
    visited = {frozenset(known_vars)}

    while queue:
        cur_known, chain = queue.popleft()
        if target_var in cur_known:
            return chain
        if len(chain) >= 3:
            continue
        for f in scored_formulas:
            f_vars = set(f.variables)
            missing = f_vars - cur_known
            if len(missing) == 1:
                new_var = next(iter(missing))
                nxt_state = cur_known | {new_var}
                nxt_chain = chain + [(f, new_var)]
                if new_var == target_var:
                    return nxt_chain
                if nxt_state not in visited:
                    visited.add(nxt_state)
                    queue.append((nxt_state, nxt_chain))
    return None
