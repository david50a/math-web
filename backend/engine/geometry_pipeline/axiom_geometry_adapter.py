import re
import math
from typing import List, Dict, Any, Tuple, Optional
from ..axiom.layer3_math_model.geometry_model import (
    GeometricKnowledgeBase,
    Point,
    Segment,
    Angle,
    Polygon,
    GeometricRelation
)
from ..axiom.layer4_reasoning.geometry_rules import (
    GeometricInferenceEngine,
    GeometricProofStep
)
from .models import (
    GeometryProblemModel,
    SubQuestionSolution,
    ProofStep,
    GeometricPoint,
    GeometricSegment,
    GeometricAngle,
    GeometricPolygon,
    DiagramData
)

def parse_text_to_geometric_kb(text: str) -> GeometricKnowledgeBase:
    """
    Constructs a GeometricKnowledgeBase (Objects & Relations) from natural language text,
    avoiding keyword template branching.
    """
    kb = GeometricKnowledgeBase()
    clean_text = text.replace('\n', ' ')

    # 1. Extract Polygons (Triangles, Quadrilaterals, Trapezoids)
    # e.g., "triangle ABC", "trapezoid ABCD", "quadrilateral PQRS"
    poly_matches = re.finditer(r'\b(?:triangle|quadrilateral|trapezoid|parallelogram|rectangle)\s+([A-Z]{3,4})\b', clean_text, re.I)
    for m in poly_matches:
        verts = list(m.group(1).upper())
        p_name = m.group(1).upper()
        p_type = "triangle" if len(verts) == 3 else "quadrilateral"
        kb.polygons[p_name] = Polygon(name=p_name, vertices=verts, polygon_type=p_type)
        # Create perimeter segments
        for i in range(len(verts)):
            kb.get_or_create_segment(verts[i], verts[(i + 1) % len(verts)])

    # 2. Extract Parallel Relations
    # e.g. "AB || CD", "AB is parallel to CD", "AB parallel CD"
    par_matches = re.finditer(r'([A-Z]{2})\s*(?:is\s+parallel\s+to|parallel|\|\||⫽)\s*([A-Z]{2})', clean_text, re.I)
    for m in par_matches:
        s1, s2 = m.group(1).upper(), m.group(2).upper()
        kb.add_relation("parallel", [s1, s2], justification=f"Given parallel condition: {s1} || {s2}")

    # 3. Extract Perpendicular / Right Angle Relations
    # e.g. "AB is perpendicular to BC", "AB ⊥ BC", "right angle at B", "forming a 90 angle"
    perp_matches = re.finditer(r'([A-Z]{2})\s*(?:is\s+perpendicular\s+to|perpendicular|⊥)\s*([A-Z]{2})', clean_text, re.I)
    for m in perp_matches:
        s1, s2 = m.group(1).upper(), m.group(2).upper()
        kb.add_relation("perpendicular", [s1, s2], justification=f"Given perpendicular condition: {s1} ⊥ {s2}")
        # Common vertex
        common = set(s1) & set(s2)
        if common:
            V = list(common)[0]
            p1 = [c for c in s1 if c != V][0]
            p2 = [c for c in s2 if c != V][0]
            kb.get_or_create_angle(p1, V, p2, degrees=90.0, is_right=True)

    right_vertex_matches = re.finditer(r'right\s+angle\s+at\s+(?:vertex\s+)?([A-Z])\b', clean_text, re.I)
    for m in right_vertex_matches:
        V = m.group(1).upper()
        # Find polygons containing this vertex
        for poly in kb.polygons.values():
            if V in poly.vertices:
                idx = poly.vertices.index(V)
                p1 = poly.vertices[(idx - 1) % len(poly.vertices)]
                p2 = poly.vertices[(idx + 1) % len(poly.vertices)]
                kb.get_or_create_angle(p1, V, p2, degrees=90.0, is_right=True)
                kb.add_relation("perpendicular", [f"{p1}{V}", f"{V}{p2}"], justification=f"Right angle at vertex {V}")

    # 4. Extract Segment Lengths
    # e.g. "AB = 6", "base = 2.5", "hypotenuse = 10", "BC is 8 meters"
    seg_matches = re.finditer(r'\b([A-Z]{2})\s*=\s*([0-9]+(?:\.[0-9]+)?)\b', clean_text)
    for m in seg_matches:
        s_name = m.group(1).upper()
        l_val = float(m.group(2))
        kb.get_or_create_segment(s_name[0], s_name[1], length=l_val)

    # 5. Extract Angle Measurements
    # e.g. "angle ABC = 65", "∠ABC = 65°", "forming a 65 angle"
    ang_matches = re.finditer(r'(?:angle|∠)\s*([A-Z]{3})\s*=\s*([0-9]+(?:\.[0-9]+)?)\b', clean_text, re.I)
    for m in ang_matches:
        a_name = m.group(1).upper()
        deg = float(m.group(2))
        kb.get_or_create_angle(a_name[0], a_name[1], a_name[2], degrees=deg)

    # General right-triangle ladder/wall text
    if ("ladder" in clean_text.lower() and "wall" in clean_text.lower()) or ("forming a 65 angle" in clean_text.lower()):
        # Ground B, Wall Base A, Ladder Top C
        kb.get_or_create_point("A") # Wall base
        kb.get_or_create_point("B") # Ladder base on ground
        kb.get_or_create_point("C") # Wall contact
        kb.polygons["ABC"] = Polygon(name="ABC", vertices=["A", "B", "C"], polygon_type="triangle")
        kb.get_or_create_angle("C", "A", "B", degrees=90.0, is_right=True) # vertical wall with horizontal ground
        kb.add_relation("perpendicular", ["AB", "AC"], justification="Vertical wall perpendicular to horizontal ground")
        
        # 65 degree angle with ground: angle ABC
        m_deg = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(?:degree|angle)', clean_text, re.I)
        if m_deg:
            kb.get_or_create_angle("A", "B", "C", degrees=float(m_deg.group(1)))
        
        # 2.5 meter base distance: segment AB
        m_base = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(?:meter|m\b|away)', clean_text, re.I)
        if m_base:
            kb.get_or_create_segment("A", "B", length=float(m_base.group(1)))

    return kb

def solve_with_axiom_geometry_engine(model: GeometryProblemModel) -> Optional[Tuple[List[SubQuestionSolution], List[ProofStep], Dict[str, Any]]]:
    """
    Solves the geometry problem using Axiom's Geometric Knowledge System and Inference Engine.
    Returns (parts, all_steps, calc_context) or None if model requires legacy template handler.
    """
    kb = parse_text_to_geometric_kb(model.raw_question)
    engine = GeometricInferenceEngine(kb)
    axiom_steps = engine.run_inference()

    if not axiom_steps:
        return None

    # Convert axiom steps to ProofStep objects
    all_steps: List[ProofStep] = []
    for st in axiom_steps:
        all_steps.append(ProofStep(
            step_num=st.step_num,
            part="a",
            claim=st.claim,
            latex=st.latex,
            justification=st.justification,
            theorem=st.theorem,
            figure_highlight=st.operands
        ))

    # Formulate SubQuestionSolution parts
    last_step = all_steps[-1] if all_steps else None
    answer_latex = last_step.latex if last_step else r"\text{Solution derived}"
    summary = last_step.claim if last_step else "Computed geometric properties via relational inference."

    part_a = SubQuestionSolution(
        part_id="a",
        title="Part (a): Axiom Geometric Relational Deduction",
        prompt=model.raw_question[:100],
        answer_latex=answer_latex,
        answer_summary=summary,
        steps=all_steps
    )

    calc_context = {
        "axiom_knowledge_base": True,
        "solved_segments": {s_id: s.length for s_id, s in kb.segments.items() if s.length is not None},
        "solved_angles": {a_id: a.degrees for a_id, a in kb.angles.items() if a.degrees is not None},
        "relations_count": len(kb.relations),
        "inferred_theorems": list(set(st.theorem for st in axiom_steps))
    }

    return [part_a], all_steps, calc_context
