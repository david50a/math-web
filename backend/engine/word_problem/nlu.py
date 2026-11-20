import re
import os
import json
import httpx
from typing import Dict, Any, List, Optional
try:
    import dotenv
    # Load .env from backend/.env
    _backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    dotenv.load_dotenv(os.path.join(_backend_dir, ".env"))
except Exception:
    pass
from .models import Entity, ProblemVariable

class NLUResult:
    def __init__(
        self,
        raw_text: str,
        entities: List[Dict[str, Any]],
        quantities: List[Dict[str, Any]],
        relations: List[Dict[str, Any]],
        question_targets: List[str],
        detected_category: str,
        detected_subcategory: str,
        llm_enhanced: bool = False,
        raw_llm_response: Optional[str] = None,
        llm_data: Optional[Dict[str, Any]] = None
    ):
        self.raw_text = raw_text
        self.entities = entities
        self.quantities = quantities
        self.relations = relations
        self.question_targets = question_targets
        self.detected_category = detected_category
        self.detected_subcategory = detected_subcategory
        self.llm_enhanced = llm_enhanced
        self.raw_llm_response = raw_llm_response
        self.llm_data = llm_data

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_text": self.raw_text,
            "entities": self.entities,
            "quantities": self.quantities,
            "relations": self.relations,
            "question_targets": self.question_targets,
            "detected_category": self.detected_category,
            "detected_subcategory": self.detected_subcategory,
            "llm_enhanced": self.llm_enhanced,
            "raw_llm_response": self.raw_llm_response,
            "llm_data": self.llm_data
        }



# Rule-Based NLU Engine


UNIT_MAP = {
    "mph": "miles/hour",
    "km/h": "km/hour",
    "kmh": "km/hour",
    "kph": "km/hour",
    "m/s": "meters/second",
    "miles": "miles",
    "mile": "miles",
    "km": "km",
    "kilometers": "km",
    "m": "meters",
    "meter": "meters",
    "meters": "meters",
    "cm": "cm",
    "centimeters": "cm",
    "ft": "feet",
    "feet": "feet",
    "foot": "feet",
    "in": "inches",
    "inch": "inches",
    "inches": "inches",
    "hr": "hours",
    "hrs": "hours",
    "hour": "hours",
    "hours": "hours",
    "min": "minutes",
    "mins": "minutes",
    "minute": "minutes",
    "minutes": "minutes",
    "sec": "seconds",
    "seconds": "seconds",
    "second": "seconds",
    "days": "days",
    "day": "days",
    "percent": "%",
    "%": "%",
    "dollars": "USD",
    "dollar": "USD",
    "$": "USD",
    "usd": "USD",
    "euros": "EUR",
    "euro": "EUR",
    "€": "EUR",
    "eur": "EUR",
    "pounds": "GBP",
    "pound": "GBP",
    "£": "GBP",
    "gbp": "GBP",
    "shekels": "ILS",
    "shekel": "ILS",
    "₪": "ILS",
    "ils": "ILS",
    "sq meters": "sq meters",
    "square meters": "sq meters",
    "sq m": "sq meters",
    "m^2": "sq meters",
    "m²": "sq meters",
    "sq feet": "sq feet",
    "square feet": "sq feet",
    "sq ft": "sq feet",
    "ft^2": "sq feet",
    "ft²": "sq feet",
    "sq cm": "sq cm",
    "square centimeters": "sq cm",
    "cm^2": "sq cm",
    "cm²": "sq cm",
    "sq inches": "sq inches",
    "square inches": "sq inches",
    "sq in": "sq inches",
    "in^2": "sq inches",
    "in²": "sq inches",
    "sq yards": "sq yards",
    "square yards": "sq yards",
    "yards": "yards",
    "yard": "yards",
    "yd": "yards",
    "yds": "yards",
    "liters": "liters",
    "litres": "liters",
    "l": "liters",
    "gallons": "gallons",
    "years": "years",
    "year": "years",
    "kg": "kg",
    "kilograms": "kg",
    "kilogram": "kg",
    "g": "grams",
    "grams": "grams",
    "gram": "grams",
    "lbs": "lbs",
    "pounds": "lbs",
    "newtons": "N",
    "newton": "N",
    "n": "N",
    "joules": "J",
    "joule": "J",
    "j": "J",
    "watts": "W",
    "watt": "W",
    "w": "W",
    "m/s": "m/s",
    "m/s^2": "m/s²",
    "m/s²": "m/s²",
    "ft/s": "ft/s",
    "ft/s^2": "ft/s²",
    "cu cm": "cm³",
    "cm^3": "cm³",
    "cm³": "cm³",
    "cu m": "m³",
    "m^3": "m³",
    "m³": "m³",
    "deg": "deg",
    "degree": "deg",
    "degrees": "deg",
    "°": "deg",
    "angle": "deg",
    "rad": "rad",
    "radians": "rad",
    "radian": "rad",
}

QUANTITY_REGEX = re.compile(
    r'(?P<number>[+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*'
    r'(?P<unit>(?:mph|km/h|kmh|kph|m/s\^2|m/s²|ft/s\^2|ft/s|m/s|sq\s*meters?|square\s*meters?|sq\s*m|m\^2|m²|sq\s*feet|square\s*feet|sq\s*ft|ft\^2|ft²|sq\s*cm|square\s*centimeters?|cm\^2|cm²|sq\s*inches?|square\s*inches?|sq\s*in|in\^2|in²|sq\s*yards?|square\s*yards?|cm\^3|cm³|m\^3|m³|kilometers?|km|centimeters?|cm|millimeters?|mm|meters?|miles?|mi|inches?|in|feet|foot|ft|yards?|yds?|yd|minutes?|mins?|min|seconds?|secs?|sec|hours?|hrs?|hr|days?|liters?|litres?|gallons?|years?|year|kg|kilograms?|grams?|g|lbs?|newtons?|n|joules?|j|watts?|w|dollars?|euros?|pounds?|shekels?|percent|degrees?|deg|°|radians?|rad|angle)\b|\%)?',
    re.IGNORECASE
)

CURRENCY_PREFIX_REGEX = re.compile(r'([$€£₪₹])\s*(?P<number>\d+(?:\.\d+)?)')
CURRENCY_CODE_MAP = {
    '$': 'USD',
    '€': 'EUR',
    '£': 'GBP',
    '₪': 'ILS',
    '₹': 'INR'
}

def extract_rule_quantities(text: str) -> List[Dict[str, Any]]:
    from .number_translator import translate_words_to_numbers
    text = translate_words_to_numbers(text)
    quantities = []
    
    # Currency prefix symbols ($X, €X, £X, ₪X)
    for m in CURRENCY_PREFIX_REGEX.finditer(text):
        val = float(m.group("number"))
        sym = m.group(1)
        curr_code = CURRENCY_CODE_MAP.get(sym, "USD")
        quantities.append({
            "value": val,
            "unit": curr_code,
            "currency_symbol": sym,
            "raw": m.group(0),
            "start": m.start(),
            "end": m.end()
        })
        
    for m in QUANTITY_REGEX.finditer(text):
        # Avoid overlapping with currency match
        if m.start() > 0 and text[m.start()-1] in ['$','€','£','₪','₹']:
            continue
        try:
            val = float(m.group("number"))
            unit_raw = m.group("unit")
            unit_norm = UNIT_MAP.get(unit_raw.lower(), unit_raw) if unit_raw else None
            
            # Context around the number
            ctx_start = max(0, m.start() - 25)
            ctx_end = min(len(text), m.end() + 25)
            context = text[ctx_start:ctx_end].strip()

            if not unit_norm:
                after_match = text[m.end():min(len(text), m.end()+20)].lower()
                before_match = text[max(0, m.start()-20):m.start()].lower()
                if any(w in after_match for w in ["angle", "deg", "degree", "°"]) or any(w in before_match for w in ["angle of", "angle ", "elevation of", "depression of"]):
                    unit_norm = "deg"
            
            quantities.append({
                "value": val,
                "unit": unit_norm,
                "raw": m.group(0).strip(),
                "context": context
            })
        except ValueError:
            continue
            
    return quantities

def extract_rule_entities(text: str) -> List[Dict[str, Any]]:
    entities = []
    t_lower = text.lower()
    
    # Vehicles & Actors
    for v in ["first train", "second train", "train a", "train b", "train", "car", "cyclist", "bus", "boat", "plane"]:
        if re.search(r'\b' + re.escape(v) + r'\b', t_lower):
            entities.append({"name": v.title(), "category": "vehicle_actor"})
            
    # Geometric Shapes & 3D Solids
    for s in ["open-topped box", "open top box", "box", "container", "square base", "right triangle", "triangle", "rectangle", "rectangular garden", "garden", "field", "circle", "cylinder", "cone", "sphere", "ladder", "wall"]:
        if re.search(r'\b' + re.escape(s) + r'\b', t_lower):
            category = "solid_geometry" if s in ["open-topped box", "open top box", "box", "container", "square base", "cylinder", "cone", "sphere"] else "geometric_shape"
            entities.append({"name": s.title(), "category": category})
            
    # Economic / Objects
    for item in ["ticket", "tickets", "coin", "coins", "dimes", "nickels", "quarters", "adult", "child", "pipe", "tank", "cistern"]:
        if re.search(r'\b' + re.escape(item) + r'\b', t_lower):
            entities.append({"name": item.title(), "category": "object"})
            
    # Persons / Names
    for p in ["alice", "bob", "john", "mary", "father", "son", "mother", "daughter"]:
        if re.search(r'\b' + re.escape(p) + r'\b', t_lower):
            entities.append({"name": p.title(), "category": "person"})

    # Numbers & Quantities
    if any(k in t_lower for k in ["two numbers", "2 numbers", "numbers", "first number", "second number", "pair of numbers"]):
        entities.append({"name": "First Number (x)", "category": "number"})
        entities.append({"name": "Second Number (y)", "category": "number"})
            
    return entities

def extract_rule_targets(text: str) -> List[str]:
    targets = []
    t_lower = text.lower()
    
    # Common questions
    patterns = [
        (r'when\s+will.*catch\s+up', "catch_up_time"),
        (r'how\s+long\s+will\s+it\s+take', "time_elapsed"),
        (r'what\s+is\s+the\s+length\s+of\s+the\s+other\s+leg', "other_leg"),
        (r'find\s+its\s+length\s+and\s+width', "length_and_width"),
        (r'find\s+the\s+length', "length"),
        (r'find\s+the\s+width', "width"),
        (r'find\s+the\s+area', "area"),
        (r'what\s+is\s+the\s+hypotenuse', "hypotenuse"),
        (r'how\s+many\s+tickets', "ticket_count"),
        (r'how\s+many\s+hours', "hours_needed"),
        (r'find\s+the\s+speed', "speed"),
        (r'find\s+the\s+numbers?', "numbers"),
        (r'(?:find|what\s+are)\s+the\s+dimensions', "dimensions"),
        (r'side\s+length\s+of\s+the\s+base', "base_side_length"),
        (r'maximum\s+volume', "maximum_volume"),
        (r'whose\s+product\s+is\s+(?:minimal|maximal|minimum|maximum)', "extremum_product_numbers"),
        (r'product\s+is\s+(?:minimal|maximal|minimum|maximum)', "extremum_product_numbers"),
        (r'find\s+the\s+(?:two\s+)?numbers?', "two_numbers"),
        (r'maximum\s+height', "maximum_height"),
        (r'time.*(?:hit|reach)\s+(?:the\s+)?ground', "landing_time"),
        (r'simple\s+interest', "simple_interest"),
        (r'compound\s+interest', "compound_interest"),
        (r'how\s+much\s+(?:did\s+he\s+)?invest', "investment_amounts"),
        (r'final\s+price', "final_price"),
        (r'equation\s+of\s+the\s+tangent', "tangent_equation"),
        (r'tangent\s+line', "tangent_line"),
        (r'rate\s+of\s+change', "rate_of_change"),
        (r'derivative', "derivative"),
        (r'common\s+difference', "common_difference"),
        (r'common\s+ratio', "common_ratio"),
        (r'sum\s+of\s+the\s+(?:first\s+)?\d+\s+terms', "sum_of_terms"),
        (r'infinite\s+(?:geometric\s+)?series', "infinite_sum"),
        (r'consecutive\s+(?:odd\s+|even\s+)?integers?', "consecutive_integers"),
        (r'two-digit\s+number', "two_digit_number"),
        (r'solve\s+for\s+([a-zA-Z])', "solve_variable"),
    ]
    
    for pat, tgt in patterns:
        if re.search(pat, t_lower):
            targets.append(tgt)
            
    if not targets:
        # Fallback question detection
        q_match = re.search(r'(?:find|what\s+is|how\s+many|calculate|determine)\s+([^?.!,]+)', t_lower)
        if q_match:
            targets.append(q_match.group(1).strip())
        else:
            targets.append("unknown_value")
            
    return targets



# Local LLM Integration (Ollama / Fallbacks)


NLU_SYSTEM_PROMPT = """You are a rigorous Natural Language Understanding module for a mathematical word problem solving architecture.
Analyze the user's question and output a single JSON object with the following schema:
{
  "category": "algebra | geometry | linear_system | quadratic | optimization | physics | finance | sequences | calculus | percentage | number_theory | motion | work_rate | general_algebra",
  "subcategory": "string (e.g. catch_up, pythagorean, discount_and_tax, simple_interest, dual_investment, perimeter_and_area, combined_work, ticket_system, projectile_motion, consecutive_integers, circle_mensuration, cylinder_volume_area, arithmetic_progression, derivative_tangent, box_volume_optimization)",
  "display_name": "string (clear human-readable title for the problem)",
  "entities": [
    {"name": "string", "category": "actor | shape | object | person | quantity | number | animal"}
  ],
  "variables": [
    {"symbol": "valid Python identifier e.g. x, y, p, w, l, t", "name": "string", "unit": "string or null", "description": "string", "is_target": boolean}
  ],
  "constraints": [
    {"raw_statement": "string from problem text", "equation_formula": "Python/SymPy equation with ==, e.g. x + y == 30 or p * (1 - 0.25) == 120", "latex": "LaTeX equation string", "explanation": "string"}
  ],
  "target_variables": ["symbol1", "symbol2"],
  "domain_assumptions": ["string, e.g. positive real numbers, integer values"]
}
Return ONLY pure JSON. No markdown backticks, no comments."""

async def query_local_llm_nlu(problem_text: str) -> Optional[Dict[str, Any]]:
    """Query NVIDIA Nemotron, OpenAI, Gemini, or local Ollama with a strict JSON format."""
    if os.environ.get("SKIP_REMOTE_LLM") in ["1", "true", "True"]:
        return None

    # 1. Try NVIDIA Nemotron or OpenAI-compatible endpoint
    nvidia_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if nvidia_key:
        try:
            from openai import AsyncOpenAI
            base_url = os.environ.get("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
            model_name = os.environ.get("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
            client = AsyncOpenAI(base_url=base_url, api_key=nvidia_key, timeout=2.5, max_retries=0)
            
            resp = await asyncio.wait_for(
                client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": "You are a mathematical parser that outputs ONLY valid JSON."},
                        {"role": "user", "content": f"{NLU_SYSTEM_PROMPT}\n\nProblem:\n{problem_text}"}
                    ],
                    max_tokens=2048,
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                    temperature=0.1
                ),
                timeout=2.5
            )
            content = resp.choices[0].message.content or ""
            if content:
                content = content.strip()
                if content.startswith("```"):
                    content = re.sub(r"^```(?:json)?", "", content).strip()
                    content = re.sub(r"```$", "", content).strip()
                parsed = json.loads(content)
                if isinstance(parsed, dict) and ("variables" in parsed or "constraints" in parsed):
                    return parsed
        except Exception as e:
            print(f"NVIDIA NLU notice: {e}")

    # 2. Try Gemini if GEMINI_API_KEY is present
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        try:
            import asyncio
            from google import genai
            client = genai.Client(api_key=gemini_key)
            prompt = f"{NLU_SYSTEM_PROMPT}\n\nProblem:\n{problem_text}"
            loop = asyncio.get_event_loop()
            
            def _call_gemini():
                return client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt
                )
            resp = await asyncio.wait_for(loop.run_in_executor(None, _call_gemini), timeout=3.5)
            if resp and resp.text:
                txt = resp.text.strip()
                if txt.startswith("```"):
                    txt = re.sub(r"^```(?:json)?", "", txt).strip()
                    txt = re.sub(r"```$", "", txt).strip()
                parsed = json.loads(txt)
                if isinstance(parsed, dict):
                    return parsed
        except Exception as e:
            print(f"Gemini NLU notice: {e}")

    # 3. Try local Ollama
    ollama_model = os.environ.get("OLLAMA_MODEL", "llama3")
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": ollama_model,
                    "messages": [
                        {"role": "system", "content": NLU_SYSTEM_PROMPT},
                        {"role": "user", "content": f"Analyze this math word problem:\n{problem_text}"}
                    ],
                    "stream": False,
                    "format": "json"
                }
            )
            if resp.status_code == 200:
                data = resp.json()
                content = data.get("message", {}).get("content", "")
                if content:
                    return json.loads(content)
    except Exception:
        pass

    return None


def understand_natural_language_rules(problem_text: str) -> NLUResult:
    """Deterministic, pure rule-based NLU fallback."""
    from .number_translator import translate_words_to_numbers
    norm_text = translate_words_to_numbers(problem_text)
    rule_quantities = extract_rule_quantities(norm_text)
    rule_entities = extract_rule_entities(norm_text)
    rule_targets = extract_rule_targets(norm_text)
    
    t_lower = norm_text.lower()
    detected_cat = "general_algebra"
    detected_sub = "unknown"
    
    # 1. Physics: Projectiles & Free Fall
    if any(k in t_lower for k in ["projectile", "thrown", "free fall", "dropped from", "maximum height", "hit the ground", "hits the ground", "height after t", "h(t)", "reaches the ground"]):
        detected_cat = "physics"
        detected_sub = "projectile_motion" if any(k in t_lower for k in ["height", "thrown", "ball", "hit the ground", "h(t)"]) else "kinematics_acceleration"
    # 2. Physics: Kinematics, Force & Energy
    elif any(k in t_lower for k in ["acceleration", "deceleration", "accelerates from", "braking force", "initial velocity", "final velocity"]) and any(k in t_lower for k in ["m/s", "km/h", "speed", "velocity"]):
        detected_cat = "physics"
        detected_sub = "kinematics_acceleration"
    elif any(k in t_lower for k in ["newtons", "force", "kinetic energy", "potential energy", "f = ma", "f=ma", "joules"]):
        detected_cat = "physics"
        detected_sub = "force_and_mass" if any(k in t_lower for k in ["newtons", "force", "mass"]) else "work_and_energy"
    # 3. Finance: Interest, Investments, Taxes, Discounts
    elif any(k in t_lower for k in ["invested in two", "two accounts", "two funds", "paying 4%", "paying 5%", "paying 6%", "paying 3%"]) or (any(k in t_lower for k in ["invested", "investment"]) and "interest" in t_lower and any(k in t_lower for k in ["two", "each"])):
        detected_cat = "finance"
        detected_sub = "dual_investment"
    elif any(k in t_lower for k in ["compound interest", "compounded annually", "compounded monthly", "compounded"]):
        detected_cat = "finance"
        detected_sub = "compound_interest"
    elif any(k in t_lower for k in ["simple interest", "annual interest rate", "interest on $", "interest of $"]):
        detected_cat = "finance"
        detected_sub = "simple_interest"
    elif any(k in t_lower for k in ["discount", "discounted", "markup", "sales tax", "selling price", "original price"]):
        detected_cat = "finance"
        detected_sub = "discount_and_tax"
    # 4. Geometry: 3D Solids & 2D Mensuration
    elif (any(k in t_lower for k in ["open-topped", "without a lid", "open top", "no lid", "box", "container"])
          and any(k in t_lower for k in ["volume", "surface area", "square base", "material", "dimensions", "maximize", "maximum volume"])):
        detected_cat = "optimization"
        detected_sub = "box_volume_optimization"
    elif any(k in t_lower for k in ["cylinder", "cylindrical"]):
        detected_cat = "geometry"
        detected_sub = "cylinder_volume_area"
    elif any(k in t_lower for k in ["sphere", "spherical"]):
        detected_cat = "geometry"
        detected_sub = "sphere_mensuration"
    elif any(k in t_lower for k in ["cone", "conical"]):
        detected_cat = "geometry"
        detected_sub = "cone_mensuration"
    elif any(k in t_lower for k in ["circle", "circumference"]) and any(k in t_lower for k in ["radius", "diameter", "area"]):
        detected_cat = "geometry"
        detected_sub = "circle_mensuration"
    elif any(k in t_lower for k in ["trapezoid", "parallel sides"]):
        detected_cat = "geometry"
        detected_sub = "trapezoid_area"
    elif any(k in t_lower for k in ["hypotenuse", "leg", "right triangle", "pythagor", "ladder"]):
        if any(k in t_lower for k in ["angle", "degree", "degrees", "°", "elevation", "depression", "inclined", "incline", "tilt"]):
            detected_cat = "geometry"
            detected_sub = "right_triangle_trig"
        else:
            detected_cat = "geometry"
            detected_sub = "pythagorean"
    elif any(k in t_lower for k in ["perimeter", "area", "rectangle", "garden", "length and width", "width"]):
        detected_cat = "geometry"
        detected_sub = "perimeter_and_area"
    # 5. Sequences & Series
    elif any(k in t_lower for k in ["arithmetic progression", "arithmetic sequence", "common difference"]):
        detected_cat = "sequences"
        detected_sub = "arithmetic_progression"
    elif any(k in t_lower for k in ["geometric progression", "geometric sequence", "common ratio", "infinite geometric"]):
        detected_cat = "sequences"
        detected_sub = "geometric_progression"
    # 6. Calculus (Tangent lines, rate of change, area under curve)
    elif any(k in t_lower for k in ["tangent line", "equation of the tangent", "slope of the tangent", "derivative of", "differentiate"]):
        detected_cat = "calculus"
        detected_sub = "derivative_tangent"
    elif any(k in t_lower for k in ["area under the curve", "area bounded by", "definite integral", "integrate"]):
        detected_cat = "calculus"
        detected_sub = "definite_integral_area"
    elif any(k in t_lower for k in ["rate of change", "how fast is the", "water is poured into"]):
        detected_cat = "calculus"
        detected_sub = "rate_of_change"
    # 7. Motion
    elif any(k in t_lower for k in ["train", "mph", "km/h", "speed", "traveling", "catch up", "miles per hour"]):
        detected_cat = "motion"
        detected_sub = "catch_up" if "catch up" in t_lower or "same direction" in t_lower else ("opposite_direction" if "opposite direction" in t_lower or "towards each other" in t_lower else "relative_speed")
    # 8. Optimization & Quadratic Extrema
    elif any(k in t_lower for k in ["minimal", "minimum", "maximal", "maximum", "least product", "greatest product", "minimize", "maximize"]):
        detected_cat = "optimization"
        detected_sub = "product_extremum" if any(k in t_lower for k in ["product", "two numbers", "sum of squares"]) else "general_extremum"
    # 9. Number Theory & Integer Relations
    elif any(k in t_lower for k in ["consecutive integers", "consecutive odd", "consecutive even"]):
        detected_cat = "number_theory"
        detected_sub = "consecutive_integers"
    elif any(k in t_lower for k in ["two-digit number", "sum of its digits", "digits are reversed", "tens digit"]):
        detected_cat = "number_theory"
        detected_sub = "two_digit_number"
    elif any(k in t_lower for k in ["sum of two numbers", "difference between two numbers", "exceeds the other"]):
        detected_cat = "number_theory"
        detected_sub = "sum_and_difference"
    elif any(k in t_lower for k in ["ratio of", "ratio is", "in the ratio", "proportional to"]):
        detected_cat = "number_theory"
        detected_sub = "ratio_and_proportion"
    # 10. Work Rate, Linear System, Age, Mixture
    elif any(k in t_lower for k in ["alone", "together", "work", "fill", "tank", "pipes", "cistern"]):
        detected_cat = "work_rate"
        detected_sub = "combined_work"
    elif any(k in t_lower for k in ["ticket", "tickets", "coins", "dimes", "nickels", "$"]):
        detected_cat = "linear_system"
        detected_sub = "cost_and_quantity"
    elif any(k in t_lower for k in ["years old", "father", "son", "twice as old", "age"]):
        detected_cat = "age"
        detected_sub = "age_relationship"
    elif any(k in t_lower for k in ["mixture", "solution", "acid", "alloy", "percent", "%"]):
        detected_cat = "mixture"
        detected_sub = "concentration_mix"
    # 11. General Algebraic Equations
    elif any(k in t_lower for k in ["consecutive integers", "product", "sum of squares"]):
        detected_cat = "quadratic"
        detected_sub = "number_properties"
    elif any(k in t_lower for k in ["solve for", "solve the equation", "find x", "find y", "="]):
        detected_cat = "general_algebra"
        detected_sub = "equation_solving"
    elif any(k in t_lower for k in ["times a number", "divided by", "decreased by", "increased by", "sum of a number"]):
        detected_cat = "general_algebra"
        detected_sub = "verbal_equation"
        
    return NLUResult(
        raw_text=norm_text,
        entities=rule_entities,
        quantities=rule_quantities,
        relations=[],
        question_targets=rule_targets,
        detected_category=detected_cat,
        detected_subcategory=detected_sub,
        llm_enhanced=False
    )

async def understand_natural_language(problem_text: str) -> NLUResult:
    """
    Executes Stage 1: Natural Language Understanding (Local LLM + Rules).
    Combines rule-based deterministic extraction with Local LLM intelligence.
    """
    from .number_translator import translate_words_to_numbers
    norm_text = translate_words_to_numbers(problem_text)
    rule_quantities = extract_rule_quantities(norm_text)
    rule_entities = extract_rule_entities(norm_text)
    rule_targets = extract_rule_targets(norm_text)
    
    # Run Local LLM
    llm_data = await query_local_llm_nlu(norm_text)
    if not llm_data:
        return understand_natural_language_rules(norm_text)
    
    detected_cat = llm_data.get("category", "general_algebra")
    detected_sub = llm_data.get("subcategory", "unknown")
    
    # Merge entities
    llm_entities = llm_data.get("entities", [])
    combined_entities = rule_entities + [e for e in llm_entities if isinstance(e, dict) and e.get("name") not in [r.get("name") for r in rule_entities]]
    
    # Extract verbal relationships
    verbal_rels = [c.get("raw_statement") for c in llm_data.get("constraints", []) if isinstance(c, dict) and c.get("raw_statement")]
    
    return NLUResult(
        raw_text=norm_text,
        entities=combined_entities or rule_entities,
        quantities=rule_quantities,
        relations=verbal_rels,
        question_targets=llm_data.get("target_variables") or rule_targets,
        detected_category=detected_cat,
        detected_subcategory=detected_sub,
        llm_enhanced=True,
        raw_llm_response=json.dumps(llm_data),
        llm_data=llm_data
    )
