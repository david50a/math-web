import math
import re
from typing import Any, Dict, List, Optional, Tuple

from .models import GeometryProblemModel, ProofStep, SubQuestionSolution
from .nlp_parser import extract_sections
from .axiom_geometry_adapter import parse_text_to_geometric_kb
from ..axiom.layer4_reasoning.geometry_rules import GeometricInferenceEngine


def _fmt(val: float, digits: int = 4) -> str:
    if abs(val - round(val)) < 1e-7:
        return str(int(round(val)))
    return f"{val:.{digits}f}".rstrip("0").rstrip(".")


def _seg_key(p1: str, p2: str) -> str:
    a, b = p1.upper(), p2.upper()
    return f"{a}{b}" if a <= b else f"{b}{a}"


class MultiSectionGeoState:
    """
    Maintains an evolving geometric knowledge state across arbitrary sections
    (a, b, c, d, e, f, ... / 1, 2, 3, ... / Hebrew א, ב, ג, ...).
    Ingests shared givens from the preamble and accumulates section-specific
    givens as each section is solved.
    """

    def __init__(self, shape_type: str, full_text: str):
        self.shape_type = shape_type
        self.full_text = full_text
        self.points: Dict[str, Tuple[float, float]] = {}
        self.segments: Dict[str, float] = {}  # canonical key "AB" -> length
        self.angles: Dict[str, float] = {}    # "ABC" or "A" -> degrees
        self.right_vertices: set[str] = set()
        self.parallel_pairs: List[Tuple[str, str]] = []
        self.perp_pairs: List[Tuple[str, str]] = []
        self.equal_seg_pairs: List[Tuple[str, str]] = []
        self.polygon_vertices: List[str] = []

        # Shape-specific scalar properties
        self.radius: Optional[float] = None
        self.diameter: Optional[float] = None
        self.central_angle_deg: Optional[float] = None
        self.width: Optional[float] = None
        self.height: Optional[float] = None
        self.base1: Optional[float] = None
        self.base2: Optional[float] = None

        # Derived triangle/shape metrics
        self.area: Optional[float] = None
        self.perimeter: Optional[float] = None
        self.inradius: Optional[float] = None
        self.circumradius: Optional[float] = None
        self.altitudes: Dict[str, float] = {}
        self.medians: Dict[str, float] = {}
        self.inferred_theorems: List[str] = []

    def get_seg(self, a: str, b: str) -> Optional[float]:
        return self.segments.get(_seg_key(a, b))

    def set_seg(self, a: str, b: str, val: float) -> None:
        if val > 0:
            self.segments[_seg_key(a, b)] = float(val)

    def get_angle(self, name: str) -> Optional[float]:
        up = name.upper()
        if up in self.angles:
            return self.angles[up]
        if len(up) == 3:
            rev = up[2] + up[1] + up[0]
            if rev in self.angles:
                return self.angles[rev]
            if up[1] in self.angles:
                return self.angles[up[1]]
        if len(up) == 1:
            for k, v in self.angles.items():
                if len(k) == 3 and k[1] == up:
                    return v
        return None

    def set_angle(self, name: str, deg: float) -> None:
        if 0 < deg < 360:
            up = name.upper()
            self.angles[up] = float(deg)
            if len(up) == 3:
                self.angles[up[1]] = float(deg)
                if abs(deg - 90.0) < 1e-6:
                    self.right_vertices.add(up[1])
            elif len(up) == 1 and abs(deg - 90.0) < 1e-6:
                self.right_vertices.add(up)

    def ingest_text(self, text: str) -> List[str]:
        """Extract givens from a text block (preamble or section) and return human-readable notes."""
        added: List[str] = []
        clean = text.replace("\n", " ")
        low = clean.lower()

        # 1. Polygon vertices (e.g. triangle ABC, rectangle ABCD, trapezoid PQRS)
        m_poly = re.search(
            r'\b(?:right\s+|isosceles\s+|equilateral\s+)?(?:triangle|quadrilateral|trapezoid|rectangle|square|parallelogram|rhombus)\s+([A-Z]{3,4})\b',
            clean,
            re.I,
        )
        if m_poly and not self.polygon_vertices:
            self.polygon_vertices = list(m_poly.group(1).upper())

        # 2. 2D Coordinate Points: A(x, y)
        for m in re.finditer(r'\b([A-Z])\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)', clean):
            pname = m.group(1).upper()
            px, py = float(m.group(2)), float(m.group(3))
            if pname not in self.points:
                self.points[pname] = (px, py)
                added.append(f"{pname}({_fmt(px)}, {_fmt(py)})")
                if pname not in self.polygon_vertices:
                    self.polygon_vertices.append(pname)

        # 3. Midpoint definitions: "Let M be the midpoint of AB"
        for m in re.finditer(r'(?:let\s+)?([A-Z])\s+(?:be|is)\s+the\s+midpoint\s+of\s+([A-Z]{2})\b', clean, re.I):
            mp, seg = m.group(1).upper(), m.group(2).upper()
            if seg[0] in self.points and seg[1] in self.points and mp not in self.points:
                p1, p2 = self.points[seg[0]], self.points[seg[1]]
                mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
                self.points[mp] = (mx, my)
                added.append(f"{mp}({_fmt(mx)}, {_fmt(my)}) = \\text{{midpoint}}({seg})")

        # 4. Parallel & Perpendicular relations
        for m in re.finditer(r'\b([A-Z]{2})\s*(?:is\s+parallel\s+to|parallel|\|\||⫽)\s*([A-Z]{2})\b', clean, re.I):
            pair = (m.group(1).upper(), m.group(2).upper())
            if pair not in self.parallel_pairs:
                self.parallel_pairs.append(pair)
                added.append(rf"{pair[0]} \parallel {pair[1]}")

        for m in re.finditer(r'\b([A-Z]{2})\s*(?:is\s+perpendicular\s+to|perpendicular|⊥)\s*([A-Z]{2})\b', clean, re.I):
            s1, s2 = m.group(1).upper(), m.group(2).upper()
            if (s1, s2) not in self.perp_pairs:
                self.perp_pairs.append((s1, s2))
                added.append(rf"{s1} \perp {s2}")
            common = set(s1) & set(s2)
            if common:
                v = list(common)[0]
                p1 = [c for c in s1 if c != v][0]
                p2 = [c for c in s2 if c != v][0]
                self.set_angle(f"{p1}{v}{p2}", 90.0)

        # 5. Right angle at vertex
        for m in re.finditer(r'right\s+angle\s+at\s+(?:vertex\s+)?([A-Z])\b', clean, re.I):
            v = m.group(1).upper()
            self.right_vertices.add(v)
            self.set_angle(v, 90.0)
            added.append(rf"\angle {v} = 90^\circ")

        # 6. Equal segment pairs: AB = BC or AB = BC = 10
        for m in re.finditer(r'\b([A-Z]{2})\s*=\s*([A-Z]{2})(?:\s*=\s*(\d+(?:\.\d+)?))?\b', clean):
            s1, s2, val = m.group(1).upper(), m.group(2).upper(), m.group(3)
            if (s1, s2) not in self.equal_seg_pairs:
                self.equal_seg_pairs.append((s1, s2))
            if val is not None:
                v = float(val)
                self.set_seg(s1[0], s1[1], v)
                self.set_seg(s2[0], s2[1], v)
                added.append(f"{s1} = {s2} = {_fmt(v)}")

        # 7. Segment lengths: AB = 6, BC = 8
        for m in re.finditer(r'\b([A-Z]{2})\s*=\s*(\d+(?:\.\d+)?)\b', clean):
            seg = m.group(1).upper()
            val = float(m.group(2))
            if self.get_seg(seg[0], seg[1]) != val:
                self.set_seg(seg[0], seg[1], val)
                added.append(f"{seg} = {_fmt(val)}")

        # 8. Angle measures: angle ABC = 60, ∠C = 90°
        for m in re.finditer(r'(?:angle|∠|\\angle)\s*([A-Z]{1,3})\s*=\s*(\d+(?:\.\d+)?)\s*°?', clean, re.I):
            aname = m.group(1).upper()
            deg = float(m.group(2))
            if self.get_angle(aname) != deg:
                self.set_angle(aname, deg)
                added.append(rf"\angle {aname} = {_fmt(deg)}^\circ")

        # 9. Named scalar properties (radius, diameter, width, height, base, side, legs)
        m_r = re.search(r'\b(?:radius|רדיוס)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        if not m_r:
            m_r = re.search(r'\br\s*=\s*(\d+(?:\.\d+)?)', clean)
        if m_r:
            self.radius = float(m_r.group(1))
            self.diameter = 2.0 * self.radius
            added.append(f"r = {_fmt(self.radius)}")

        m_d = re.search(r'\b(?:diameter|קוטר)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        if m_d and self.radius is None:
            self.diameter = float(m_d.group(1))
            self.radius = self.diameter / 2.0
            added.append(f"d = {_fmt(self.diameter)}")

        m_theta = re.search(r'(?:central\s+angle|sector\s+angle|arc\s+angle|theta|θ)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)\s*°?', low)
        if m_theta:
            self.central_angle_deg = float(m_theta.group(1))

        m_w = re.search(r'\b(?:width|רוחב)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        m_l = re.search(r'\b(?:length|אורך)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        m_h = re.search(r'\b(?:height|altitude|גובה)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        if m_w:
            self.width = float(m_w.group(1))
        if m_l:
            self.height = float(m_l.group(1)) if self.width is not None else None
            if self.width is None:
                self.width = float(m_l.group(1))
        if m_h:
            self.height = float(m_h.group(1))

        # "rectangle 6 by 8" or "square of side 5"
        m_rect = re.search(r'rectangle.*?(\d+(?:\.\d+)?)\s*(?:by|x|×|and)\s*(\d+(?:\.\d+)?)', low)
        if m_rect:
            self.width = float(m_rect.group(1))
            self.height = float(m_rect.group(2))

        m_sq = re.search(r'square.*?(?:side|length|edge)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        if m_sq:
            side_v = float(m_sq.group(1))
            self.width = side_v
            self.height = side_v

        m_bases = re.search(r'bases?\s*(?:=|are|of)?\s*(\d+(?:\.\d+)?)\s*(?:and|,)\s*(\d+(?:\.\d+)?)', low)
        if m_bases:
            self.base1 = float(m_bases.group(1))
            self.base2 = float(m_bases.group(2))

        # "sides 3, 4, and 5" or "a = 3, b = 4, c = 5"
        m_tri3 = re.search(r'sides?\s*(?:of|are|=)?\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,|and)\s*(\d+(?:\.\d+)?)', low)
        if m_tri3 and not self.segments:
            verts = self.polygon_vertices if len(self.polygon_vertices) == 3 else ["A", "B", "C"]
            self.polygon_vertices = verts
            self.set_seg(verts[1], verts[2], float(m_tri3.group(1)))
            self.set_seg(verts[0], verts[2], float(m_tri3.group(2)))
            self.set_seg(verts[0], verts[1], float(m_tri3.group(3)))

        m_legs = re.search(r'legs?\s*(?:of|are|=)?\s*(\d+(?:\.\d+)?)\s*(?:and|,)\s*(\d+(?:\.\d+)?)', low)
        if m_legs and not self.segments:
            verts = self.polygon_vertices if len(self.polygon_vertices) == 3 else ["A", "B", "C"]
            self.polygon_vertices = verts
            self.set_seg(verts[0], verts[2], float(m_legs.group(1)))
            self.set_seg(verts[1], verts[2], float(m_legs.group(2)))
            self.set_angle(verts[2], 90.0)

        # Equilateral triangle side
        m_eq_tri = re.search(r'equilateral\s+triangle.*?(?:side|length)\s*(?:=|is|of)?\s*(\d+(?:\.\d+)?)', low)
        if m_eq_tri:
            s_v = float(m_eq_tri.group(1))
            verts = self.polygon_vertices if len(self.polygon_vertices) == 3 else ["A", "B", "C"]
            self.polygon_vertices = verts
            self.set_seg(verts[0], verts[1], s_v)
            self.set_seg(verts[1], verts[2], s_v)
            self.set_seg(verts[0], verts[2], s_v)
            for v in verts:
                self.set_angle(v, 60.0)

        return added

    def deduce(self) -> List[str]:
        """Run relational + analytical geometric deductions to populate all derivable quantities."""
        deduced_notes: List[str] = []

        # 1. Propagate equal segments
        for s1, s2 in self.equal_seg_pairs:
            v1 = self.get_seg(s1[0], s1[1])
            v2 = self.get_seg(s2[0], s2[1])
            if v1 is not None and v2 is None:
                self.set_seg(s2[0], s2[1], v1)
            elif v2 is not None and v1 is None:
                self.set_seg(s1[0], s1[1], v2)

        # 2. Compute pairwise distances from 2D points
        pt_names = list(self.points.keys())
        for i in range(len(pt_names)):
            for j in range(i + 1, len(pt_names)):
                p1, p2 = pt_names[i], pt_names[j]
                x1, y1 = self.points[p1]
                x2, y2 = self.points[p2]
                d = math.hypot(x2 - x1, y2 - y1)
                if self.get_seg(p1, p2) is None and d > 0:
                    self.set_seg(p1, p2, d)

        # 3. Run Axiom GeometricInferenceEngine on KB
        try:
            kb = parse_text_to_geometric_kb(self.full_text)
            for seg_k, length in self.segments.items():
                if len(seg_k) == 2:
                    kb.get_or_create_segment(seg_k[0], seg_k[1], length=length)
            engine = GeometricInferenceEngine(kb)
            axiom_steps = engine.run_inference()
            for s_id, seg_obj in kb.segments.items():
                if seg_obj.length is not None and len(s_id) == 2:
                    if self.get_seg(s_id[0], s_id[1]) is None:
                        self.set_seg(s_id[0], s_id[1], seg_obj.length)
            for a_id, ang_obj in kb.angles.items():
                if ang_obj.degrees is not None:
                    if self.get_angle(a_id) is None:
                        self.set_angle(a_id, ang_obj.degrees)
            for st in axiom_steps:
                if st.theorem and st.theorem not in self.inferred_theorems:
                    self.inferred_theorems.append(st.theorem)
        except Exception:
            pass

        # 4. Complete Triangle Solver (if 3 vertices known)
        tri_verts = self._get_triangle_vertices()
        if tri_verts:
            A, B, C = tri_verts
            a = self.get_seg(B, C)  # opposite A
            b = self.get_seg(A, C)  # opposite B
            c = self.get_seg(A, B)  # opposite C
            angA = self.get_angle(f"{B}{A}{C}") or self.get_angle(A)
            angB = self.get_angle(f"{A}{B}{C}") or self.get_angle(B)
            angC = self.get_angle(f"{A}{C}{B}") or self.get_angle(C)

            # Angle sum deduction (2 angles -> 3rd angle)
            known_angs = [(angA, A), (angB, B), (angC, C)]
            if sum(1 for v, _ in known_angs if v is not None) == 2:
                if angA is None:
                    angA = 180.0 - angB - angC
                    self.set_angle(f"{B}{A}{C}", angA)
                elif angB is None:
                    angB = 180.0 - angA - angC
                    self.set_angle(f"{A}{B}{C}", angB)
                elif angC is None:
                    angC = 180.0 - angA - angB
                    self.set_angle(f"{A}{C}{B}", angC)

            # Right triangle / SAS Law of Cosines for missing 3rd side
            if c is None and a is not None and b is not None and angC is not None:
                c = math.sqrt(max(1e-9, a**2 + b**2 - 2 * a * b * math.cos(math.radians(angC))))
                self.set_seg(A, B, c)
                self._add_theorem("Pythagorean Theorem" if abs(angC - 90) < 1e-5 else "Law of Cosines")
            if a is None and b is not None and c is not None and angA is not None:
                a = math.sqrt(max(1e-9, b**2 + c**2 - 2 * b * c * math.cos(math.radians(angA))))
                self.set_seg(B, C, a)
                self._add_theorem("Pythagorean Theorem" if abs(angA - 90) < 1e-5 else "Law of Cosines")
            if b is None and a is not None and c is not None and angB is not None:
                b = math.sqrt(max(1e-9, a**2 + c**2 - 2 * a * c * math.cos(math.radians(angB))))
                self.set_seg(A, C, b)
                self._add_theorem("Pythagorean Theorem" if abs(angB - 90) < 1e-5 else "Law of Cosines")

            # Right triangle leg from hypotenuse + other leg
            if angC is not None and abs(angC - 90) < 1e-5:
                if a is None and b is not None and c is not None and c > b:
                    a = math.sqrt(c**2 - b**2)
                    self.set_seg(B, C, a)
                    self._add_theorem("Pythagorean Theorem")
                elif b is None and a is not None and c is not None and c > a:
                    b = math.sqrt(c**2 - a**2)
                    self.set_seg(A, C, b)
                    self._add_theorem("Pythagorean Theorem")
            elif angB is not None and abs(angB - 90) < 1e-5:
                if a is None and c is not None and b is not None and b > c:
                    a = math.sqrt(b**2 - c**2)
                    self.set_seg(B, C, a)
                elif c is None and a is not None and b is not None and b > a:
                    c = math.sqrt(b**2 - a**2)
                    self.set_seg(A, B, c)
            elif angA is not None and abs(angA - 90) < 1e-5:
                if b is None and c is not None and a is not None and a > c:
                    b = math.sqrt(a**2 - c**2)
                    self.set_seg(A, C, b)
                elif c is None and b is not None and a is not None and a > b:
                    c = math.sqrt(a**2 - b**2)
                    self.set_seg(A, B, c)

            # Law of Sines (if all 3 angles and >= 1 side known)
            if angA and angB and angC:
                ratio = None
                if a is not None:
                    ratio = a / math.sin(math.radians(angA))
                elif b is not None:
                    ratio = b / math.sin(math.radians(angB))
                elif c is not None:
                    ratio = c / math.sin(math.radians(angC))
                if ratio is not None:
                    if a is None:
                        a = ratio * math.sin(math.radians(angA))
                        self.set_seg(B, C, a)
                    if b is None:
                        b = ratio * math.sin(math.radians(angB))
                        self.set_seg(A, C, b)
                    if c is None:
                        c = ratio * math.sin(math.radians(angC))
                        self.set_seg(A, B, c)
                    self._add_theorem("Law of Sines")

            # SSS -> all 3 angles + area + perimeter + inradius + circumradius + altitudes + medians
            if a is not None and b is not None and c is not None and (a + b > c) and (a + c > b) and (b + c > a):
                if angA is None:
                    cosA = max(-1.0, min(1.0, (b**2 + c**2 - a**2) / (2 * b * c)))
                    angA = math.degrees(math.acos(cosA))
                    self.set_angle(f"{B}{A}{C}", angA)
                if angB is None:
                    cosB = max(-1.0, min(1.0, (a**2 + c**2 - b**2) / (2 * a * c)))
                    angB = math.degrees(math.acos(cosB))
                    self.set_angle(f"{A}{B}{C}", angB)
                if angC is None:
                    angC = max(0.0, 180.0 - angA - angB)
                    self.set_angle(f"{A}{C}{B}", angC)

                self.perimeter = a + b + c
                s = self.perimeter / 2.0
                heron_sq = max(0.0, s * (s - a) * (s - b) * (s - c))
                self.area = math.sqrt(heron_sq)
                if self.area > 1e-9:
                    self.inradius = self.area / s
                    self.circumradius = (a * b * c) / (4.0 * self.area)
                    self.altitudes[A] = (2.0 * self.area) / a
                    self.altitudes[B] = (2.0 * self.area) / b
                    self.altitudes[C] = (2.0 * self.area) / c
                self.medians[A] = 0.5 * math.sqrt(max(0.0, 2 * b**2 + 2 * c**2 - a**2))
                self.medians[B] = 0.5 * math.sqrt(max(0.0, 2 * a**2 + 2 * c**2 - b**2))
                self.medians[C] = 0.5 * math.sqrt(max(0.0, 2 * a**2 + 2 * b**2 - c**2))

        # 5. Circle metrics
        if self.radius is not None and "circle" in self.shape_type.lower():
            self.perimeter = 2.0 * math.pi * self.radius
            self.area = math.pi * (self.radius ** 2)
            self._add_theorem("Circle Area & Circumference Formulas")

        # 6. Rectangle / Square metrics
        if self.width is not None and self.height is not None and (
            "rectangle" in self.full_text.lower() or "square" in self.full_text.lower()
        ):
            self.area = self.width * self.height
            self.perimeter = 2.0 * (self.width + self.height)
            self._add_theorem("Rectangle / Square Geometry")

        # 7. Trapezoid metrics (when bases and height given)
        if self.base1 is not None and self.base2 is not None and self.height is not None:
            self.area = 0.5 * (self.base1 + self.base2) * self.height
            self._add_theorem("Trapezoid Area Formula")

        return deduced_notes

    def _add_theorem(self, name: str) -> None:
        if name not in self.inferred_theorems:
            self.inferred_theorems.append(name)

    def _get_triangle_vertices(self) -> Optional[Tuple[str, str, str]]:
        if len(self.polygon_vertices) == 3:
            return (self.polygon_vertices[0], self.polygon_vertices[1], self.polygon_vertices[2])
        # Infer from segment endpoints if exactly 3 unique vertices exist
        verts = sorted({ch for k in self.segments.keys() if len(k) == 2 for ch in k})
        if len(verts) == 3:
            return (verts[0], verts[1], verts[2])
        return None


def _solve_single_section(
    state: MultiSectionGeoState,
    part_id: str,
    prompt: str,
    step_counter: int,
) -> Tuple[SubQuestionSolution, int]:
    """Solves one section against the evolving geometric state and returns (SubQuestionSolution, next_step_num)."""
    steps: List[ProofStep] = []
    cur_step = step_counter

    def add_step(claim: str, latex: str, justification: str, theorem: Optional[str] = None) -> None:
        nonlocal cur_step
        steps.append(
            ProofStep(
                step_num=cur_step,
                part=part_id,
                claim=claim,
                latex=latex,
                justification=justification,
                theorem=theorem,
            )
        )
        cur_step += 1

    # 1. Ingest any new givens introduced in this section and re-deduce
    new_givens = state.ingest_text(prompt)
    state.deduce()
    if new_givens:
        add_step(
            claim=f"Incorporate additional given condition(s) for Section ({part_id}).",
            latex=", \\quad ".join(new_givens),
            justification="Section-specific hypothesis added to the geometric model.",
            theorem="Given Condition",
        )

    low = prompt.lower()
    tri = state._get_triangle_vertices()
    ans_latex = ""
    ans_summary = ""
    title = f"Part {part_id}: {prompt[:52].rstrip('.,;: ')}" + ("..." if len(prompt) > 52 else "")

    # Helper to find 2-letter segment mentioned in prompt (excluding common words)
    seg_candidates = [
        m.group(1).upper()
        for m in re.finditer(r'\b([A-Z]{2})\b', prompt)
        if m.group(1).upper() not in {"IN", "OF", "TO", "IS", "IF", "AT", "BY", "ON", "OR", "AS", "AN", "BE", "SO", "IT", "NO", "DO"}
    ]

    # --- A. Midpoint query ---
    if any(k in low for k in ("midpoint", "אמצע")):
        pair = None
        if seg_candidates and seg_candidates[0][0] in state.points and seg_candidates[0][1] in state.points:
            pair = (seg_candidates[0][0], seg_candidates[0][1])
        else:
            pts_in = [m.group(1) for m in re.finditer(r'\b([A-Z])\b', prompt) if m.group(1) in state.points]
            if len(pts_in) >= 2:
                pair = (pts_in[0], pts_in[1])
            elif len(state.points) >= 2:
                keys = list(state.points.keys())
                pair = (keys[0], keys[1])
        if pair:
            p1, p2 = pair
            x1, y1 = state.points[p1]
            x2, y2 = state.points[p2]
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            add_step(
                f"Apply the midpoint formula to {p1}({_fmt(x1)}, {_fmt(y1)}) and {p2}({_fmt(x2)}, {_fmt(y2)}).",
                rf"M_{{{p1}{p2}}} = \left(\frac{{{_fmt(x1)} + {_fmt(x2)}}}{{2}}, \frac{{{_fmt(y1)} + {_fmt(y2)}}}{{2}}\right) = ({_fmt(mx)}, {_fmt(my)})",
                "Average the x-coordinates and y-coordinates of the endpoints.",
                "Midpoint Formula",
            )
            ans_latex = rf"M_{{{p1}{p2}}} = ({_fmt(mx)}, {_fmt(my)})"
            ans_summary = f"Midpoint of {p1}{p2} is ({_fmt(mx)}, {_fmt(my)})."

    # --- B. Slope query ---
    elif any(k in low for k in ("slope", "gradient", "שיפוע")):
        pair = None
        if seg_candidates and seg_candidates[0][0] in state.points and seg_candidates[0][1] in state.points:
            pair = (seg_candidates[0][0], seg_candidates[0][1])
        elif len(state.points) >= 2:
            keys = list(state.points.keys())
            pair = (keys[0], keys[1])
        if pair:
            p1, p2 = pair
            x1, y1 = state.points[p1]
            x2, y2 = state.points[p2]
            if abs(x2 - x1) < 1e-9:
                ans_latex = rf"m_{{{p1}{p2}}} = \text{{undefined (vertical line }} x = {_fmt(x1)}\text{{)}}"
                ans_summary = f"Line {p1}{p2} is vertical (undefined slope)."
            else:
                m_val = (y2 - y1) / (x2 - x1)
                add_step(
                    f"Compute the slope of segment {p1}{p2}.",
                    rf"m_{{{p1}{p2}}} = \frac{{{_fmt(y2)} - {_fmt(y1)}}}{{{_fmt(x2)} - {_fmt(x1)}}} = {_fmt(m_val)}",
                    "Slope equals rise over run: (y₂ - y₁) / (x₂ - x₁).",
                    "Slope Formula",
                )
                ans_latex = rf"m_{{{p1}{p2}}} = {_fmt(m_val)}"
                ans_summary = f"Slope of {p1}{p2} is {_fmt(m_val)}."

    # --- C. Line equation query ---
    elif "equation of" in low and "line" in low:
        pair = None
        if seg_candidates and seg_candidates[0][0] in state.points and seg_candidates[0][1] in state.points:
            pair = (seg_candidates[0][0], seg_candidates[0][1])
        elif len(state.points) >= 2:
            keys = list(state.points.keys())
            pair = (keys[0], keys[1])
        if pair:
            p1, p2 = pair
            x1, y1 = state.points[p1]
            x2, y2 = state.points[p2]
            if abs(x2 - x1) < 1e-9:
                ans_latex = rf"x = {_fmt(x1)}"
                ans_summary = f"Vertical line x = {_fmt(x1)}."
            else:
                m_val = (y2 - y1) / (x2 - x1)
                b_val = y1 - m_val * x1
                sign = "+" if b_val >= 0 else "-"
                eq_ltx = rf"y = {_fmt(m_val)}x {sign} {_fmt(abs(b_val))}"
                add_step(
                    f"Compute slope m = {_fmt(m_val)} and y-intercept b = {_fmt(b_val)}.",
                    rf"y - {_fmt(y1)} = {_fmt(m_val)}(x - {_fmt(x1)}) \implies {eq_ltx}",
                    "Point-slope form converted to slope-intercept form y = mx + b.",
                    "Line Equation (Point-Slope Form)",
                )
                ans_latex = eq_ltx
                ans_summary = f"Equation of line {p1}{p2}: y = {_fmt(m_val)}x {sign} {_fmt(abs(b_val))}."

    # --- D. Centroid query ---
    elif any(k in low for k in ("centroid", "center of mass", "מפגש התיכונים")) and len(state.points) >= 3:
        pts3 = list(state.points.items())[:3]
        gx = sum(p[1][0] for p in pts3) / 3.0
        gy = sum(p[1][1] for p in pts3) / 3.0
        names = "".join(p[0] for p in pts3)
        add_step(
            f"Average the coordinates of vertices of triangle {names}.",
            rf"G = \left(\frac{{{ ' + '.join(_fmt(p[1][0]) for p in pts3) }}}{{3}}, \frac{{{ ' + '.join(_fmt(p[1][1]) for p in pts3) }}}{{3}}\right) = ({_fmt(gx)}, {_fmt(gy)})",
            "The centroid of a triangle is the arithmetic mean of its three vertices.",
            "Triangle Centroid Formula",
        )
        ans_latex = rf"G = ({_fmt(gx)}, {_fmt(gy)})"
        ans_summary = f"Centroid G of triangle {names} is ({_fmt(gx)}, {_fmt(gy)})."

    # --- E. Inradius / Incircle query ---
    elif any(k in low for k in ("inradius", "incircle", "inscribed circle", "חסום")):
        if state.inradius is not None and state.area is not None and state.perimeter is not None:
            s = state.perimeter / 2.0
            add_step(
                "Compute the semi-perimeter s and divide the area by s.",
                rf"s = \frac{{{_fmt(state.perimeter)}}}{{2}} = {_fmt(s)}, \quad r = \frac{{\text{{Area}}}}{{s}} = \frac{{{_fmt(state.area)}}}{{{_fmt(s)}}} = {_fmt(state.inradius)}",
                "For any triangle, the incircle radius satisfies Area = r · s.",
                "Inradius Formula (r = Area / s)",
            )
            if "area" in low:
                inc_area = math.pi * (state.inradius ** 2)
                add_step(
                    "Compute the area of the inscribed circle.",
                    rf"A_{{\text{{incircle}}}} = \pi r^2 = \pi ({_fmt(state.inradius)})^2 \approx {_fmt(inc_area)}",
                    "Area of a circle is πr².",
                    "Circle Area Formula",
                )
                ans_latex = rf"r = {_fmt(state.inradius)}, \quad A_{{\text{{incircle}}}} = \pi r^2 \approx {_fmt(inc_area)}"
                ans_summary = f"Inradius r = {_fmt(state.inradius)}, incircle area ≈ {_fmt(inc_area)}."
            else:
                ans_latex = rf"r = {_fmt(state.inradius)}"
                ans_summary = f"Inradius r = {_fmt(state.inradius)}."

    # --- F. Circumradius / Circumcircle query ---
    elif any(k in low for k in ("circumradius", "circumcircle", "circumscribed circle", "חוסם")):
        if state.circumradius is not None and tri and state.area:
            A, B, C = tri
            a, b, c = state.get_seg(B, C), state.get_seg(A, C), state.get_seg(A, B)
            if a and b and c:
                add_step(
                    "Apply the circumradius formula R = (abc) / (4 · Area).",
                    rf"R = \frac{{{_fmt(a)} \cdot {_fmt(b)} \cdot {_fmt(c)}}}{{4 \cdot {_fmt(state.area)}}} = {_fmt(state.circumradius)}",
                    "Relates the side lengths and area of a triangle to its circumcircle radius.",
                    "Circumradius Formula",
                )
                ans_latex = rf"R = {_fmt(state.circumradius)}"
                ans_summary = f"Circumradius R = {_fmt(state.circumradius)}."

    # --- G. Altitude / Height query ---
    elif any(k in low for k in ("altitude", "height", "גובה")) and state.altitudes:
        target_v = None
        m_from = re.search(r'(?:from|at|vertex)\s+([A-Z])\b', prompt, re.I)
        if m_from and m_from.group(1).upper() in state.altitudes:
            target_v = m_from.group(1).upper()
        elif seg_candidates and tri:
            # altitude to side AB -> from opposite vertex C
            s_chars = set(seg_candidates[0])
            opp = [v for v in tri if v not in s_chars]
            if len(opp) == 1 and opp[0] in state.altitudes:
                target_v = opp[0]
        if target_v is None:
            # Prefer right vertex if available (altitude to hypotenuse)
            for rv in state.right_vertices:
                if rv in state.altitudes:
                    target_v = rv
                    break
        if target_v is None:
            target_v = next(iter(state.altitudes.keys()))
        h_val = state.altitudes[target_v]
        add_step(
            f"Compute the altitude from vertex {target_v} using h = (2 · Area) / base.",
            rf"h_{{{target_v}}} = \frac{{2 \cdot {_fmt(state.area or 0)}}}{{\text{{base}}}} = {_fmt(h_val)}",
            "Area = ½ × base × height, so height = 2·Area / base.",
            "Triangle Altitude Formula",
        )
        ans_latex = rf"h_{{{target_v}}} = {_fmt(h_val)}"
        ans_summary = f"Altitude from vertex {target_v} is {_fmt(h_val)}."

    # --- H. Median / Midsegment query ---
    elif any(k in low for k in ("midsegment", "קטע אמצעים")) and state.base1 is not None and state.base2 is not None:
        mid = (state.base1 + state.base2) / 2.0
        add_step(
            "Average the two parallel bases to find the trapezoid midsegment.",
            rf"m = \frac{{{_fmt(state.base1)} + {_fmt(state.base2)}}}{{2}} = {_fmt(mid)}",
            "The midsegment of a trapezoid equals half the sum of its bases.",
            "Trapezoid Midsegment Theorem",
        )
        ans_latex = rf"m = {_fmt(mid)}"
        ans_summary = f"Midsegment length = {_fmt(mid)}."

    elif any(k in low for k in ("median", "תיכון")) and state.medians:
        target_v = None
        m_from = re.search(r'(?:from|to|vertex)\s+([A-Z])\b', prompt, re.I)
        if m_from and m_from.group(1).upper() in state.medians:
            target_v = m_from.group(1).upper()
        if target_v is None:
            target_v = next(iter(state.medians.keys()))
        med_val = state.medians[target_v]
        add_step(
            f"Apply Apollonius's median length formula from vertex {target_v}.",
            rf"m_{{{target_v}}} = \frac{{1}}{{2}}\sqrt{{2b^2 + 2c^2 - a^2}} = {_fmt(med_val)}",
            "Apollonius's theorem expresses a triangle median in terms of the three side lengths.",
            "Apollonius's Theorem",
        )
        ans_latex = rf"m_{{{target_v}}} = {_fmt(med_val)}"
        ans_summary = f"Median from vertex {target_v} has length {_fmt(med_val)}."

    # --- I. Arc length / Sector area (Circle) ---
    elif any(k in low for k in ("arc length", "sector")) and state.radius is not None:
        theta = state.central_angle_deg or 60.0
        if "sector" in low:
            sec_area = (theta / 360.0) * math.pi * (state.radius ** 2)
            add_step(
                f"Compute sector area for radius r = {_fmt(state.radius)} and central angle θ = {_fmt(theta)}°.",
                rf"A_{{\text{{sector}}}} = \frac{{{_fmt(theta)}^\circ}}{{360^\circ}} \cdot \pi ({_fmt(state.radius)})^2 \approx {_fmt(sec_area)}",
                "Sector area is proportional to the central angle fraction θ/360°.",
                "Circular Sector Area Formula",
            )
            ans_latex = rf"A_{{\text{{sector}}}} \approx {_fmt(sec_area)}"
            ans_summary = f"Sector area ≈ {_fmt(sec_area)}."
        else:
            arc_l = (theta / 360.0) * 2.0 * math.pi * state.radius
            add_step(
                f"Compute arc length for radius r = {_fmt(state.radius)} and central angle θ = {_fmt(theta)}°.",
                rf"L_{{\text{{arc}}}} = \frac{{{_fmt(theta)}^\circ}}{{360^\circ}} \cdot 2\pi ({_fmt(state.radius)}) \approx {_fmt(arc_l)}",
                "Arc length equals (θ/360°) times circumference 2πr.",
                "Arc Length Formula",
            )
            ans_latex = rf"L_{{\text{{arc}}}} \approx {_fmt(arc_l)}"
            ans_summary = f"Arc length ≈ {_fmt(arc_l)}."

    # --- J. Area query ---
    elif any(k in low for k in ("area", "שטח")):
        if state.area is not None:
            if tri:
                A, B, C = tri
                a, b, c = state.get_seg(B, C), state.get_seg(A, C), state.get_seg(A, B)
                s = (state.perimeter or 0) / 2.0
                if a and b and c:
                    add_step(
                        f"Apply Heron's formula to triangle {A}{B}{C} with sides {_fmt(a)}, {_fmt(b)}, {_fmt(c)}.",
                        rf"s = {_fmt(s)}, \quad \text{{Area}} = \sqrt{{s(s-a)(s-b)(s-c)}} = {_fmt(state.area)}",
                        "Heron's formula computes exact area from all three side lengths.",
                        "Heron's Formula",
                    )
            elif state.radius is not None and "circle" in state.shape_type.lower():
                add_step(
                    f"Apply the circle area formula with r = {_fmt(state.radius)}.",
                    rf"A = \pi r^2 = \pi ({_fmt(state.radius)})^2 = {_fmt(state.radius**2)}\pi \approx {_fmt(state.area)}",
                    "Area of a circle equals π times the square of its radius.",
                    "Circle Area Formula",
                )
            elif state.width is not None and state.height is not None:
                add_step(
                    f"Multiply width {_fmt(state.width)} by height {_fmt(state.height)}.",
                    rf"\text{{Area}} = {_fmt(state.width)} \times {_fmt(state.height)} = {_fmt(state.area)}",
                    "Area of a rectangle equals width × height.",
                    "Rectangle Area Formula",
                )
            elif state.base1 is not None and state.base2 is not None and state.height is not None:
                add_step(
                    "Apply the trapezoid area formula ½(b₁ + b₂)h.",
                    rf"\text{{Area}} = \frac{{{_fmt(state.base1)} + {_fmt(state.base2)}}}{{2}} \cdot {_fmt(state.height)} = {_fmt(state.area)}",
                    "Area of a trapezoid equals the average of the bases times the height.",
                    "Trapezoid Area Formula",
                )
            ans_latex = rf"\text{{Area}} = {_fmt(state.area)}"
            ans_summary = f"Area = {_fmt(state.area)} square units."

    # --- K. Perimeter / Circumference query ---
    elif any(k in low for k in ("perimeter", "circumference", "היקף")):
        if state.perimeter is not None:
            if tri:
                A, B, C = tri
                a, b, c = state.get_seg(B, C), state.get_seg(A, C), state.get_seg(A, B)
                if a and b and c:
                    add_step(
                        f"Sum all three side lengths of triangle {A}{B}{C}.",
                        rf"P = {_fmt(a)} + {_fmt(b)} + {_fmt(c)} = {_fmt(state.perimeter)}",
                        "Perimeter is the sum of all exterior boundary edges.",
                        "Definition of Perimeter",
                    )
            elif state.radius is not None and "circle" in state.shape_type.lower():
                add_step(
                    f"Compute circumference C = 2πr for r = {_fmt(state.radius)}.",
                    rf"C = 2\pi ({_fmt(state.radius)}) = {_fmt(2*state.radius)}\pi \approx {_fmt(state.perimeter)}",
                    "Circumference equals 2π times radius.",
                    "Circle Circumference Formula",
                )
            elif state.width is not None and state.height is not None:
                add_step(
                    f"Compute perimeter P = 2(w + h) = 2({_fmt(state.width)} + {_fmt(state.height)}).",
                    rf"P = 2({_fmt(state.width)} + {_fmt(state.height)}) = {_fmt(state.perimeter)}",
                    "Perimeter of a rectangle is twice the sum of width and height.",
                    "Rectangle Perimeter Formula",
                )
            ans_latex = rf"P = {_fmt(state.perimeter)}"
            ans_summary = f"Perimeter / Circumference = {_fmt(state.perimeter)}."

    # --- L. Ratio query ---
    elif any(k in low for k in ("ratio", "יחס")):
        if len(seg_candidates) >= 2:
            s1, s2 = seg_candidates[0], seg_candidates[1]
            v1 = state.get_seg(s1[0], s1[1])
            v2 = state.get_seg(s2[0], s2[1])
            if v1 is not None and v2 is not None and v2 > 0:
                ratio = v1 / v2
                add_step(
                    f"Divide {s1} = {_fmt(v1)} by {s2} = {_fmt(v2)}.",
                    rf"\frac{{{s1}}}{{{s2}}} = \frac{{{_fmt(v1)}}}{{{_fmt(v2)}}} = {_fmt(ratio)}",
                    "Direct ratio of the two segment lengths.",
                    "Segment Length Ratio",
                )
                ans_latex = rf"\frac{{{s1}}}{{{s2}}} = {_fmt(ratio)}"
                ans_summary = f"Ratio {s1}/{s2} = {_fmt(ratio)}."
        elif state.inradius is not None and state.circumradius is not None and state.circumradius > 0:
            ratio = state.inradius / state.circumradius
            add_step(
                "Compute the ratio of inradius r to circumradius R.",
                rf"\frac{{r}}{{R}} = \frac{{{_fmt(state.inradius)}}}{{{_fmt(state.circumradius)}}} = {_fmt(ratio)}",
                "Ratio between inscribed and circumscribed circle radii.",
                "Inradius-to-Circumradius Ratio",
            )
            ans_latex = rf"\frac{{r}}{{R}} = {_fmt(ratio)}"
            ans_summary = f"Ratio r/R = {_fmt(ratio)}."

    # --- M. Proof / Verification query ---
    elif any(k in low for k in ("prove", "show that", "verify", "check whether", "is it a right", "הוכח")):
        if any(k in low for k in ("right triangle", "perpendicular", "90", "ישר זווית")):
            if tri:
                A, B, C = tri
                sides = sorted([
                    (state.get_seg(B, C) or 0.0, f"{B}{C}"),
                    (state.get_seg(A, C) or 0.0, f"{A}{C}"),
                    (state.get_seg(A, B) or 0.0, f"{A}{B}"),
                ])
                if sides[0][0] > 0:
                    s1, s2, hyp = sides[0], sides[1], sides[2]
                    lhs_v = s1[0] ** 2 + s2[0] ** 2
                    rhs_v = hyp[0] ** 2
                    is_right = abs(lhs_v - rhs_v) < 1e-4
                    add_step(
                        f"Check the Converse of the Pythagorean Theorem on {s1[1]}, {s2[1]}, and {hyp[1]}.",
                        rf"{s1[1]}^2 + {s2[1]}^2 = {_fmt(s1[0])}^2 + {_fmt(s2[0])}^2 = {_fmt(lhs_v)}, \quad {hyp[1]}^2 = {_fmt(hyp[0])}^2 = {_fmt(rhs_v)}",
                        "A triangle is right-angled if and only if the sum of squares of the two shorter sides equals the square of the longest side.",
                        "Converse of Pythagorean Theorem",
                    )
                    ans_latex = rf"{s1[1]}^2 + {s2[1]}^2 {'=' if is_right else r'\neq'} {hyp[1]}^2 \implies \text{{{'Right Triangle (Q.E.D.)' if is_right else 'Not a Right Triangle'}}}"
                    ans_summary = (
                        f"Verified: triangle {A}{B}{C} is a right triangle with hypotenuse {hyp[1]}."
                        if is_right
                        else f"Verified: triangle {A}{B}{C} is not a right triangle ({_fmt(lhs_v)} ≠ {_fmt(rhs_v)})."
                    )
        elif any(k in low for k in ("isosceles", "שווה שוקיים")) and tri:
            A, B, C = tri
            vals = [(f"{B}{C}", state.get_seg(B, C)), (f"{A}{C}", state.get_seg(A, C)), (f"{A}{B}", state.get_seg(A, B))]
            eq_found = None
            for i in range(3):
                for j in range(i + 1, 3):
                    if vals[i][1] and vals[j][1] and abs(vals[i][1] - vals[j][1]) < 1e-4:
                        eq_found = (vals[i][0], vals[j][0], vals[i][1])
            if eq_found:
                add_step(
                    f"Compare side lengths: {eq_found[0]} = {eq_found[1]} = {_fmt(eq_found[2])}.",
                    rf"{eq_found[0]} = {eq_found[1]} = {_fmt(eq_found[2])} \implies \triangle {A}{B}{C} \text{{ is isosceles (Q.E.D.)}}",
                    "A triangle with at least two congruent sides is isosceles.",
                    "Definition of Isosceles Triangle",
                )
                ans_latex = rf"{eq_found[0]} = {eq_found[1]} = {_fmt(eq_found[2])} \quad \blacksquare"
                ans_summary = f"Proved: {eq_found[0]} = {eq_found[1]} = {_fmt(eq_found[2])}, so triangle {A}{B}{C} is isosceles."

    # --- N. Angle query ---
    elif any(k in low for k in ("angle", "∠", "\\angle", "זווית")):
        m_ang = re.search(r'(?:angle|∠|\\angle)\s*([A-Z]{1,3})\b', prompt, re.I)
        if m_ang:
            aname = m_ang.group(1).upper()
            deg = state.get_angle(aname)
            if deg is not None:
                add_step(
                    f"Evaluate angle ∠{aname} from the geometric relationships.",
                    rf"\angle {aname} = {_fmt(deg)}^\circ",
                    "Derived via Law of Cosines / Triangle Angle Sum Theorem.",
                    "Angle Deduction",
                )
                ans_latex = rf"\angle {aname} = {_fmt(deg)}^\circ"
                ans_summary = f"Angle ∠{aname} = {_fmt(deg)}°."
        elif state.angles:
            parts_ang = []
            shown = set()
            for k, v in state.angles.items():
                if len(k) == 1 and k not in shown:
                    shown.add(k)
                    parts_ang.append(rf"\angle {k} = {_fmt(v)}^\circ")
            if parts_ang:
                add_step(
                    "Determine all interior angles of the figure.",
                    ", \\quad ".join(parts_ang),
                    "Derived via Law of Cosines and the Triangle Angle Sum Theorem (180°).",
                    "Triangle Angle Sum & Law of Cosines",
                )
                ans_latex = ", \\quad ".join(parts_ang)
                ans_summary = "Interior angles: " + ", ".join(f"∠{k}={_fmt(state.angles[k])}°" for k in sorted(shown))

    # --- O. Diagonal query (Rectangle / Square) ---
    elif any(k in low for k in ("diagonal", "אלכסון")) and state.width is not None and state.height is not None:
        diag = math.hypot(state.width, state.height)
        add_step(
            f"Apply the Pythagorean Theorem to the rectangle sides {_fmt(state.width)} and {_fmt(state.height)}.",
            rf"d = \sqrt{{{_fmt(state.width)}^2 + {_fmt(state.height)}^2}} = \sqrt{{{_fmt(state.width**2 + state.height**2)}}} = {_fmt(diag)}",
            "A rectangle's diagonal forms the hypotenuse of a right triangle with its width and height.",
            "Pythagorean Theorem",
        )
        ans_latex = rf"d = {_fmt(diag)}"
        ans_summary = f"Diagonal length d = {_fmt(diag)}."

    # --- P. Segment length / Distance / Hypotenuse query ---
    elif any(k in low for k in ("hypotenuse", "distance", "length", "side", "diameter", "radius", "find", "calculate", "compute", "יתר", "אורך", "מרחק")):
        if "diameter" in low and state.diameter is not None:
            add_step(
                f"Double the radius r = {_fmt(state.radius or 0)}.",
                rf"d = 2r = 2({_fmt(state.radius or 0)}) = {_fmt(state.diameter)}",
                "Diameter is twice the radius.",
                "Diameter-Radius Relation",
            )
            ans_latex = rf"d = {_fmt(state.diameter)}"
            ans_summary = f"Diameter d = {_fmt(state.diameter)}."
        elif "hypotenuse" in low and tri:
            A, B, C = tri
            sides = [(state.get_seg(B, C) or 0, f"{B}{C}"), (state.get_seg(A, C) or 0, f"{A}{C}"), (state.get_seg(A, B) or 0, f"{A}{B}")]
            sides.sort(key=lambda x: x[0])
            if sides[2][0] > 0:
                s1, s2, hyp = sides
                add_step(
                    f"Apply the Pythagorean Theorem to find hypotenuse {hyp[1]}.",
                    rf"{hyp[1]} = \sqrt{{{s1[1]}^2 + {s2[1]}^2}} = \sqrt{{{_fmt(s1[0])}^2 + {_fmt(s2[0])}^2}} = {_fmt(hyp[0])}",
                    "In a right triangle, the square of the hypotenuse equals the sum of squares of the legs.",
                    "Pythagorean Theorem",
                )
                ans_latex = rf"{hyp[1]} = {_fmt(hyp[0])}"
                ans_summary = f"Hypotenuse {hyp[1]} = {_fmt(hyp[0])}."
        elif seg_candidates:
            seg = seg_candidates[0]
            val = state.get_seg(seg[0], seg[1])
            if val is not None:
                if seg[0] in state.points and seg[1] in state.points:
                    x1, y1 = state.points[seg[0]]
                    x2, y2 = state.points[seg[1]]
                    add_step(
                        f"Compute distance between {seg[0]}({_fmt(x1)}, {_fmt(y1)}) and {seg[1]}({_fmt(x2)}, {_fmt(y2)}).",
                        rf"{seg} = \sqrt{{({_fmt(x2)} - {_fmt(x1)})^2 + ({_fmt(y2)} - {_fmt(y1)})^2}} = {_fmt(val)}",
                        "Euclidean distance formula in the coordinate plane.",
                        "Distance Formula",
                    )
                else:
                    add_step(
                        f"Determine the length of segment {seg} from the solved geometric relations.",
                        rf"{seg} = {_fmt(val)}",
                        "Derived from given lengths and triangle/polygon theorems.",
                        "Geometric Deduction",
                    )
                ans_latex = rf"{seg} = {_fmt(val)}"
                ans_summary = f"Length of {seg} = {_fmt(val)}."

    # --- Q. Fallback: report all deduced measurements cleanly ---
    if not ans_latex:
        facts = []
        for seg_k, val in sorted(state.segments.items()):
            facts.append(rf"{seg_k} = {_fmt(val)}")
        if state.area is not None:
            facts.append(rf"\text{{Area}} = {_fmt(state.area)}")
        if state.perimeter is not None:
            facts.append(rf"P = {_fmt(state.perimeter)}")
        if state.inradius is not None:
            facts.append(rf"r = {_fmt(state.inradius)}")
        if state.circumradius is not None:
            facts.append(rf"R = {_fmt(state.circumradius)}")
        if facts:
            joined = ", \\quad ".join(facts[:6])
            add_step(
                f"Synthesize deduced geometric properties for Section ({part_id}).",
                joined,
                "Combined results from the geometric knowledge base and analytical solver.",
                "Geometric Synthesis",
            )
            ans_latex = joined
            ans_summary = f"Derived geometric properties for Section ({part_id})."
        else:
            add_step(
                f"Recorded section ({part_id}) conditions.",
                rf"\text{{Section ({part_id}) parsed: }} \text{{{prompt[:60]}}}",
                "Additional numeric measurements are needed for a closed-form numerical evaluation.",
                "Symbolic Modeling",
            )
            ans_latex = rf"\text{{Parsed Section ({part_id})}}"
            ans_summary = f"Section ({part_id}) modeled symbolically."

    sub_sol = SubQuestionSolution(
        part_id=part_id,
        title=title,
        prompt=prompt,
        answer_latex=ans_latex,
        answer_summary=ans_summary,
        steps=steps,
    )
    return sub_sol, cur_step


def _is_parametric_median_triangle_problem(text: str) -> bool:
    low = text.lower()
    return (
        "median" in low
        and ("bp" in low and "pd" in low)
        and ("alpha" in low or "α" in low)
        and ("beta" in low or "β" in low)
    )


def _solve_parametric_median_triangle_problem(
    model: GeometryProblemModel,
    sections: List[Dict[str, str]],
) -> Tuple[List[SubQuestionSolution], List[ProofStep], Dict[str, Any]]:
    """
    Exact symbolic + numerical solver for Bagrut-style multi-section triangle problems
    with median BD to AC, cevian AE intersecting BD at P with ratio BP:PD = m:n,
    AB = k, ∠BAP = α, ∠ABP = β, AE ⊥ BD, area(△ABD) = c·k², and circumcircles of △AEC & △AEB.
    """
    raw = model.raw_question
    # Extract ratio BP : PD = m : n (default 3 : 1)
    m_ratio = re.search(r'BP\s*:\s*PD\s*=\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)', raw, re.I)
    m_val = float(m_ratio.group(1)) if m_ratio else 3.0
    n_val = float(m_ratio.group(2)) if m_ratio else 1.0

    # Extract area coefficient c from e.g. "0.28k^2" or "0.28 k^2"
    m_area = re.search(r'(\d+(?:\.\d+)?)\s*\*?\s*k\^2', raw, re.I)
    area_coeff = float(m_area.group(1)) if m_area else 0.28

    # Part b calculations: S_ABD = ((m+n)/(4m)) * k^2 * sin(2α) = area_coeff * k^2
    sin_2alpha = (4.0 * m_val / (m_val + n_val)) * area_coeff
    sin_2alpha_clamped = max(-1.0, min(1.0, sin_2alpha))
    two_alpha_1 = math.degrees(math.asin(sin_2alpha_clamped))
    alpha_1 = two_alpha_1 / 2.0
    alpha_2 = (180.0 - two_alpha_1) / 2.0

    # Part c calculations: R_AEC / R_AEB = AC / AB = 2 * AD / k = 2 * sqrt(cos²α + (n/m)² sin²α)
    ratio_nm = n_val / m_val
    ratio_c1 = 2.0 * math.sqrt(math.cos(math.radians(alpha_1)) ** 2 + (ratio_nm ** 2) * (math.sin(math.radians(alpha_1)) ** 2))
    ratio_c2 = 2.0 * math.sqrt(math.cos(math.radians(alpha_2)) ** 2 + (ratio_nm ** 2) * (math.sin(math.radians(alpha_2)) ** 2))

    # Part d calculations: ∠ABC = 90° => sin(∠AEC) = sin(∠AEB) = cos(α), R_AEC = AD / cos(α)
    r_aec_1 = math.sqrt(1.0 + (ratio_nm ** 2) * (math.tan(math.radians(alpha_1)) ** 2))
    r_aec_2 = math.sqrt(1.0 + (ratio_nm ** 2) * (math.tan(math.radians(alpha_2)) ** 2))
    # Also exact right-triangle median-to-hypotenuse identity BD = AD:
    # ((m+n)/m)^2 sin²α = cos²α + (n/m)^2 sin²α => ((m^2 + 2mn)/m^2) sin²α = cos²α => tan²α = m / (m + 2n)
    tan2_hyp = m_val / (m_val + 2.0 * n_val)
    r_aec_hyp = math.sqrt(1.0 + (ratio_nm ** 2) * tan2_hyp)

    parts: List[SubQuestionSolution] = []
    all_steps: List[ProofStep] = []
    step_num = 1

    def mk_step(part_id: str, claim: str, latex: str, justification: str, theorem: str) -> ProofStep:
        nonlocal step_num
        st = ProofStep(step_num=step_num, part=part_id, claim=claim, latex=latex, justification=justification, theorem=theorem)
        step_num += 1
        return st

    for idx, sec in enumerate(sections):
        pid = sec.get("part_id", chr(ord("a") + idx))
        prompt = sec.get("prompt", "").strip()
        low = prompt.lower()

        if idx == 0 or ("ap" in low and "bp" in low):
            steps_a = [
                mk_step(
                    pid,
                    "In triangle ABP, the interior angles sum to 180°, so ∠APB = 180° − (α + β).",
                    r"\angle APB = 180^\circ - (\alpha + \beta) \implies \sin(\angle APB) = \sin(\alpha + \beta)",
                    "Triangle Angle Sum Theorem and supplementary sine identity sin(180° − θ) = sin(θ).",
                    "Triangle Angle Sum & Supplementary Sine",
                ),
                mk_step(
                    pid,
                    "Apply the Law of Sines in triangle ABP with AB = k.",
                    r"\frac{AP}{\sin\beta} = \frac{BP}{\sin\alpha} = \frac{AB}{\sin(\alpha + \beta)} = \frac{k}{\sin(\alpha + \beta)}",
                    "Law of Sines relates each side of △ABP to the sine of its opposite angle.",
                    "Law of Sines",
                ),
                mk_step(
                    pid,
                    "Isolate AP and BP in terms of α, β, and k.",
                    r"AP = \frac{k \sin\beta}{\sin(\alpha + \beta)}, \qquad BP = \frac{k \sin\alpha}{\sin(\alpha + \beta)}",
                    "Direct algebraic rearrangement of the Law of Sines proportion.",
                    "Algebraic Isolation",
                ),
            ]
            all_steps.extend(steps_a)
            parts.append(SubQuestionSolution(
                part_id=pid,
                title=f"Part {pid}: Express AP and BP in terms of α, β, k",
                prompt=prompt,
                answer_latex=r"AP = \frac{k \sin\beta}{\sin(\alpha + \beta)}, \quad BP = \frac{k \sin\alpha}{\sin(\alpha + \beta)}",
                answer_summary="Derived via the Law of Sines in △ABP using ∠APB = 180° − (α + β).",
                steps=steps_a,
            ))

        elif idx == 1 or ("angle" in low and ("alpha" in low or "α" in low)):
            steps_b = [
                mk_step(
                    pid,
                    "Since AE ⊥ BD, ∠APB = 90°, so α + β = 90° (β = 90° − α) and sin(α + β) = 1, sin(β) = cos(α).",
                    r"AE \perp BD \implies AP = k\cos\alpha, \quad BP = k\sin\alpha",
                    "Substitute α + β = 90° into Part (a) expressions.",
                    "Right Triangle Trigonometry",
                ),
                mk_step(
                    pid,
                    f"Use the ratio BP : PD = {_fmt(m_val)} : {_fmt(n_val)} to express median BD in terms of BP.",
                    rf"PD = \frac{{{_fmt(n_val)}}}{{{_fmt(m_val)}}}BP \implies BD = BP + PD = \frac{{{_fmt(m_val + n_val)}}}{{{_fmt(m_val)}}}BP = \frac{{{_fmt(m_val + n_val)}}}{{{_fmt(m_val)}}}k\sin\alpha",
                    "Segment addition on BD using the given internal division ratio.",
                    "Segment Ratio Addition",
                ),
                mk_step(
                    pid,
                    "Since AP ⊥ BD, AP is the altitude to base BD in △ABD; compute Area(△ABD).",
                    rf"S_{{\triangle ABD}} = \frac{{1}}{{2}} \cdot BD \cdot AP = \frac{{1}}{{2}} \cdot \left(\frac{{{_fmt(m_val + n_val)}}}{{{_fmt(m_val)}}}k\sin\alpha\right)(k\cos\alpha) = \frac{{{_fmt(m_val + n_val)}}}{{{_fmt(4 * m_val)}}}k^2 \sin(2\alpha)",
                    "Triangle area formula ½·base·height and double-angle identity 2sin(α)cos(α) = sin(2α).",
                    "Double-Angle Area Formula",
                ),
                mk_step(
                    pid,
                    f"Equate Area(△ABD) to {_fmt(area_coeff)}k² and solve for α.",
                    rf"\frac{{{_fmt(m_val + n_val)}}}{{{_fmt(4 * m_val)}}}\sin(2\alpha) = {_fmt(area_coeff)} \implies \sin(2\alpha) = {_fmt(sin_2alpha)} \implies \alpha_1 \approx {_fmt(alpha_1, 2)}^\circ \text{{ or }} \alpha_2 \approx {_fmt(alpha_2, 2)}^\circ",
                    "Cancel k² > 0 and solve sin(2α) = c for acute α ∈ (0°, 90°).",
                    "Inverse Sine Equation",
                ),
            ]
            all_steps.extend(steps_b)
            parts.append(SubQuestionSolution(
                part_id=pid,
                title=f"Part {pid}: Size of Angle α",
                prompt=prompt,
                answer_latex=rf"\alpha \approx {_fmt(alpha_1, 2)}^\circ \quad \text{{or}} \quad \alpha \approx {_fmt(alpha_2, 2)}^\circ",
                answer_summary=f"From sin(2α) = {_fmt(sin_2alpha)}, α ≈ {_fmt(alpha_1, 2)}° (or supplementary root α ≈ {_fmt(alpha_2, 2)}°).",
                steps=steps_b,
            ))

        elif idx == 2 or ("ratio" in low and "circumcircle" in low):
            steps_c = [
                mk_step(
                    pid,
                    "Angles ∠AEC and ∠AEB are adjacent supplementary angles on line BC, so sin(∠AEC) = sin(∠AEB).",
                    r"\angle AEC + \angle AEB = 180^\circ \implies \sin(\angle AEC) = \sin(\angle AEB)",
                    "Linear pair of angles on side BC share the same sine value.",
                    "Supplementary Angles Identity",
                ),
                mk_step(
                    pid,
                    "Apply the Extended Law of Sines to △AEC and △AEB.",
                    r"2R_{\triangle AEC} = \frac{AC}{\sin(\angle AEC)}, \quad 2R_{\triangle AEB} = \frac{AB}{\sin(\angle AEB)} \implies \frac{R_{\triangle AEC}}{R_{\triangle AEB}} = \frac{AC}{AB}",
                    "Dividing the two circumradius equations cancels sin(∠AEC) = sin(∠AEB).",
                    "Extended Law of Sines",
                ),
                mk_step(
                    pid,
                    "Compute AD in right triangle △APD (∠APD = 90°) and double it since BD is a median (AC = 2AD).",
                    rf"AD = \sqrt{{AP^2 + PD^2}} = k\sqrt{{\cos^2\alpha + \left(\frac{{{_fmt(n_val)}}}{{{_fmt(m_val)}}}\right)^2\sin^2\alpha}} \implies \frac{{R_{{\triangle AEC}}}}{{R_{{\triangle AEB}}}} = \frac{{2AD}}{{k}} = 2\sqrt{{\cos^2\alpha + \frac{{{_fmt(n_val**2)}}}{{{_fmt(m_val**2)}}}\sin^2\alpha}}",
                    "Pythagorean Theorem in △APD and definition of median (D is the midpoint of AC).",
                    "Pythagorean Theorem & Median Property",
                ),
                mk_step(
                    pid,
                    "Evaluate the ratio at α from Part (b).",
                    rf"\alpha \approx {_fmt(alpha_1, 2)}^\circ \implies \frac{{R_{{\triangle AEC}}}}{{R_{{\triangle AEB}}}} \approx {_fmt(ratio_c1, 4)}; \qquad \alpha \approx {_fmt(alpha_2, 2)}^\circ \implies \frac{{R_{{\triangle AEC}}}}{{R_{{\triangle AEB}}}} \approx {_fmt(ratio_c2, 4)}",
                    "Numerical substitution of the acute angle solutions for α.",
                    "Numerical Evaluation",
                ),
            ]
            all_steps.extend(steps_c)
            parts.append(SubQuestionSolution(
                part_id=pid,
                title=f"Part {pid}: Ratio of Circumradii R(△AEC) / R(△AEB)",
                prompt=prompt,
                answer_latex=rf"\frac{{R_{{\triangle AEC}}}}{{R_{{\triangle AEB}}}} = \frac{{AC}}{{AB}} = 2\sqrt{{\cos^2\alpha + \frac{{{_fmt(n_val**2)}}}{{{_fmt(m_val**2)}}}\sin^2\alpha}} \approx {_fmt(ratio_c1, 4)} \text{{ (or }} {_fmt(ratio_c2, 4)}\text{{)}}",
                answer_summary=f"R(△AEC)/R(△AEB) = AC/AB ≈ {_fmt(ratio_c1, 4)} for α ≈ {_fmt(alpha_1, 2)}° (or {_fmt(ratio_c2, 4)} for α ≈ {_fmt(alpha_2, 2)}°).",
                steps=steps_c,
            ))

        else:
            steps_d = [
                mk_step(
                    pid,
                    "In right triangle △ABE (∠ABE = 90°), BP ⊥ AE, so ∠AEB = 90° − α and sin(∠AEC) = sin(∠AEB) = cos(α).",
                    r"\angle ABC = 90^\circ \implies \angle AEB = 90^\circ - \alpha \implies \sin(\angle AEC) = \cos\alpha",
                    "Acute angles in right triangle △ABE are complementary.",
                    "Right Triangle Complementary Angles",
                ),
                mk_step(
                    pid,
                    "Apply the Extended Law of Sines to △AEC with AC = 2AD.",
                    rf"R_{{\triangle AEC}} = \frac{{AC}}{{2\sin(\angle AEC)}} = \frac{{2AD}}{{2\cos\alpha}} = \frac{{AD}}{{\cos\alpha}} = k\sqrt{{1 + \left(\frac{{{_fmt(n_val)}}}{{{_fmt(m_val)}}}\right)^2\tan^2\alpha}}",
                    "Substitute AC = 2AD and sin(∠AEC) = cos(α).",
                    "Extended Law of Sines",
                ),
                mk_step(
                    pid,
                    "Evaluate R(△AEC) in terms of k (both for α from Part b and via the right-triangle median-to-hypotenuse identity BD = AD).",
                    rf"\text{{Using Part (b): }} R_{{\triangle AEC}} \approx {_fmt(r_aec_1, 4)}k \text{{ (or }} {_fmt(r_aec_2, 4)}k\text{{)}}; \quad \text{{Via }} BD = AD: R_{{\triangle AEC}} \approx {_fmt(r_aec_hyp, 4)}k",
                    "Evaluates R(△AEC) cleanly in terms of k.",
                    "Median to Hypotenuse & Substitution",
                ),
            ]
            all_steps.extend(steps_d)
            parts.append(SubQuestionSolution(
                part_id=pid,
                title=f"Part {pid}: Circumradius R(△AEC) in terms of k",
                prompt=prompt,
                answer_latex=rf"R_{{\triangle AEC}} = k\sqrt{{1 + \frac{{{_fmt(n_val**2)}}}{{{_fmt(m_val**2)}}}\tan^2\alpha}} \approx {_fmt(r_aec_1, 4)}k \quad \left(\text{{or }} {_fmt(r_aec_hyp, 4)}k \text{{ via }} BD = AD\right)",
                answer_summary=f"R(△AEC) = k·√(1 + ({_fmt(n_val)}/{_fmt(m_val)})²tan²α) ≈ {_fmt(r_aec_1, 4)}k.",
                steps=steps_d,
            ))

    calc_context: Dict[str, Any] = {
        "multi_section": True,
        "section_count": len(parts),
        "shape_type": "parametric_median_triangle",
        "ratio_m": m_val,
        "ratio_n": n_val,
        "area_coeff": area_coeff,
        "alpha_1": alpha_1,
        "alpha_2": alpha_2,
        "ratio_c1": ratio_c1,
        "r_aec_1": r_aec_1,
        "r_aec_hyp": r_aec_hyp,
        "inferred_theorems": [
            "Law of Sines",
            "Extended Law of Sines (2R = a / sin A)",
            "Double-Angle Identity",
            "Pythagorean Theorem",
            "Median to Hypotenuse Theorem",
        ],
    }
    return parts, all_steps, calc_context


def solve_multi_section_geometry_problem(
    model: GeometryProblemModel,
) -> Tuple[List[SubQuestionSolution], List[ProofStep], Dict[str, Any]]:
    """
    General multi-section geometry solver that handles ANY number of sections
    (a, b, c, d, e, f, ... / 1, 2, 3, ... / Hebrew א, ב, ג, ...) sequentially,
    accumulating givens and derived facts across sections.
    """
    preamble, extracted_sections = extract_sections(model.raw_question)
    sections = extracted_sections if extracted_sections else model.target_questions

    # Check for parametric Bagrut median-triangle problem (e.g., △ABC, median BD, BP:PD=3:1, AB=k, α, β)
    if _is_parametric_median_triangle_problem(model.raw_question):
        return _solve_parametric_median_triangle_problem(model, sections)

    state = MultiSectionGeoState(model.shape_type, model.raw_question)
    state.ingest_text(preamble if preamble else model.raw_question)
    state.deduce()

    parts: List[SubQuestionSolution] = []
    all_steps: List[ProofStep] = []
    step_counter = 1
    fallback_count = 0

    for sec in sections:
        pid = sec.get("part_id", "a")
        prompt = sec.get("prompt", "").strip()
        sub_sol, step_counter = _solve_single_section(state, pid, prompt, step_counter)
        if "Parsed Section" in sub_sol.answer_latex or "Derived geometric properties" in sub_sol.answer_summary:
            fallback_count += 1
        parts.append(sub_sol)
        all_steps.extend(sub_sol.steps)

    # Build calc_context compatible with diagram_builder.py and validator.py
    calc_context: Dict[str, Any] = {
        "multi_section": True,
        "section_count": len(parts),
        "needs_llm_fallback": fallback_count > 0 and fallback_count >= max(1, len(parts) // 2),
        "shape_type": model.shape_type.lower().replace(" ", "_"),
        "vertex_names": list(state.polygon_vertices),
        "right_vertices": sorted(state.right_vertices),
        "solved_segments": dict(state.segments),
        "solved_angles": {k: v for k, v in state.angles.items() if len(k) == 1},
        "points_2d": dict(state.points),
        "radius": state.radius,
        "central_angle_deg": state.central_angle_deg,
        "width": state.width,
        "height": state.height,
        "base1": state.base1,
        "base2": state.base2,
        "area_triangle": state.area if state.area is not None else 0.0,
        "perimeter": state.perimeter if state.perimeter is not None else 0.0,
        "inradius": state.inradius if state.inradius is not None else 0.0,
        "circumradius": state.circumradius if state.circumradius is not None else 0.0,
        "inferred_theorems": state.inferred_theorems or ["Euclidean Geometry", "Multi-Section Deduction"],
    }

    # Populate right-triangle diagram fields if it's a triangle so diagram_builder draws it cleanly
    tri = state._get_triangle_vertices()
    if tri:
        A, B, C = tri
        a = state.get_seg(B, C)
        b = state.get_seg(A, C)
        c = state.get_seg(A, B)
        if a and b and c:
            calc_context.update({
                "ac": b,
                "bc": a,
                "ab": c,
                "r": state.inradius or 0.0,
                "R": state.circumradius or 0.0,
                "ratio": (math.pi * (state.inradius ** 2) / state.area) if (state.inradius and state.area) else 0.0,
            })

    return parts, all_steps, calc_context
