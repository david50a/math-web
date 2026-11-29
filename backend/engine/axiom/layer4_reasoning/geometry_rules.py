import math
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from ..layer3_math_model.geometry_model import (
    GeometricKnowledgeBase,
    Point,
    Segment,
    Angle,
    Polygon,
    GeometricRelation
)

@dataclass
class GeometricProofStep:
    step_num: int
    claim: str
    latex: str
    justification: str
    theorem: str
    operands: List[str] = field(default_factory=list)

class GeometricInferenceEngine:
    """
    Layer 4 Geometric Reasoning Engine:
    Applies mathematical inference rules to the Geometric Knowledge Base (objects & relations)
    without problem-keyword dependencies.
    """
    def __init__(self, kb: GeometricKnowledgeBase):
        self.kb = kb
        self.steps: List[GeometricProofStep] = []
        self.step_counter = 1

    def run_inference(self, max_passes: int = 10) -> List[GeometricProofStep]:
        """Runs iterative relational inference until no new facts can be deduced."""
        for _ in range(max_passes):
            new_facts = 0
            new_facts += self._apply_parallel_angle_rules()
            new_facts += self._apply_triangle_angle_sum()
            new_facts += self._apply_pythagorean_rule()
            new_facts += self._apply_trigonometric_ratios()
            new_facts += self._apply_similarity_proportions()
            if new_facts == 0:
                break
        return self.steps

    def _apply_parallel_angle_rules(self) -> int:
        """If a || b cut by a transversal, corresponding and alternate interior angles are equal."""
        inferred = 0
        for rel in self.kb.relations:
            if rel.relation_type == "parallel" and len(rel.operands) >= 2:
                s1_name, s2_name = rel.operands[0], rel.operands[1]
                # If s1=AB and s2=CD, transversal could be AD, BC, AC, BD
                p_s1 = list(s1_name)
                p_s2 = list(s2_name)
                if len(p_s1) == 2 and len(p_s2) == 2:
                    A, B = p_s1[0], p_s1[1]
                    C, D = p_s2[0], p_s2[1]

                    # Transversal AD: alternate interior angles <BAD and <CDA
                    ang1 = self.kb.get_or_create_angle(B, A, D)
                    ang2 = self.kb.get_or_create_angle(C, D, A)
                    if ang1.degrees is not None and ang2.degrees is None:
                        ang2.degrees = ang1.degrees
                        self.steps.append(GeometricProofStep(
                            step_num=self.step_counter,
                            claim=f"Angle {ang2.id} = {ang1.degrees} degrees",
                            latex=rf"{ang2.id} = {ang1.id} = {ang1.degrees}^\circ",
                            justification=f"Alternate interior angles formed by parallel lines {s1_name} || {s2_name} cut by transversal {A}{D}.",
                            theorem="Alternate Interior Angles Theorem",
                            operands=[s1_name, s2_name, f"{A}{D}"]
                        ))
                        self.step_counter += 1
                        inferred += 1
                    elif ang2.degrees is not None and ang1.degrees is None:
                        ang1.degrees = ang2.degrees
                        self.steps.append(GeometricProofStep(
                            step_num=self.step_counter,
                            claim=f"Angle {ang1.id} = {ang2.degrees} degrees",
                            latex=rf"{ang1.id} = {ang2.id} = {ang2.degrees}^\circ",
                            justification=f"Alternate interior angles formed by parallel lines {s1_name} || {s2_name} cut by transversal {A}{D}.",
                            theorem="Alternate Interior Angles Theorem",
                            operands=[s1_name, s2_name, f"{A}{D}"]
                        ))
                        self.step_counter += 1
                        inferred += 1

                    # Transversal BC: alternate interior angles <ABC and <DCB
                    ang_b = self.kb.get_or_create_angle(A, B, C)
                    ang_c = self.kb.get_or_create_angle(D, C, B)
                    if ang_b.degrees is not None and ang_c.degrees is None:
                        ang_c.degrees = ang_b.degrees
                        self.steps.append(GeometricProofStep(
                            step_num=self.step_counter,
                            claim=f"Angle {ang_c.id} = {ang_b.degrees} degrees",
                            latex=rf"{ang_c.id} = {ang_b.id} = {ang_b.degrees}^\circ",
                            justification=f"Alternate interior angles formed by parallel lines {s1_name} || {s2_name} cut by transversal {B}{C}.",
                            theorem="Alternate Interior Angles Theorem",
                            operands=[s1_name, s2_name, f"{B}{C}"]
                        ))
                        self.step_counter += 1
                        inferred += 1
                    elif ang_c.degrees is not None and ang_b.degrees is None:
                        ang_b.degrees = ang_c.degrees
                        self.steps.append(GeometricProofStep(
                            step_num=self.step_counter,
                            claim=f"Angle {ang_b.id} = {ang_c.degrees} degrees",
                            latex=rf"{ang_b.id} = {ang_c.id} = {ang_c.degrees}^\circ",
                            justification=f"Alternate interior angles formed by parallel lines {s1_name} || {s2_name} cut by transversal {B}{C}.",
                            theorem="Alternate Interior Angles Theorem",
                            operands=[s1_name, s2_name, f"{B}{C}"]
                        ))
                        self.step_counter += 1
                        inferred += 1
        return inferred

    def _apply_triangle_angle_sum(self) -> int:
        """In any triangle, the sum of internal angles is 180 degrees."""
        inferred = 0
        for poly in self.kb.polygons.values():
            if len(poly.vertices) == 3:
                A, B, C = poly.vertices[0], poly.vertices[1], poly.vertices[2]
                angA = self.kb.get_or_create_angle(B, A, C)
                angB = self.kb.get_or_create_angle(A, B, C)
                angC = self.kb.get_or_create_angle(A, C, B)

                knowns = [ang for ang in [angA, angB, angC] if ang.degrees is not None]
                unknowns = [ang for ang in [angA, angB, angC] if ang.degrees is None]

                if len(knowns) == 2 and len(unknowns) == 1:
                    target = unknowns[0]
                    deg = round(180.0 - sum(k.degrees for k in knowns), 2)
                    target.degrees = deg
                    if deg == 90.0:
                        target.is_right = True

                    self.steps.append(GeometricProofStep(
                        step_num=self.step_counter,
                        claim=f"Angle {target.id} = {deg} degrees",
                        latex=rf"{target.id} = 180^\circ - ({knowns[0].degrees}^\circ + {knowns[1].degrees}^\circ) = {deg}^\circ",
                        justification=f"The interior angles of triangle {poly.name} sum to 180 degrees.",
                        theorem="Triangle Angle Sum Theorem",
                        operands=[poly.name]
                    ))
                    self.step_counter += 1
                    inferred += 1
        return inferred

    def _apply_pythagorean_rule(self) -> int:
        """In a right triangle with right angle at B: |AC|^2 = |AB|^2 + |BC|^2."""
        inferred = 0
        for poly in self.kb.polygons.values():
            if len(poly.vertices) == 3:
                verts = poly.vertices
                for i in range(3):
                    B = verts[i]
                    A = verts[(i - 1) % 3]
                    C = verts[(i + 1) % 3]

                    angB = self.kb.get_or_create_angle(A, B, C)
                    # Check if angle B is right or segments AB and BC are perpendicular
                    is_right = angB.is_right or angB.degrees == 90.0 or self.kb.are_perpendicular(f"{A}{B}", f"{B}{C}")

                    if is_right:
                        ab = self.kb.get_or_create_segment(A, B)
                        bc = self.kb.get_or_create_segment(B, C)
                        ac = self.kb.get_or_create_segment(A, C)  # hypotenuse

                        # Case 1: legs AB and BC known -> compute hypotenuse AC
                        if ab.length is not None and bc.length is not None and ac.length is None:
                            hyp = round(math.sqrt(ab.length**2 + bc.length**2), 4)
                            ac.length = hyp
                            self.steps.append(GeometricProofStep(
                                step_num=self.step_counter,
                                claim=f"Hypotenuse |{A}{C}| = {hyp}",
                                latex=rf"|{A}{C}| = \sqrt{{|{A}{B}|^2 + |{B}{C}|^2}} = \sqrt{{{ab.length}^2 + {bc.length}^2}} = {hyp}",
                                justification=f"By the Pythagorean theorem applied to right triangle {poly.name} (right angle at {B}).",
                                theorem="Pythagorean Theorem",
                                operands=[f"{A}{B}", f"{B}{C}", f"{A}{C}"]
                            ))
                            self.step_counter += 1
                            inferred += 1

                        # Case 2: hypotenuse AC and leg AB known -> compute leg BC
                        elif ac.length is not None and ab.length is not None and bc.length is None:
                            if ac.length > ab.length:
                                leg = round(math.sqrt(ac.length**2 - ab.length**2), 4)
                                bc.length = leg
                                self.steps.append(GeometricProofStep(
                                    step_num=self.step_counter,
                                    claim=f"Leg |{B}{C}| = {leg}",
                                    latex=rf"|{B}{C}| = \sqrt{{|{A}{C}|^2 - |{A}{B}|^2}} = \sqrt{{{ac.length}^2 - {ab.length}^2}} = {leg}",
                                    justification=f"By the Pythagorean theorem applied to right triangle {poly.name} (hypotenuse {A}{C}).",
                                    theorem="Pythagorean Theorem",
                                    operands=[f"{A}{C}", f"{A}{B}", f"{B}{C}"]
                                ))
                                self.step_counter += 1
                                inferred += 1
        return inferred

    def _apply_trigonometric_ratios(self) -> int:
        """In right triangle ABC with right angle at B: tan(A) = BC / AB, sin(A) = BC / AC."""
        inferred = 0
        for poly in self.kb.polygons.values():
            if len(poly.vertices) == 3:
                verts = poly.vertices
                for i in range(3):
                    B = verts[i]
                    A = verts[(i - 1) % 3]
                    C = verts[(i + 1) % 3]

                    angB = self.kb.get_or_create_angle(A, B, C)
                    if angB.is_right or angB.degrees == 90.0:
                        angA = self.kb.get_or_create_angle(B, A, C)
                        ab = self.kb.get_or_create_segment(A, B)  # adjacent to A
                        bc = self.kb.get_or_create_segment(B, C)  # opposite to A
                        ac = self.kb.get_or_create_segment(A, C)  # hypotenuse

                        # If angle A and adjacent AB are known -> compute opposite BC via tangent
                        if angA.degrees is not None and ab.length is not None and bc.length is None:
                            rad = math.radians(angA.degrees)
                            opp = round(ab.length * math.tan(rad), 4)
                            bc.length = opp
                            self.steps.append(GeometricProofStep(
                                step_num=self.step_counter,
                                claim=f"Opposite side |{B}{C}| = {opp}",
                                latex=rf"|{B}{C}| = |{A}{B}| \cdot \tan({angA.degrees}^\circ) = {ab.length} \cdot \tan({angA.degrees}^\circ) = {opp}",
                                justification=f"By the tangent ratio in right triangle {poly.name}: tan(angle) = opposite / adjacent.",
                                theorem="Right Triangle Trigonometric Ratios",
                                operands=[f"{A}{B}", f"{B}{C}", angA.id]
                            ))
                            self.step_counter += 1
                            inferred += 1

                        # If angle A and hypotenuse AC are known -> compute opposite BC via sine
                        if angA.degrees is not None and ac.length is not None and bc.length is None:
                            rad = math.radians(angA.degrees)
                            opp = round(ac.length * math.sin(rad), 4)
                            bc.length = opp
                            self.steps.append(GeometricProofStep(
                                step_num=self.step_counter,
                                claim=f"Opposite side |{B}{C}| = {opp}",
                                latex=rf"|{B}{C}| = |{A}{C}| \cdot \sin({angA.degrees}^\circ) = {ac.length} \cdot \sin({angA.degrees}^\circ) = {opp}",
                                justification=f"By the sine ratio in right triangle {poly.name}: sin(angle) = opposite / hypotenuse.",
                                theorem="Right Triangle Trigonometric Ratios",
                                operands=[f"{A}{C}", f"{B}{C}", angA.id]
                            ))
                            self.step_counter += 1
                            inferred += 1
        return inferred

    def _apply_similarity_proportions(self) -> int:
        """If triangle ABC ~ triangle DEF, side ratios are equal."""
        inferred = 0
        for rel in self.kb.relations:
            if rel.relation_type == "similar" and len(rel.operands) >= 2:
                t1_name, t2_name = rel.operands[0], rel.operands[1]
                ratio = rel.metadata.get("ratio")
                if len(t1_name) == 3 and len(t2_name) == 3:
                    A, B, C = t1_name[0], t1_name[1], t1_name[2]
                    D, E, F = t2_name[0], t2_name[1], t2_name[2]

                    pairs = [
                        (self.kb.get_or_create_segment(A, B), self.kb.get_or_create_segment(D, E)),
                        (self.kb.get_or_create_segment(B, C), self.kb.get_or_create_segment(E, F)),
                        (self.kb.get_or_create_segment(A, C), self.kb.get_or_create_segment(D, F))
                    ]

                    # Determine ratio if unknown
                    if ratio is None:
                        for s1, s2 in pairs:
                            if s1.length is not None and s2.length is not None and s2.length > 0:
                                ratio = round(s1.length / s2.length, 4)
                                rel.metadata["ratio"] = ratio
                                break

                    # Infer missing lengths
                    if ratio is not None:
                        for s1, s2 in pairs:
                            if s1.length is not None and s2.length is None:
                                s2.length = round(s1.length / ratio, 4)
                                self.steps.append(GeometricProofStep(
                                    step_num=self.step_counter,
                                    claim=f"Side |{s2.start}{s2.end}| = {s2.length}",
                                    latex=rf"\frac{{|{s1.start}{s1.end}|}}{{|{s2.start}{s2.end}|}} = {ratio} \implies |{s2.start}{s2.end}| = {s2.length}",
                                    justification=f"Corresponding sides of similar triangles {t1_name} ~ {t2_name} are in proportion.",
                                    theorem="Similar Triangle Proportionality Theorem",
                                    operands=[f"{s1.start}{s1.end}", f"{s2.start}{s2.end}"]
                                ))
                                self.step_counter += 1
                                inferred += 1
                            elif s2.length is not None and s1.length is None:
                                s1.length = round(s2.length * ratio, 4)
                                self.steps.append(GeometricProofStep(
                                    step_num=self.step_counter,
                                    claim=f"Side |{s1.start}{s1.end}| = {s1.length}",
                                    latex=rf"|{s1.start}{s1.end}| = |{s2.start}{s2.end}| \cdot {ratio} = {s1.length}",
                                    justification=f"Corresponding sides of similar triangles {t1_name} ~ {t2_name} are in proportion.",
                                    theorem="Similar Triangle Proportionality Theorem",
                                    operands=[f"{s1.start}{s1.end}", f"{s2.start}{s2.end}"]
                                ))
                                self.step_counter += 1
                                inferred += 1
        return inferred
