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

if __name__ == "__main__":
    test_3d_plane_problem()
    test_right_triangle_zero_division_guard()
    print("ALL GEOMETRY TESTS PASSED!")

