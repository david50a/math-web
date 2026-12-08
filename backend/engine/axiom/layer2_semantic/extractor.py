import re
from typing import List, Dict, Any, Optional, Tuple
from ..layer1_input.interpreter import InterpretedInput
from .semantic_model import (
    SemanticEntity,
    SemanticQuantity,
    SemanticRelation,
    SemanticProblem
)

# Common Unit -> Dimension Mapping
UNIT_DIMENSIONS = {
    # Length / Distance
    'km': 'length', 'kilometer': 'length', 'kilometers': 'length',
    'm': 'length', 'meter': 'length', 'meters': 'length',
    'cm': 'length', 'centimeter': 'length', 'centimeters': 'length',
    'mm': 'length', 'millimeter': 'length', 'millimeters': 'length',
    'mile': 'length', 'miles': 'length', 'mi': 'length',
    'ft': 'length', 'foot': 'length', 'feet': 'length',
    'in': 'length', 'inch': 'length', 'inches': 'length',

    # Time
    'hr': 'time', 'hour': 'time', 'hours': 'time', 'h': 'time',
    'min': 'time', 'minute': 'time', 'minutes': 'time',
    'sec': 'time', 'second': 'time', 'seconds': 'time', 's': 'time',
    'day': 'time', 'days': 'time',

    # Speed / Rate
    'km/h': 'rate', 'kph': 'rate', 'km/hr': 'rate',
    'mph': 'rate', 'miles/hr': 'rate', 'miles/hour': 'rate',
    'm/s': 'rate', 'meter/sec': 'rate', 'meters/second': 'rate',
    'ft/s': 'rate',

    # Angles
    'deg': 'angle', 'degree': 'angle', 'degrees': 'angle', 'rad': 'angle', 'radians': 'angle',
    'angle': 'angle', 'angles': 'angle',

    # Area
    'sq m': 'area', 'sq meters': 'area', 'm^2': 'area', 'sq km': 'area', 'sq ft': 'area',

    # Volume
    'liter': 'volume', 'liters': 'volume', 'l': 'volume', 'ml': 'volume',

    # Money
    '$': 'money', 'dollar': 'money', 'dollars': 'money', 'cent': 'money', 'cents': 'money',

    # Percentage
    '%': 'dimensionless', 'percent': 'dimensionless'
}

def extract_quantities_and_entities(input_data: InterpretedInput) -> Tuple[List[SemanticEntity], List[SemanticQuantity]]:
    """
    Scans the text for numerical quantities, their units, dimensions, and the entity they relate to.
    """
    text = input_data.normalized_text
    entities: List[SemanticEntity] = []
    quantities: List[SemanticQuantity] = []
    entity_map: Dict[str, SemanticEntity] = {}

    # 1. Regex to find numbers with optional units
    # Matches: 150 km, 3 hours, 65 degrees, 2.5 meters, $50, 40%, etc.
    num_unit_pattern = re.compile(
        r'(?:\$|\b)(\d+(?:\.\d+)?)\s*([a-zA-Z/%]+(?:\^[0-9]+)?(?:\s+[a-zA-Z]+)?)?',
        re.IGNORECASE
    )

    # Noun phrases / subjects near numbers to detect generic entities
    seen_values = set()
    q_counter = 1
    e_counter = 1

    # Extract explicit entities based on nouns in sentence
    # e.g., vehicle, car, train, ladder, wall, rectangle, student, pipe
    potential_entity_words = re.findall(r'\b(?:vehicle|car|train|cyclist|runner|boat|plane|ladder|wall|triangle|rectangle|circle|pipe|worker|tank|person|object|body)\b', text, re.IGNORECASE)
    for ew in set(potential_entity_words):
        e_id = f"entity_{e_counter}"
        e_counter += 1
        ent = SemanticEntity(id=e_id, name=ew.lower(), entity_type="object")
        entities.append(ent)
        entity_map[ew.lower()] = ent

    # If no specific nouns found, define default system entity
    if not entities:
        default_ent = SemanticEntity(id="entity_system", name="system", entity_type="system")
        entities.append(default_ent)
        entity_map["system"] = default_ent

    primary_entity_id = entities[0].id if entities else "entity_system"

    # Token/Pattern match quantities
    for match in num_unit_pattern.finditer(text):
        val_str, unit_cand = match.groups()
        val = float(val_str)
        
        # Avoid duplicate index/line numbering
        match_pos = match.start()
        surrounding_text = text[max(0, match_pos - 30):min(len(text), match_pos + 40)].lower()

        clean_unit = None
        dim = "dimensionless"
        if unit_cand:
            # Tokenize unit candidate words to prevent substring misidentifications (e.g. 'with' containing 'h')
            unit_tokens = [t.lower() for t in re.findall(r'[a-zA-Z/%]+', unit_cand)]
            for tok in unit_tokens:
                if tok in UNIT_DIMENSIONS:
                    clean_unit = tok
                    dim = UNIT_DIMENSIONS[tok]
                    break

        # Check for angle without explicit unit (e.g. "forming a 65 angle") — use word boundary so "triangle" never matches!
        if dim == "dimensionless" and re.search(r"\b(?:angle|degrees?|deg)\b|°", surrounding_text):
            dim = "angle"
            clean_unit = "degrees"

        # Check for distance/length based on context (e.g. "2.5 away from wall", "length of 20")
        if dim == "dimensionless":
            if any(w in surrounding_text for w in ["away", "distance", "long", "length", "high", "height", "base", "wide", "width", "tall"]):
                dim = "length"
                clean_unit = "m"
            elif any(w in surrounding_text for w in ["hour", "minute", "second", "time", "duration"]):
                dim = "time"
                clean_unit = "hours"

        # Link to closest entity
        assigned_entity_id = primary_entity_id
        for ename, eobj in entity_map.items():
            if ename in surrounding_text:
                assigned_entity_id = eobj.id
                break

        # Assign unique quantity ID
        q_id = f"{dim}_{q_counter}" if dim != "dimensionless" else f"quantity_{q_counter}"
        
        # Specific semantic hints from context
        if "base" in surrounding_text or "ground" in surrounding_text and dim == "length":
            q_id = f"base_{q_counter}"
        elif "height" in surrounding_text or "wall" in surrounding_text and dim == "length":
            q_id = f"height_{q_counter}"
        elif re.search(r"\b(?:angle|degrees?|deg)\b|°", surrounding_text):
            q_id = f"angle_{q_counter}"
        elif "distance" in surrounding_text or "travel" in surrounding_text:
            q_id = f"distance_{q_counter}"
        elif "time" in surrounding_text or "hour" in surrounding_text:
            q_id = f"time_{q_counter}"

        q_counter += 1

        quantities.append(SemanticQuantity(
            id=q_id,
            dimension=dim,
            value=val,
            unit=clean_unit,
            entity_id=assigned_entity_id,
            is_target=False,
            source_text=match.group(0)
        ))

    return entities, quantities

def extract_target_unknowns(text: str, existing_quantities: List[SemanticQuantity]) -> List[SemanticQuantity]:
    """
    Identifies what the question is asking to solve for.
    e.g., "How high up the wall does the ladder reach?" -> target quantity: height
    "What is the speed?" -> target quantity: rate / speed
    "How long did it take?" -> target quantity: time
    """
    targets = []
    text_lower = text.lower()

    # Explicit variable target ("solve for y", "find z", "what is x")
    m_var = re.search(r'(?:solve\s+for|find\s+(?:the\s+value\s+of\s+)?|what\s+is\s+)\s*([a-zA-Z])\b', text_lower)

    # Preserve length unit from existing quantities (e.g., cm, m, ft) instead of hardcoding km/m
    detected_length_unit = next(
        (q.unit for q in existing_quantities if q.dimension == "length" and q.unit),
        None,
    )
    area_unit = f"sq {detected_length_unit}" if detected_length_unit else "sq m"

    # Extract the question clause (last sentence containing '?', or final sentence)
    q_sentences = [s.strip() for s in re.split(r'[.!\n]+', text_lower) if s.strip()]
    q_clause = next((s for s in reversed(q_sentences) if '?' in s), q_sentences[-1] if q_sentences else text_lower)

    # Right-triangle Pythagorean target detection (supports single target OR leg/hypotenuse + area)
    has_angle_q = any(q.dimension == "angle" for q in existing_quantities)
    is_pyth_context = (not has_angle_q) and any(
        kw in text_lower for kw in ("right triangle", "hypotenuse", "pythagor")
    )
    if is_pyth_context:
        hyp_given = bool(re.search(r"hypotenuse\b[^.\n,;?]{0,40}?(?:is|of|=|measures?|equals?)\s*\d", text_lower))
        asking_leg = bool(re.search(
            r"(?:other|missing|unknown|second|remaining)\s+leg|length\s+of\s+(?:the\s+)?(?:other\s+)?leg",
            q_clause,
        ))
        asking_hyp = (not hyp_given) and (
            "hypotenuse" in q_clause
            or bool(re.search(r"(?:find|what\s+is|calculate|compute|determine|length\s+of)\s+(?:the\s+)?hypotenuse", text_lower))
        )
        asking_area = bool(re.search(r"\barea\b", q_clause))

        if asking_leg or (hyp_given and ("leg" in text_lower or "side" in text_lower)):
            targets.append(SemanticQuantity(
                id="target_leg",
                dimension="length",
                value=None,
                unit=detected_length_unit or "m",
                is_target=True,
                symbol_hint="b",
                source_text="other leg target"
            ))
            if asking_area:
                targets.append(SemanticQuantity(
                    id="target_area",
                    dimension="area",
                    value=None,
                    unit=area_unit,
                    is_target=True,
                    symbol_hint="A",
                    source_text="triangle area target"
                ))
            return targets
        if asking_hyp:
            targets.append(SemanticQuantity(
                id="target_hypotenuse",
                dimension="length",
                value=None,
                unit=detected_length_unit or "m",
                is_target=True,
                symbol_hint="c",
                source_text="hypotenuse target"
            ))
            if asking_area:
                targets.append(SemanticQuantity(
                    id="target_area",
                    dimension="area",
                    value=None,
                    unit=area_unit,
                    is_target=True,
                    symbol_hint="A",
                    source_text="triangle area target"
                ))
            return targets

    # Question matching
    if any(p in text_lower for p in ["how high", "what is the height", "how tall", "height of"]):
        targets.append(SemanticQuantity(
            id="target_height",
            dimension="length",
            value=None,
            unit=detected_length_unit or "m",
            is_target=True,
            symbol_hint="h",
            source_text="height target"
        ))
    elif any(p in text_lower for p in ["how fast", "speed", "velocity", "what is the average speed"]):
        targets.append(SemanticQuantity(
            id="target_rate",
            dimension="rate",
            value=None,
            unit="km/h",
            is_target=True,
            symbol_hint="v",
            source_text="speed target"
        ))
    elif any(p in text_lower for p in ["how long", "how many hours", "how much time", "find the time"]):
        targets.append(SemanticQuantity(
            id="target_time",
            dimension="time",
            value=None,
            unit="hours",
            is_target=True,
            symbol_hint="t",
            source_text="time target"
        ))
    elif any(p in text_lower for p in ["how far", "what is the distance", "find the distance"]):
        targets.append(SemanticQuantity(
            id="target_distance",
            dimension="length",
            value=None,
            unit=detected_length_unit or "km",
            is_target=True,
            symbol_hint="d",
            source_text="distance target"
        ))
    elif any(p in text_lower for p in ["what is the area", "find the area", "area of"]):
        targets.append(SemanticQuantity(
            id="target_area",
            dimension="area",
            value=None,
            unit=area_unit,
            is_target=True,
            symbol_hint="A",
            source_text="area target"
        ))
    elif any(p in text_lower for p in ["perimeter", "circumference"]):
        targets.append(SemanticQuantity(
            id="target_perimeter",
            dimension="length",
            value=None,
            unit="m",
            is_target=True,
            symbol_hint="P",
            source_text="perimeter target"
        ))
    elif any(p in text_lower for p in ["sale price", "final price", "discount", "total cost", "total price", "simple interest", "interest earned"]):
        targets.append(SemanticQuantity(
            id="target_money",
            dimension="money",
            value=None,
            unit="$",
            is_target=True,
            symbol_hint="I" if "interest" in text_lower else "P_final",
            source_text="financial target"
        ))
    elif m_var:
        v_sym = m_var.group(1)
        targets.append(SemanticQuantity(
            id=f"target_{v_sym}",
            dimension="dimensionless",
            value=None,
            unit=None,
            is_target=True,
            symbol_hint=v_sym,
            source_text=f"variable {v_sym} target"
        ))

    # If no explicit question matched, default to generic unknown 'x'
    if not targets:
        targets.append(SemanticQuantity(
            id="target_unknown",
            dimension="dimensionless",
            value=None,
            unit=None,
            is_target=True,
            symbol_hint="x",
            source_text="unknown target"
        ))

    return targets

def infer_semantic_relations(
    quantities: List[SemanticQuantity],
    text: str,
    extracted_math: List[str]
) -> List[SemanticRelation]:
    """
    Connects quantities through mathematical relationships without domain-specific keywords.
    """
    relations: List[SemanticRelation] = []
    text_lower = text.lower()
    rel_counter = 1

    # 1. Check for explicit embedded equations / inequalities (e.g. 3x + 5 = 20, x + y = 10)
    for eq_str in extracted_math:
        relations.append(SemanticRelation(
            id=f"rel_explicit_{rel_counter}",
            relation_type="algebraic_equality",
            operands=[],
            source_clause=eq_str,
            metadata={"equation": eq_str}
        ))
        rel_counter += 1

    if relations:
        return relations

    # 2. Right-Triangle Trigonometric OR Pythagorean Relation
    has_angle = any(q.dimension == "angle" for q in quantities)
    non_target_lengths = [q for q in quantities if q.dimension == "length" and not q.is_target]

    if (has_angle and non_target_lengths) or ("ladder" in text_lower and "wall" in text_lower and has_angle):
        angle_q = next((q for q in quantities if q.dimension == "angle"), None)
        length_q = non_target_lengths[0] if non_target_lengths else None
        target_q = next((q for q in quantities if q.is_target), None)

        operands = [q.id for q in (length_q, angle_q, target_q) if q]
        relations.append(SemanticRelation(
            id=f"rel_right_triangle_{rel_counter}",
            relation_type="right_triangle",
            operands=operands,
            source_clause="right-triangle relation between base, angle, and vertical height",
            metadata={
                "base_id": length_q.id if length_q else None,
                "angle_id": angle_q.id if angle_q else None,
                "height_id": target_q.id if target_q else None,
                "formula": "height = base * tan(angle)"
            }
        ))
        rel_counter += 1
    elif ("right triangle" in text_lower or "hypotenuse" in text_lower or "pythagor" in text_lower) and len(non_target_lengths) >= 2:
        unit_lengths = [q for q in non_target_lengths if q.unit]
        pyth_lengths = unit_lengths if len(unit_lengths) >= 2 else non_target_lengths
        a_q, b_q = pyth_lengths[0], pyth_lengths[1]
        length_target_q = next((q for q in quantities if q.is_target and q.dimension == "length"), None) or next((q for q in quantities if q.is_target), None)
        area_target_q = next((q for q in quantities if q.is_target and q.dimension == "area"), None)

        q_sentences = [s.strip() for s in re.split(r'[.!\n]+', text_lower) if s.strip()]
        q_clause = next((s for s in reversed(q_sentences) if '?' in s), q_sentences[-1] if q_sentences else text_lower)
        hyp_given = bool(re.search(r"hypotenuse\b[^.\n,;?]{0,40}?(?:is|of|=|measures?|equals?)\s*\d", text_lower))
        asking_hypotenuse = (not hyp_given) and (
            bool(re.search(r"(?:find|what\s+is|calculate|compute|determine|length\s+of)\s+(?:the\s+)?hypotenuse", text_lower))
            or ("hypotenuse" in q_clause)
        )
        asking_leg = bool(re.search(r"(?:find|what\s+is|calculate|compute|determine|length\s+of)\s+(?:the\s+)?(?:other|missing|unknown|second|remaining)?\s*leg", text_lower))
        find_leg = hyp_given or (asking_leg and not asking_hypotenuse)

        # Assign intuitive canonical geometry symbols (a, b for legs; c for hypotenuse)
        if find_leg:
            if (a_q.value or 0) >= (b_q.value or 0):
                a_q.symbol_hint = "c"
                b_q.symbol_hint = "a"
            else:
                b_q.symbol_hint = "c"
                a_q.symbol_hint = "a"
            if length_target_q:
                length_target_q.symbol_hint = "b"
        else:
            a_q.symbol_hint = "a"
            b_q.symbol_hint = "b"
            if length_target_q:
                length_target_q.symbol_hint = "c"

        operands = [a_q.id, b_q.id] + ([length_target_q.id] if length_target_q else []) + ([area_target_q.id] if area_target_q else [])
        relations.append(SemanticRelation(
            id=f"rel_pythagorean_{rel_counter}",
            relation_type="pythagorean",
            operands=operands,
            source_clause="Pythagorean theorem a^2 + b^2 = c^2",
            metadata={
                "a_id": a_q.id,
                "b_id": b_q.id,
                "c_id": length_target_q.id if length_target_q else None,
                "area_id": area_target_q.id if area_target_q else None,
                "find_leg": find_leg,
            }
        ))
        rel_counter += 1

    # 3. Kinematic / Rate-Distance-Time Relation
    has_distance = any(q.dimension == "length" and not q.is_target for q in quantities)
    has_time = any(q.dimension == "time" and not q.is_target for q in quantities)
    has_rate = any(q.dimension == "rate" and not q.is_target for q in quantities)
    has_rate_target = any("rate" in q.id for q in quantities if q.is_target)

    if not relations and (
        (has_distance and has_time)
        or (has_distance and has_rate)
        or (has_rate and has_time)
        or (has_rate_target and (has_distance or has_time))
    ):
        dist_q = next((q for q in quantities if q.dimension == "length" and not q.is_target), None)
        time_q = next((q for q in quantities if q.dimension == "time" and not q.is_target), None)
        rate_q = next((q for q in quantities if q.dimension == "rate" or "rate" in q.id), None)

        operands = [q.id for q in (dist_q, time_q, rate_q) if q]
        relations.append(SemanticRelation(
            id=f"rel_rate_{rel_counter}",
            relation_type="rate_definition",
            operands=operands,
            source_clause="rate-distance-time relation",
            metadata={
                "formula": "distance = rate * time",
                "distance_id": dist_q.id if dist_q else None,
                "time_id": time_q.id if time_q else None,
                "rate_id": rate_q.id if rate_q else None
            }
        ))
        rel_counter += 1

    # 4. Percentage / Discount / Markup Relation
    pct_qs = [q for q in quantities if q.unit == "%"]
    non_pct_qs = [q for q in quantities if not q.is_target and q.unit != "%" and q.value is not None]
    if not relations and pct_qs and non_pct_qs:
        pct_q = pct_qs[0]
        base_q = non_pct_qs[0]
        target_q = next((q for q in quantities if q.is_target), None)
        mode = "part"
        if any(w in text_lower for w in ["discount", "off", "sale price", "decrease", "reduced"]):
            mode = "discount"
        elif any(w in text_lower for w in ["markup", "increase", "tax", "tip", "raised"]):
            mode = "increase"
        relations.append(SemanticRelation(
            id=f"rel_pct_{rel_counter}",
            relation_type="percentage_relation",
            operands=[pct_q.id, base_q.id] + ([target_q.id] if target_q else []),
            source_clause=f"percentage ({mode}) relation",
            metadata={"pct_id": pct_q.id, "base_id": base_q.id, "target_id": target_q.id if target_q else None, "mode": mode}
        ))
        rel_counter += 1

    # 5. Pure arithmetic / algebraic expression (e.g. "2 + 3 * 4" or "evaluate (10 + 5) / 3")
    if not relations and not any(q.is_target and q.dimension != "dimensionless" for q in quantities):
        # Check if normalized text is or contains an arithmetic expression
        expr_clean = re.sub(r'^(?:calculate|compute|evaluate|simplify|what\s+is)\s+', '', text_lower).strip(' ?.!')
        if expr_clean and re.fullmatch(r'[0-9\.\+\-\*/\^\(\)\s]+', expr_clean) and any(op in expr_clean for op in '+-*/^'):
            relations.append(SemanticRelation(
                id=f"rel_expr_{rel_counter}",
                relation_type="pure_expression",
                operands=[],
                source_clause=expr_clean,
                metadata={"expression": expr_clean}
            ))
            rel_counter += 1

    return relations

def extract_semantics(input_data: InterpretedInput) -> SemanticProblem:
    """
    Main entry point for Layer 2 — Semantic Representation.
    Builds the domain-agnostic semantic entities, quantities, and relationships.
    """
    entities, quantities = extract_quantities_and_entities(input_data)
    target_quantities = extract_target_unknowns(input_data.normalized_text, quantities)
    
    # Merge targets into quantity list
    all_quantities = quantities + target_quantities
    target_ids = [t.id for t in target_quantities]

    # Infer semantic mathematical relations
    relations = infer_semantic_relations(all_quantities, input_data.normalized_text, input_data.extracted_math_expressions)

    return SemanticProblem(
        entities=entities,
        quantities=all_quantities,
        relations=relations,
        target_quantity_ids=target_ids,
        original_text=input_data.raw_input
    )
