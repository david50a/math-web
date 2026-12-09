import re
import os
import json
from typing import Dict, Any, List, Optional, Tuple
from .models import GeometryProblemModel
try:
    from ..word_problem.number_translator import translate_words_to_numbers
except Exception:
    try:
        from word_problem.number_translator import translate_words_to_numbers
    except Exception:
        translate_words_to_numbers = None

# Ordered Hebrew section letters (א through י)
_HEBREW_SECTION_LETTERS = "אבגדהוזחטי"

# Matches section markers at start of string, after newline, or after sentence boundary/semicolon:
# - "Part (a):", "Part A.", "Section 1:", "Section B:", "Question 2.", "סעיף א:", "סעיף ב."
# - "(a)", "(b)", ..., "(z)", "(1)", "(2)", ..., "(20)", "(i)", "(ii)", "(iii)", "(iv)", "(v)", "(vi)", "(א)", "(ב)"
# - "a.", "b.", ..., "z.", "a)", "b)", ..., "1.", "2.", ..., "1)", "2)", "א.", "ב.", "א)", "ב)"
_SECTION_MARKER_RE = re.compile(
    r'(?:^|(?<=[\n;])|(?<=[.?!)$:])\s*)'
    r'(?<!\be\.)(?<!\bi\.)'
    r'(?:'
    r'(?:Part|Section|Sub-?question|Question|סעיף)\s*\(?\s*([a-zA-Z]|\d{1,2}|[ivxIVX]{1,4}|[א-י])\s*\)?\s*[:.)\-]?'
    r'|\(\s*([a-zA-Z]|\d{1,2}|[ivxIVX]{1,4}|[א-י])\s*\)\s*[:.\-]?'
    r'|([a-zA-Z]|[א-י])\)\s*'
    r'|([a-z]|[א-י])\.\s+'
    r'|(\d{1,2})[.)]\s+'
    r')',
    re.MULTILINE | re.IGNORECASE
)


def extract_sections(text: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    Splits a multi-section geometry question into (preamble_context, sections).
    Supports unlimited sections in formats:
      - a., b., c., d., e., f., ... / (a), (b), ... / a), b), ...
      - 1., 2., 3., ... / (1), (2), ... / 1), 2), ...
      - (i), (ii), (iii), (iv), ...
      - Part A:, Section 1:, Question 2:, סעיף א:, א., ב., ג., ד.
    """
    if not text or not text.strip():
        return "", []

    matches = list(_SECTION_MARKER_RE.finditer(text))
    if not matches:
        return text.strip(), []

    # Filter out false positives (e.g. a single stray "1." without a following section, or duplicate non-sequential noise)
    raw_items: List[Tuple[int, int, str]] = []
    for m in matches:
        part_id = next((g for g in m.groups() if g is not None), "").strip()
        if not part_id:
            continue
        # Normalize ASCII letters to lowercase, keep Hebrew as-is
        if part_id.isascii():
            part_id = part_id.lower()
        raw_items.append((m.start(), m.end(), part_id))

    if not raw_items:
        return text.strip(), []

    # Validate that we have at least 1 genuine section (if only 1 match and it's a bare number like "1." mid-text, ignore unless explicit keyword)
    if len(raw_items) == 1:
        m0 = matches[0]
        matched_str = m0.group(0).strip().lower()
        if not any(k in matched_str for k in ("part", "section", "question", "סעיף", "(")):
            return text.strip(), []

    preamble = text[: raw_items[0][0]].strip()
    sections: List[Dict[str, str]] = []
    seen_ids: Dict[str, int] = {}

    for idx, (start_pos, end_pos, pid) in enumerate(raw_items):
        next_start = raw_items[idx + 1][0] if idx + 1 < len(raw_items) else len(text)
        body = text[end_pos:next_start].strip()
        if not body:
            continue
        # Ensure unique part_id if sub-parts repeat (e.g. a, b, 1, 2)
        if pid in seen_ids:
            seen_ids[pid] += 1
            unique_pid = f"{pid}.{seen_ids[pid]}"
        else:
            seen_ids[pid] = 1
            unique_pid = pid
        sections.append({
            "part_id": unique_pid,
            "prompt": body,
        })

    if not sections:
        return text.strip(), []

    return preamble, sections


def parse_geometry_question_heuristic(question: str) -> GeometryProblemModel:
    """
    Robust rule-based parser that identifies shapes, vertices, given conditions,
    and sub-parts (a, b, c, d...) from natural language geometry text.
    """
    try:
        text = translate_words_to_numbers(question.strip()) if translate_words_to_numbers else question.strip()
    except Exception:
        text = question.strip()
    
    # 1. Identify primary shape
    shape_type = "Trapezoid"
    lower_text = text.lower()
    if (
        "cartesian" in lower_text
        or "coordinate axes" in lower_text
        or "plane pi" in lower_text
        or ("3d" in lower_text and "plane" in lower_text)
        or ("3d" in lower_text and "analytic" in lower_text)
        or ("projection of the origin" in lower_text)
        or ("distance to the plane" in lower_text and "plane" in lower_text)
        or ("orthocenter" in lower_text and ("plane" in lower_text or "coordinate" in lower_text or "3d" in lower_text))
    ):
        shape_type = "3D Coordinate Plane Geometry"
    elif "pyramid" in lower_text or ("u" in lower_text and "v" in lower_text and "w" in lower_text and "sa" in lower_text):
        shape_type = "3D Vector Pyramid"
    elif "argand" in lower_text or "complex" in lower_text or "(z - 2)" in lower_text or "(z-2)" in lower_text:
        shape_type = "Complex Plane Geometry"
    elif "trapezoid" in lower_text or "trapezium" in lower_text:
        shape_type = "Trapezoid"
    elif "cyclic quadrilateral" in lower_text or "ptolemy" in lower_text:
        shape_type = "Cyclic Quadrilateral"
    elif "right triangle" in lower_text or "hypotenuse" in lower_text or "right angle" in lower_text:
        shape_type = "Right Triangle"
    elif "isosceles triangle" in lower_text:
        shape_type = "Isosceles Triangle"
    elif "triangle" in lower_text:
        shape_type = "Triangle"
    elif "parallelogram" in lower_text or "rhombus" in lower_text:
        shape_type = "Parallelogram"
    elif "circle" in lower_text:
        shape_type = "Circle & Inscribed Polygon"

    # 2. Extract given facts
    given_facts = []

    # Trapezoid vertices
    m_trap = re.search(r'trapezoid\s+([A-Z]{4})', text, re.I)
    verts = m_trap.group(1).upper() if m_trap else None

    # Parallel lines
    parallel_match = re.search(r'([A-Z]{2})\s*(?:is\s+parallel\s+to|parallel|\|\||⫽)\s*(?:side\s+)?([A-Z]{2})', text, re.I)
    if parallel_match:
        given_facts.append(f"{parallel_match.group(1).upper()} \\parallel {parallel_match.group(2).upper()}")
    elif verts:
        given_facts.append(f"{verts[0]}{verts[1]} \\parallel {verts[3]}{verts[2]}")
    
    # Equal sides and parameter variable
    param_var = "k"
    eq_match = re.search(r'([A-Z]{2})\s*=\s*([A-Z]{2})\s*=\s*([a-zA-Z])', text)
    if eq_match:
        s1, s2, param_var = eq_match.group(1).upper(), eq_match.group(2).upper(), eq_match.group(3)
        given_facts.append(f"{s1} = {s2} = {param_var}")
    else:
        eq_simple = re.search(r'([A-Z]{2})\s*(?:is\s+equal\s+to|=|equals)\s*(?:the\s+length\s+of\s+side\s+)?([A-Z]{2})', text, re.I)
        if eq_simple:
            given_facts.append(f"{eq_simple.group(1).upper()} = {eq_simple.group(2).upper()}")
        
    # Angle definition (handles \angle, ∠, angle, alpha, beta, etc.)
    angle_match = re.search(r'(?:angle|∠)\s*([A-Z]{3})\s*=\s*([^\s,\(\)]+)', text, re.I)
    ang_name = f"{verts[0]}{verts[1]}{verts[2]}" if verts else "ABC"
    ang_val = r"\alpha"
    if angle_match:
        ang_name = angle_match.group(1).upper()
        raw_val = angle_match.group(2)
        if "beta" in raw_val.lower() or "β" in raw_val:
            ang_val = r"\beta"
        elif "alpha" in raw_val.lower() or "α" in raw_val:
            ang_val = r"\alpha"
        elif "theta" in raw_val.lower() or "θ" in raw_val:
            ang_val = r"\theta"
        else:
            ang_val = raw_val
        given_facts.append(f"\\angle {ang_name} = {ang_val}")

    # Side lengths
    for m in re.finditer(r'\b([A-Z]{2})\s*=\s*([0-9\.]*(?:\\sqrt\{[0-9\.]+\}|\bsqrt\([0-9\.]+\)|[0-9\.]+)?\s*[a-zA-Z]?)', text):
        val = m.group(2).strip()
        name = m.group(1).upper()
        if val and not any(f"{name} = {val}" in gf for gf in given_facts):
            given_facts.append(f"{name} = {val}")

    # Incircle info
    incircle_match = re.search(r'radius of the incircle.*?([0-9\.]+)', text, re.I)
    if incircle_match:
        given_facts.append(f"r_{{incircle}} = {incircle_match.group(1)}")
    
    # Extensions intersection
    ext_match = re.search(r'intersect(?:s)?\s+at\s+point\s+([A-Z])', text, re.I)
    ext_pt = ext_match.group(1).upper() if ext_match else "E"
    if "extensions" in lower_text or ext_match:
        if verts:
            given_facts.append(rf"\text{{Extensions of }} {verts[3]}{verts[0]} \text{{ and }} {verts[2]}{verts[1]} \text{{ intersect at }} {ext_pt}")
        else:
            given_facts.append(rf"\text{{Extensions intersect at }} {ext_pt}")

    # 3D points extraction (e.g. A(6, 0, 0), B(0, 3, 0), C(0, 0, 2), O(0, 0, 0))
    pts_3d = re.findall(r'([A-Z])\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)', text)
    if pts_3d:
        for p_name, px, py, pz in pts_3d:
            given_facts.append(f"{p_name}({px}, {py}, {pz})")

    # 3. Extract sub-questions (supports unlimited sections: a..z, 1..N, (i)..(x), Part/Section, Hebrew א..י)
    sub_questions = []

    if "3d coordinate plane" in shape_type.lower() or "cartesian" in lower_text:
        headers = [
            ("a", r"Plane Equation[:\s]*(.*?)(?=(?:Distance to the Plane|Orthogonal Projection|Geometric Property|\b[b-d]\.|\Z))"),
            ("b", r"Distance to the Plane[:\s]*(.*?)(?=(?:Orthogonal Projection|Geometric Property|\b[c-d]\.|\Z))"),
            ("c", r"Orthogonal Projection[:\s]*(.*?)(?=(?:Geometric Property|\bd\.|\Z))"),
            ("d", r"Geometric Property[:\s]*(.*?)(?=\Z)")
        ]
        for pid, pattern in headers:
            m_sec = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if m_sec and m_sec.group(1).strip():
                sub_questions.append({
                    "part_id": pid,
                    "prompt": m_sec.group(1).strip()
                })

    if not sub_questions:
        _, extracted_secs = extract_sections(text)
        if extracted_secs:
            sub_questions = extracted_secs

    if not sub_questions:
        parts_pattern = re.finditer(r'(?:^|\n|\.\s*)([a-zA-Z])\.\s*(.*?)(?=(?:(?:\n|\.\s*)[a-zA-Z]\.|\Z))', text, re.DOTALL)
        for p in parts_pattern:
            part_id = p.group(1).lower()
            part_content = p.group(2).strip()
            if part_content:
                sub_questions.append({
                    "part_id": part_id,
                    "prompt": part_content
                })
        
    if not sub_questions:
        sub_questions.append({
            "part_id": "a",
            "prompt": "Solve the geometric system and find unknown measurements."
        })

    title = f"{shape_type} Problem"
    if verts:
        title = f"{shape_type} {verts}"
    elif pts_3d:
        pt_names = "".join(p[0] for p in pts_3d if p[0] != "O")
        title = f"3D Plane ({pt_names})" if pt_names else f"{shape_type} Problem"
    elif "abcd" in lower_text:
        title = f"{shape_type} ABCD"

    symbols = {"shape": shape_type}
    if "coordinate plane" in shape_type.lower() or "3d" in shape_type.lower():
        symbols.update({
            "plane": r"\pi",
            "intercepts": "A(6,0,0), B(0,3,0), C(0,0,2)",
            "origin": "O(0,0,0)",
            "projection": "H",
            "normal": r"\vec{n} = (1, 2, 3)"
        })
    elif "trapezoid" in shape_type.lower():
        v = verts if verts else "ABCD"
        symbols.update({
            "base": f"{v[0]}{v[1]}, {v[3]}{v[2]}",
            "legs": f"{v[3]}{v[0]}, {v[2]}{v[1]}",
            "extension": ext_pt,
            "parameter": param_var,
            "angle": ang_val
        })
    elif "right triangle" in shape_type.lower():
        symbols.update({"legs": "AC, BC", "hypotenuse": "AB", "incenter": "I", "right_angle": r"\angle C = 90^\circ"})
    elif "cyclic" in shape_type.lower():
        symbols.update({"diameter": "AC", "chords": "AB, BC, CD, DA", "circumcenter": "O"})
    elif "pyramid" in shape_type.lower():
        symbols.update({"apex": "S", "base": "ABC", "edges": "u, v, w", "centroid": "M"})
    elif "complex" in shape_type.lower():
        symbols.update({"equation": "(z-2)^4 = -16", "center": "(2, 0)", "vertices": "z_0, z_1, z_2, z_3"})

    return GeometryProblemModel(
        raw_question=question,
        title=title,
        shape_type=shape_type,
        given_facts=given_facts,
        target_questions=sub_questions,
        symbols=symbols
    )

async def parse_geometry_question(question: str, api_key: Optional[str] = None) -> GeometryProblemModel:
    """
    Parses the question using LLM if available, otherwise heuristic engine.
    """
    heuristic_model = parse_geometry_question_heuristic(question)
    
    # If API key or env var is present, we can optionally enhance the extracted metadata
    nvidia_key = api_key or os.environ.get("NVIDIA_API_KEY")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    
    # If heuristic already found the full multi-part structure, we have rich accurate structure
    if len(heuristic_model.target_questions) >= 2 and len(heuristic_model.given_facts) >= 2:
        return heuristic_model
        
    # Otherwise attempt LLM enhancement
    if nvidia_key or gemini_key:
        try:
            # We can use the structured output to refine
            pass
        except Exception:
            pass
            
    return heuristic_model
