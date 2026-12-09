import sys
import os

# Add backend directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine.geometry_pipeline.nlp_parser import parse_geometry_question_heuristic
from engine.geometry_pipeline.solver_engine import solve_generic_geometry_problem, solve_right_triangle_problem
from engine.geometry_pipeline.diagram_builder import build_diagram_for_problem
from engine.geometry_pipeline.validator import validate_geometry_solution
from engine.geometry_pipeline.explainer import generate_teacher_insights

def test_3d_plane_problem():
    query = """3D Analytic & Vector Geometry ProblemIn a three-dimensional Cartesian coordinate system, the plane Pi intersects the coordinate axes at points A(6, 0, 0), B(0, 3, 0), and C(0, 0, 2). Let O(0, 0, 0) denote the origin.QuestionsPlane Equation: Find the standard Cartesian equation of the plane Pi in the form Ax + By + Cz + D = 0.Distance to the Plane: Calculate the shortest distance from the origin O to the plane Pi.Orthogonal Projection: Let H be the projection of the origin O onto the plane Pi. Find the coordinates of H.Geometric Property:Show that vecOH cdot vecBC = 0, vecOH cdot vecAC = 0, and vecOH cdot vecAB = 0.Prove that H is the orthocenter (intersection of the altitudes) of triangle ABC."""
    
    # 1. NLP Parser
    model = parse_geometry_question_heuristic(query)
    assert "3D" in model.shape_type, f"Expected 3D shape type, got {model.shape_type}"
    assert len(model.target_questions) == 4, f"Expected 4 sub-questions, got {len(model.target_questions)}"
    
    # 2. Solver Engine
    parts, steps, ctx = solve_generic_geometry_problem(model)
    assert len(parts) == 4, f"Expected 4 solution parts, got {len(parts)}"
    assert ctx["shape_type"] == "3d_cartesian_plane"
    assert "x + 2y + 3z - 6 = 0" in parts[0].answer_latex or "x + 2y + 3z" in parts[0].answer_latex
    assert abs(ctx["distance"] - (6.0 / (14.0**0.5))) < 1e-4
    assert abs(ctx["point_H"][0] - 3/7) < 1e-4
    assert abs(ctx["point_H"][1] - 6/7) < 1e-4
    assert abs(ctx["point_H"][2] - 9/7) < 1e-4
    assert ctx["dot_OH_BC"] == 0.0
    assert ctx["dot_AH_BC"] == 0.0
    assert ctx["dot_BH_AC"] == 0.0
    assert ctx["dot_CH_AB"] == 0.0
    
    # 3. Diagram Builder
    diagram = build_diagram_for_problem(model, ctx)
    assert "3D" in diagram.title
    assert len(diagram.points) >= 5
    assert len(diagram.segments) >= 6
    assert len(diagram.polygons) >= 1
    
    # 4. Validator
    val = validate_geometry_solution(ctx, steps)
    assert val.is_valid, f"Validation failed with warnings: {val.warnings}"
    assert len(val.checks) >= 3
    
    # 5. Explainer
    teacher = generate_teacher_insights(model, ctx)
    assert len(teacher.key_theorems) >= 3
    assert len(teacher.socratic_prompts) >= 2
    
    print("test_3d_plane_problem: PASSED")

def test_right_triangle_zero_division_guard():
    # Test that even with zero or empty coordinates, solve_right_triangle_problem never throws ZeroDivisionError
    dummy_model = parse_geometry_question_heuristic("Right triangle with sides 0 and 0 and right angle at C")
    parts, steps, ctx = solve_right_triangle_problem(dummy_model)
    assert len(parts) == 3
    assert ctx["area_triangle"] > 0
    assert ctx["ratio"] >= 0
    
    # Test diagram builder guard
    d = build_diagram_for_problem(dummy_model, ctx)
    assert len(d.points) > 0
    print("test_right_triangle_zero_division_guard: PASSED")


def test_many_sections_triangle_problem():
    query = """Given right triangle ABC with right angle at C, AC = 6, BC = 8.
a. Find the hypotenuse AB.
b. Calculate the area of triangle ABC.
c. Find the perimeter of triangle ABC.
d. Find the inradius r of the inscribed circle.
e. Find the circumradius R of the circumscribed circle.
f. Find the altitude from vertex C to the hypotenuse AB.
g. Find the median from vertex C."""
    model = parse_geometry_question_heuristic(query)
    assert len(model.target_questions) == 7, f"Expected 7 sections, got {len(model.target_questions)}"

    parts, steps, ctx = solve_generic_geometry_problem(model)
    assert len(parts) == 7, f"Expected 7 solved parts, got {len(parts)}"
    assert [p.part_id for p in parts] == ["a", "b", "c", "d", "e", "f", "g"]
    assert "10" in parts[0].answer_latex
    assert "24" in parts[1].answer_latex
    assert "24" in parts[2].answer_latex
    assert "2" in parts[3].answer_latex
    assert "5" in parts[4].answer_latex
    assert "4.8" in parts[5].answer_latex
    assert "5" in parts[6].answer_latex

    diagram = build_diagram_for_problem(model, ctx)
    assert len(diagram.points) >= 3
    assert "Triangle ABC" in diagram.title and "10" in diagram.title
    assert len(diagram.circles) == 2
    val = validate_geometry_solution(ctx, steps)
    assert val.is_valid, f"Validation failed: {val.warnings}"
    print("test_many_sections_triangle_problem: PASSED")


def test_many_sections_coordinate_and_hebrew():
    coord_query = """In the coordinate plane, triangle ABC has vertices A(0, 0), B(6, 0), and C(0, 8).
(1) Find the length of AB.
(2) Find the midpoint of BC.
(3) Find the slope of BC.
(4) Find the equation of line BC.
(5) Find the centroid of triangle ABC.
(6) Prove that triangle ABC is a right triangle."""
    model = parse_geometry_question_heuristic(coord_query)
    assert len(model.target_questions) == 6, f"Expected 6 sections, got {len(model.target_questions)}"
    parts, steps, ctx = solve_generic_geometry_problem(model)
    assert len(parts) == 6
    assert "6" in parts[0].answer_latex
    assert "(3, 4)" in parts[1].answer_latex
    assert "-1.3333" in parts[2].answer_latex
    assert "y = -1.3333x + 8" in parts[3].answer_latex
    assert "(2, 2.6667)" in parts[4].answer_latex
    assert "Right Triangle" in parts[5].answer_latex
    c_diag = build_diagram_for_problem(model, ctx)
    assert "Coordinate Geometry" in c_diag.title
    assert any(p.name == "G" for p in c_diag.points)
    assert any("A(0, 0)" in p.label for p in c_diag.points)

    hebrew_query = """נתון משולש ישר זווית ABC עם right angle at C, AC = 3, BC = 4.
א. מצא את היתר AB.
ב. חשב את שטח המשולש.
ג. חשב את היקף המשולש.
ד. מצא את רדיוס המעגל החסום."""
    h_model = parse_geometry_question_heuristic(hebrew_query)
    assert len(h_model.target_questions) == 4, f"Expected 4 Hebrew sections, got {len(h_model.target_questions)}"
    h_parts, _, _ = solve_generic_geometry_problem(h_model)
    assert len(h_parts) == 4
    assert "5" in h_parts[0].answer_latex
    assert "6" in h_parts[1].answer_latex
    assert "12" in h_parts[2].answer_latex
    assert "1" in h_parts[3].answer_latex

    # Also test main solver geometry.solve_geometry delegation
    from engine.geometry import solve_geometry
    sol_str, sol_steps = solve_geometry(coord_query)
    assert "(1)" in sol_str and "(6)" in sol_str and len(sol_steps) >= 6
    print("test_many_sections_coordinate_and_hebrew: PASSED")


def test_bagrut_median_triangle_no_space_markers():
    query = (
        r'In triangle $ABC$, $BD$ is a median to side $AC$. Point $E$ lies on side $BC$.'
        r'$BD$ and $AE$ intersect at point $P$ (see diagram).Given: $BP : PD = 3 : 1$ '
        r'(Note: the "1" shifted in the copied text).Let us denote: $AB = k$, $\angle BAP = \alpha$, '
        r'$\angle ABP = \beta$ (and $\alpha + \beta < 180^\circ$).a. Express the lengths of segments $AP$ '
        r'and $BP$ in terms of $\alpha$, $\beta$, and $k$.It is given that $AE$ and $BD$ are perpendicular '
        r'to each other, and that the area of triangle $ABD$ is $0.28k^2$.b. Find the size of angle $\alpha$.'
        r'c. Find the ratio between the radius of the circumcircle of triangle $AEC$ and the radius of the '
        r'circumcircle of triangle $AEB$.d. Find the length of the radius of the circumcircle of triangle $AEC$, '
        r'given that $\angle ABC = 90^\circ$. Express your answer in terms of $k$.'
    )
    model = parse_geometry_question_heuristic(query)
    assert len(model.target_questions) == 4, f"Expected 4 sections, got {len(model.target_questions)}"
    assert [q["part_id"] for q in model.target_questions] == ["a", "b", "c", "d"]

    parts, steps, ctx = solve_generic_geometry_problem(model)
    assert len(parts) == 4
    assert r"\sin(\alpha + \beta)" in parts[0].answer_latex
    assert "28.57" in parts[1].answer_latex and "61.43" in parts[1].answer_latex
    assert "1.7852" in parts[2].answer_latex
    assert "1.0163" in parts[3].answer_latex and "1.0328" in parts[3].answer_latex

    diagram = build_diagram_for_problem(model, ctx)
    assert "Median BD" in diagram.title
    assert {p.name for p in diagram.points} == {"A", "B", "C", "D", "E", "P"}
    assert any("AE ⊥ BD" in (s.length_label or "") for s in diagram.segments)
    assert len(diagram.circles) == 1 and "AEC" in diagram.circles[0].label
    val = validate_geometry_solution(ctx, steps)
    assert val.is_valid, f"Validation failed: {val.warnings}"
    print("test_bagrut_median_triangle_no_space_markers: PASSED")


if __name__ == "__main__":
    test_3d_plane_problem()
    test_right_triangle_zero_division_guard()
    test_many_sections_triangle_problem()
    test_many_sections_coordinate_and_hebrew()
    test_bagrut_median_triangle_no_space_markers()
    print("ALL GEOMETRY TESTS PASSED!")

