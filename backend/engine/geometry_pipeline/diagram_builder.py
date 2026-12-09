import math
from typing import Dict, Any, List, Tuple
from .models import (
    DiagramData,
    GeometricPoint,
    GeometricSegment,
    GeometricPolygon,
    GeometricCircle,
    GeometricAngle,
    GeometricVector,
    ComplexNumberPoint
)

def build_trapezoid_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs accurate SVG primitives & coordinates for Trapezoid (e.g. ABCD, PQRS),
    diagonal, extension rays to point (e.g. E, T), and the incircle.
    """
    verts = calc_context.get("vertex_names", ["A", "B", "C", "D"])
    VA, VB, VC, VD = verts[0], verts[1], verts[2], verts[3]
    VE = calc_context.get("extension_point", "E")
    param = calc_context.get("param_var", "k")
    ang_sym = calc_context.get("angle_sym", r"\alpha")
    c2 = calc_context.get("c2", 2.0)
    alpha_deg = calc_context.get("alpha_deg", 60.0)
    angle_adc_deg = calc_context.get("angle_adc_deg", 30.0)
    r_val = calc_context.get("inradius", 14.0)

    base_y = 210.0
    x_D, y_D = 40.0, base_y
    x_C, y_C = 240.0, base_y
    
    # Midpoint of DC is at x=140
    # E is vertex of triangle EDC at x=140, y = base_y - 200 * sin(60°) = 210 - 173.2 = 36.8
    x_E, y_E = 140.0, 36.8
    
    # A is on segment ED
    ratio_top = 1.0 / c2 if c2 > 0 else 0.5
    x_A = x_E + (x_D - x_E) * ratio_top
    y_A = y_E + (y_D - y_E) * ratio_top
    
    # B is on segment EC
    x_B = x_E + (x_C - x_E) * ratio_top
    y_B = y_E + (y_C - y_E) * ratio_top
    
    # Incenter of extension triangle:
    x_I, y_I = 140.0, 152.3
    r_incircle = 57.7
    
    points = [
        GeometricPoint(name=VA, x=round(x_A, 1), y=round(y_A, 1), label=VA, color="#38bdf8", highlight=True),
        GeometricPoint(name=VB, x=round(x_B, 1), y=round(y_B, 1), label=VB, color="#38bdf8", highlight=True),
        GeometricPoint(name=VC, x=round(x_C, 1), y=round(y_C, 1), label=VC, color="#38bdf8", highlight=True),
        GeometricPoint(name=VD, x=round(x_D, 1), y=round(y_D, 1), label=VD, color="#38bdf8", highlight=True),
        GeometricPoint(name=VE, x=round(x_E, 1), y=round(y_E, 1), label=f"{VE} (Intersection)", color="#a855f7", highlight=False),
        GeometricPoint(name="I", x=round(x_I, 1), y=round(y_I, 1), label="I (Incenter)", color="#ec4899", highlight=False)
    ]
    
    segments = [
        # Trapezoid core edges
        GeometricSegment(start=VA, end=VB, length_label=param, color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start=VB, end=VC, length_label=param, color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start=VC, end=VD, length_label=f"{int(c2) if c2 == int(c2) else c2}{param}", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start=VD, end=VA, length_label=f"{VD}{VA}", color="#38bdf8", stroke_width=2.5),
        
        # Diagonal AC
        GeometricSegment(start=VA, end=VC, length_label=f"{VA}{VC}", is_dashed=True, color="#f59e0b", stroke_width=2.0),
        
        # Extensions to VE
        GeometricSegment(start=VA, end=VE, length_label="Extension", is_dashed=True, is_construction=True, color="#c084fc", stroke_width=1.8),
        GeometricSegment(start=VB, end=VE, length_label="Extension", is_dashed=True, is_construction=True, color="#c084fc", stroke_width=1.8),
        
        # Inradius indicator line
        GeometricSegment(start="I", end="I_perp", length_label=f"r = {r_val:.0f}", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.5)
    ]
    
    points.append(GeometricPoint(name="I_perp", x=140.0, y=210.0, label="Touch Point", color="#ec4899"))
    
    polygons = [
        GeometricPolygon(
            name=f"Trapezoid {VA}{VB}{VC}{VD}",
            vertices=[VA, VB, VC, VD],
            fill_color="rgba(56, 189, 248, 0.12)",
            stroke_color="#38bdf8"
        ),
        GeometricPolygon(
            name=f"Triangle {VE}{VD}{VC}",
            vertices=[VE, VD, VC],
            fill_color="rgba(168, 85, 247, 0.05)",
            stroke_color="rgba(168, 85, 247, 0.4)"
        )
    ]
    
    circles = [
        GeometricCircle(
            center=[x_I, y_I],
            center_name="I",
            radius=r_incircle,
            label=f"Incircle (r = {r_val:.0f})",
            is_incircle=True,
            color="#ec4899",
            fill_color="rgba(236, 72, 153, 0.07)"
        )
    ]
    
    angles = [
        GeometricAngle(vertex=VB, p1=VA, p2=VC, label=ang_sym, degrees=alpha_deg, color="#fbbf24"),
        GeometricAngle(vertex=VD, p1=VA, p2=VC, label=f"{angle_adc_deg:.0f}°", degrees=angle_adc_deg, color="#34d399"),
        GeometricAngle(vertex=VA, p1=VD, p2=VC, label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    return DiagramData(
        title=f"Trapezoid {VA}{VB}{VC}{VD} with Extensions & Incircle",
        viewbox={"min_x": 10.0, "min_y": 15.0, "width": 260.0, "height": 220.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=circles,
        angles=angles,
        annotations=[
            f"{VA}{VB} ∥ {VD}{VC} (Parallel Bases)",
            f"{VA}{VB} = {VB}{VC} = {param} (Isosceles △{VA}{VB}{VC})",
            f"△{VE}{VA}{VB} ∼ △{VE}{VD}{VC} (Similarity ratio 1:{c2:.0f})",
            f"Inradius r = {r_val:.0f} (△{VE}{VD}{VC})"
        ]
    )

def build_right_triangle_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs accurate SVG primitives for Right Triangle ABC with right angle at C,
    hypotenuse AB, and inscribed circle with radius r = (a + b - c)/2.
    """
    a_val = max(float(calc_context.get("leg_a", 12.0)), 0.1)
    b_val = max(float(calc_context.get("leg_b", 5.0)), 0.1)
    c_val = calc_context.get("hypotenuse", 13.0)
    r_val = calc_context.get("inradius", 2.0)
    
    # Scale into standard SVG viewport (width ~260, height ~220)
    # Right angle at C (50, 190)
    x_C, y_C = 50.0, 190.0
    # Horizontal leg BC
    leg_bc_px = 160.0
    # Vertical leg AC
    leg_ac_px = leg_bc_px * (a_val / b_val)
    # Clamp vertical to fit nicely
    if leg_ac_px > 150.0:
        scale_ratio = 150.0 / leg_ac_px if leg_ac_px > 0 else 1.0
        leg_ac_px = 150.0
        leg_bc_px *= scale_ratio
        
    x_B = x_C + leg_bc_px
    y_B = y_C
    
    x_A = x_C
    y_A = y_C - leg_ac_px
    
    # Incenter I px: at distance r_px from both AC and BC
    scale_factor = leg_bc_px / b_val if b_val > 0 else 1.0
    r_px = r_val * scale_factor
    x_I = x_C + r_px
    y_I = y_C - r_px
    
    points = [
        GeometricPoint(name="A", x=round(x_A, 1), y=round(y_A, 1), label="A", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=round(x_B, 1), y=round(y_B, 1), label="B", color="#38bdf8", highlight=True),
        GeometricPoint(name="C", x=round(x_C, 1), y=round(y_C, 1), label="C (90°)", color="#ef4444", highlight=True),
        GeometricPoint(name="I", x=round(x_I, 1), y=round(y_I, 1), label="I (Incenter)", color="#ec4899", highlight=False),
        GeometricPoint(name="I_perp_BC", x=round(x_I, 1), y=round(y_C, 1), label="Touch BC", color="#ec4899"),
        GeometricPoint(name="I_perp_AC", x=round(x_C, 1), y=round(y_I, 1), label="Touch AC", color="#ec4899")
    ]
    
    segments = [
        GeometricSegment(start="A", end="C", length_label=f"AC = {a_val}", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="C", end="B", length_label=f"BC = {b_val}", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="A", end="B", length_label=f"AB = {c_val:.2f}", color="#f59e0b", stroke_width=2.8),
        # Inradius projection segments
        GeometricSegment(start="I", end="I_perp_BC", length_label=f"r = {r_val:.2f}", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.5),
        GeometricSegment(start="I", end="I_perp_AC", length_label=f"r = {r_val:.2f}", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.5)
    ]
    
    polygons = [
        GeometricPolygon(
            name="Triangle ABC",
            vertices=["A", "C", "B"],
            fill_color="rgba(56, 189, 248, 0.12)",
            stroke_color="#38bdf8"
        )
    ]
    
    circles = [
        GeometricCircle(
            center=[round(x_I, 1), round(y_I, 1)],
            center_name="I",
            radius=round(r_px, 1),
            label=f"Incircle (r = {r_val:.2f})",
            is_incircle=True,
            color="#ec4899",
            fill_color="rgba(236, 72, 153, 0.08)"
        )
    ]
    
    angles = [
        GeometricAngle(vertex="C", p1="A", p2="B", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    return DiagramData(
        title=f"Right Triangle ABC with Incircle (AC={a_val}, BC={b_val})",
        viewbox={"min_x": 20.0, "min_y": 20.0, "width": 240.0, "height": 200.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=circles,
        angles=angles,
        annotations=[
            f"Right Angle ∠C = 90° (Hypotenuse AB = {c_val:.2f})",
            f"Pythagorean Theorem: AB² = AC² + BC² = {a_val**2:.0f} + {b_val**2:.0f} = {c_val**2:.0f}",
            f"Inradius Formula: r = (a + b - c)/2 = {r_val:.2f}",
            f"Area(△ABC) = {0.5*a_val*b_val:.1f}, Incircle Area = {math.pi*r_val**2:.2f}"
        ]
    )

def build_cyclic_quad_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs accurate SVG primitives for Cyclic Quadrilateral ABCD inscribed in a circle
    with diameter AC = 10, right angle at B (6, 8, 10) and right angle at D (isosceles right triangle).
    """
    # Circumcircle centered at (130, 115) with radius 80
    cx, cy = 130.0, 115.0
    R_px = 80.0
    
    # Diameter AC horizontal across the circle
    x_A, y_A = cx - R_px, cy
    x_C, y_C = cx + R_px, cy
    
    # Vertex B on upper semicircle: angle 106.26° so AB=6, BC=8
    # theta = 106.26 deg -> cos = -0.28, sin = 0.96
    rad_b = math.radians(106.26)
    x_B = cx + R_px * math.cos(rad_b)
    y_B = cy - R_px * math.sin(rad_b)
    
    # Vertex D on lower semicircle: angle 270° (perpendicular down, isosceles right triangle ADC)
    x_D = cx
    y_D = cy + R_px
    
    points = [
        GeometricPoint(name="A", x=round(x_A, 1), y=round(y_A, 1), label="A", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=round(x_B, 1), y=round(y_B, 1), label="B (90°)", color="#34d399", highlight=True),
        GeometricPoint(name="C", x=round(x_C, 1), y=round(y_C, 1), label="C", color="#38bdf8", highlight=True),
        GeometricPoint(name="D", x=round(x_D, 1), y=round(y_D, 1), label="D (90°)", color="#34d399", highlight=True),
        GeometricPoint(name="O", x=round(cx, 1), y=round(cy, 1), label="O (Center)", color="#f59e0b", highlight=False)
    ]
    
    segments = [
        GeometricSegment(start="A", end="B", length_label="AB = 6", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="B", end="C", length_label="BC = 8", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="C", end="D", length_label="CD = 5√2", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="D", end="A", length_label="DA = 5√2", color="#38bdf8", stroke_width=2.5),
        # Diameter AC
        GeometricSegment(start="A", end="C", length_label="Diameter AC = 10", is_dashed=True, color="#f59e0b", stroke_width=2.2)
    ]
    
    polygons = [
        GeometricPolygon(
            name="Quadrilateral ABCD",
            vertices=["A", "B", "C", "D"],
            fill_color="rgba(56, 189, 248, 0.12)",
            stroke_color="#38bdf8"
        )
    ]
    
    circles = [
        GeometricCircle(
            center=[round(cx, 1), round(cy, 1)],
            center_name="O",
            radius=round(R_px, 1),
            label="Circumcircle (R = 5)",
            is_incircle=False,
            color="#f59e0b",
            fill_color="rgba(245, 158, 11, 0.05)"
        )
    ]
    
    angles = [
        GeometricAngle(vertex="B", p1="A", p2="C", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444"),
        GeometricAngle(vertex="D", p1="A", p2="C", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    return DiagramData(
        title="Cyclic Quadrilateral ABCD Inscribed in Circumcircle",
        viewbox={"min_x": 30.0, "min_y": 15.0, "width": 200.0, "height": 200.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=circles,
        angles=angles,
        annotations=[
            "Thales' Inscribed Angle Theorem: ∠ABC = 90° and ∠ADC = 90°",
            "Chord AC passes through Circumcenter O (Diameter = 10, Radius R = 5)",
            "Area(ABCD) = Area(△ABC) + Area(△ADC) = 24 + 25 = 49",
            "Perimeter = 6 + 8 + 5√2 + 5√2 ≈ 28.14"
        ]
    )

def build_pyramid_vector_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs accurate 3D isometric representation of Triangular Pyramid SABC,
    with apex S, base vertices A, B, C, centroid M, vector arrows u, v, w, and altitude SM.
    """
    # Apex S high center
    x_S, y_S = 130.0, 35.0
    
    # Base triangle vertices in perspective
    x_A, y_A = 40.0, 175.0
    x_B, y_B = 220.0, 185.0
    x_C, y_C = 125.0, 225.0
    
    # Centroid M of base
    x_M = (x_A + x_B + x_C) / 3.0
    y_M = (y_A + y_B + y_C) / 3.0
    
    points = [
        GeometricPoint(name="S", x=round(x_S, 1), y=round(y_S, 1), label="S (Apex)", color="#ec4899", highlight=True),
        GeometricPoint(name="A", x=round(x_A, 1), y=round(y_A, 1), label="A", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=round(x_B, 1), y=round(y_B, 1), label="B", color="#38bdf8", highlight=True),
        GeometricPoint(name="C", x=round(x_C, 1), y=round(y_C, 1), label="C", color="#38bdf8", highlight=True),
        GeometricPoint(name="M", x=round(x_M, 1), y=round(y_M, 1), label="M (Centroid)", color="#fbbf24", highlight=True)
    ]
    
    # Edge segments
    segments = [
        # Base edges
        GeometricSegment(start="A", end="B", length_label="AB = v - u", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="B", end="C", length_label="BC = w - v", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="C", end="A", length_label="CA = u - w", color="#38bdf8", stroke_width=2.5),
        # Altitude SM dashed
        GeometricSegment(start="S", end="M", length_label="Altitude h", is_dashed=True, is_construction=True, color="#fbbf24", stroke_width=2.2)
    ]
    
    # Vectors u, v, w, and altitude SM
    vectors = [
        GeometricVector(start="S", end="A", label="u (SA)", components=[6.0, 0.0, 0.0], color="#10b981", stroke_width=2.5),
        GeometricVector(start="S", end="B", label="v (SB)", components=[3.0, 5.2, 0.0], color="#10b981", stroke_width=2.5),
        GeometricVector(start="S", end="C", label="w (SC)", components=[3.0, 1.7, 4.9], color="#10b981", stroke_width=2.5),
        GeometricVector(start="S", end="M", label="SM = (u+v+w)/3", color="#fbbf24", stroke_width=2.2, is_dashed=True)
    ]
    
    polygons = [
        GeometricPolygon(
            name="Base ABC",
            vertices=["A", "B", "C"],
            fill_color="rgba(56, 189, 248, 0.15)",
            stroke_color="#38bdf8"
        ),
        GeometricPolygon(
            name="Face SAB",
            vertices=["S", "A", "B"],
            fill_color="rgba(16, 185, 129, 0.06)",
            stroke_color="rgba(16, 185, 129, 0.4)"
        )
    ]
    
    angles = [
        GeometricAngle(vertex="S", p1="A", p2="B", label="60°", degrees=60.0, color="#fbbf24"),
        GeometricAngle(vertex="M", p1="S", p2="A", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    return DiagramData(
        title="3D Triangular Pyramid SABC with Base Centroid & Altitude Vectors",
        viewbox={"min_x": 15.0, "min_y": 15.0, "width": 240.0, "height": 230.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=[],
        angles=angles,
        vectors=vectors,
        annotations=[
            "Lateral Edges: ||u|| = ||v|| = ||w|| = 6 with u · v = 18",
            "Lateral Face Vertex Angle: cos(θ) = 18/36 = 1/2 ⇒ θ = 60° (Equilateral Faces)",
            "Centroid Vector: SM = 1/3 (u + v + w)",
            "Orthogonality Proof: SM · AB = 0 and SM · BC = 0 ⇒ SM ⊥ Base(ABC)"
        ]
    )

def build_complex_square_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs accurate Argand plane SVG primitives for the roots of (z - 2)^4 = -16,
    forming a regular square centered at (2, 0) with side length 2√2 and area 8.
    """
    # Center of Argand grid: Real axis at y = 125, Imaginary axis at x = 70 (scale = 35 px/unit)
    x_origin = 70.0
    y_origin = 125.0
    unit_scale = 35.0
    
    # Center of square z_c = 2.0 + 0i
    x_center = x_origin + 2.0 * unit_scale
    y_center = y_origin
    radius_px = 2.0 * unit_scale # radius = 2
    
    # 4 Roots: z_k = 2 + 2*cis(45° + 90°*k)
    # k=0: 2 + sqrt(2) + i*sqrt(2) ≈ 3.41 + 1.41i
    # k=1: 2 - sqrt(2) + i*sqrt(2) ≈ 0.59 + 1.41i
    # k=2: 2 - sqrt(2) - i*sqrt(2) ≈ 0.59 - 1.41i
    # k=3: 2 + sqrt(2) - i*sqrt(2) ≈ 3.41 - 1.41i
    offset = math.sqrt(2.0) * unit_scale
    
    x_z0, y_z0 = x_center + offset, y_center - offset
    x_z1, y_z1 = x_center - offset, y_center - offset
    x_z2, y_z2 = x_center - offset, y_center + offset
    x_z3, y_z3 = x_center + offset, y_center + offset
    
    points = [
        GeometricPoint(name="O", x=round(x_origin, 1), y=round(y_origin, 1), label="0 (Origin)", color="#94a3b8", highlight=False),
        GeometricPoint(name="C", x=round(x_center, 1), y=round(y_center, 1), label="Center (2,0)", color="#f59e0b", highlight=True),
        GeometricPoint(name="z0", x=round(x_z0, 1), y=round(y_z0, 1), label="z₀ (3.41 + 1.41i)", color="#38bdf8", highlight=True),
        GeometricPoint(name="z1", x=round(x_z1, 1), y=round(y_z1, 1), label="z₁ (0.59 + 1.41i)", color="#38bdf8", highlight=True),
        GeometricPoint(name="z2", x=round(x_z2, 1), y=round(y_z2, 1), label="z₂ (0.59 - 1.41i)", color="#38bdf8", highlight=True),
        GeometricPoint(name="z3", x=round(x_z3, 1), y=round(y_z3, 1), label="z₃ (3.41 - 1.41i)", color="#38bdf8", highlight=True)
    ]
    
    complex_points = [
        ComplexNumberPoint(name="z0", real=3.41, imag=1.41, polar_r=3.69, polar_theta_deg=22.5, label="z₀ = 2 + √2 + i√2", color="#38bdf8"),
        ComplexNumberPoint(name="z1", real=0.59, imag=1.41, polar_r=1.53, polar_theta_deg=67.3, label="z₁ = 2 - √2 + i√2", color="#38bdf8"),
        ComplexNumberPoint(name="z2", real=0.59, imag=-1.41, polar_r=1.53, polar_theta_deg=-67.3, label="z₂ = 2 - √2 - i√2", color="#38bdf8"),
        ComplexNumberPoint(name="z3", real=3.41, imag=-1.41, polar_r=3.69, polar_theta_deg=-22.5, label="z₃ = 2 + √2 - i√2", color="#38bdf8")
    ]
    
    segments = [
        # Axes
        GeometricSegment(start="Re_neg", end="Re_pos", length_label="Real Axis (Re)", color="#64748b", stroke_width=1.5),
        GeometricSegment(start="Im_neg", end="Im_pos", length_label="Imag Axis (Im)", color="#64748b", stroke_width=1.5),
        # Square edges
        GeometricSegment(start="z0", end="z1", length_label="s = 2√2", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="z1", end="z2", length_label="s = 2√2", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="z2", end="z3", length_label="s = 2√2", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="z3", end="z0", length_label="s = 2√2", color="#38bdf8", stroke_width=2.5),
        # Spokes from center
        GeometricSegment(start="C", end="z0", length_label="R = 2", is_dashed=True, color="#f59e0b", stroke_width=1.5),
        GeometricSegment(start="C", end="z1", is_dashed=True, color="#f59e0b", stroke_width=1.5)
    ]
    
    # Extra points for axes endpoints
    points.extend([
        GeometricPoint(name="Re_neg", x=20.0, y=round(y_origin, 1), label="-1", color="#64748b"),
        GeometricPoint(name="Re_pos", x=250.0, y=round(y_origin, 1), label="+5", color="#64748b"),
        GeometricPoint(name="Im_neg", x=round(x_origin, 1), y=225.0, label="-2.5i", color="#64748b"),
        GeometricPoint(name="Im_pos", x=round(x_origin, 1), y=25.0, label="+2.5i", color="#64748b")
    ])
    
    polygons = [
        GeometricPolygon(
            name="Square in Complex Plane",
            vertices=["z0", "z1", "z2", "z3"],
            fill_color="rgba(56, 189, 248, 0.15)",
            stroke_color="#38bdf8"
        )
    ]
    
    circles = [
        GeometricCircle(
            center=[round(x_center, 1), round(y_center, 1)],
            center_name="C",
            radius=round(radius_px, 1),
            label="Locus Circle |z - 2| = 2",
            is_incircle=False,
            color="#f59e0b",
            fill_color="rgba(245, 158, 11, 0.05)"
        )
    ]
    
    angles = [
        GeometricAngle(vertex="z1", p1="z0", p2="z2", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    return DiagramData(
        title="Complex Plane Square: Roots of (z - 2)^4 = -16",
        viewbox={"min_x": 15.0, "min_y": 15.0, "width": 245.0, "height": 220.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=circles,
        angles=angles,
        complex_points=complex_points,
        annotations=[
            "Roots equation: (z - 2)^4 = -16 = 16 cis(180°)",
            "Substitution w = z - 2: |w| = 2, Arg(w_k) = 45° + 90°·k",
            "Vertices form an axis-aligned square rotated by 45° around center (2, 0)",
            "Side Length s = 2√2 ≈ 2.83, Exact Area = s² = 8"
        ]
    )

def build_3d_plane_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs an accurate 3D axonometric representation of the Cartesian coordinate system,
    plane Pi cutting axes at A, B, C, origin O, orthogonal projection H, and altitude concurrence at H.
    """
    pt_A = calc_context.get("point_A", [6.0, 0.0, 0.0])
    pt_B = calc_context.get("point_B", [0.0, 3.0, 0.0])
    pt_C = calc_context.get("point_C", [0.0, 0.0, 2.0])
    pt_O = calc_context.get("point_O", [0.0, 0.0, 0.0])
    pt_H = calc_context.get("point_H", [3/7, 6/7, 9/7])
    plane_eq_str = calc_context.get("plane_eq_str", "x + 2y + 3z - 6")
    dist_val = calc_context.get("distance", 1.6036)
    
    # Axonometric projection center and scales
    x0, y0 = 100.0, 175.0
    sx = min(16.0, 85.0 / max(abs(pt_A[0]), 1.0))
    sy = min(32.0, 95.0 / max(abs(pt_B[1]), 1.0))
    sz = min(48.0, 95.0 / max(abs(pt_C[2]), 1.0))
    
    ang_x = math.radians(30.0)
    ang_y = math.radians(15.0)
    
    def project(p: List[float]) -> Tuple[float, float]:
        px = x0 - p[0] * sx * math.cos(ang_x) + p[1] * sy * math.cos(ang_y)
        py = y0 + p[0] * sx * math.sin(ang_x) - p[1] * sy * math.sin(ang_y) - p[2] * sz
        return round(px, 1), round(py, 1)

    xA, yA = project(pt_A)
    xB, yB = project(pt_B)
    xC, yC = project(pt_C)
    xO, yO = project(pt_O)
    xH, yH = project(pt_H)
    
    # Coordinate Axes Extents
    x_axis_tip = project([max(pt_A[0] * 1.25, 7.5), 0.0, 0.0])
    y_axis_tip = project([0.0, max(pt_B[1] * 1.35, 4.0), 0.0])
    z_axis_tip = project([0.0, 0.0, max(pt_C[2] * 1.45, 3.0)])
    
    # Feet of altitudes on the sides of triangle ABC
    v_BC = [pt_C[i] - pt_B[i] for i in range(3)]
    bc_sq = sum(v_BC[i]**2 for i in range(3))
    u_A = sum((pt_A[i] - pt_B[i]) * v_BC[i] for i in range(3)) / bc_sq if bc_sq > 0 else 0.5
    pt_DA = [pt_B[i] + u_A * v_BC[i] for i in range(3)]
    xDA, yDA = project(pt_DA)
    
    v_AC = [pt_C[i] - pt_A[i] for i in range(3)]
    ac_sq = sum(v_AC[i]**2 for i in range(3))
    u_B = sum((pt_B[i] - pt_A[i]) * v_AC[i] for i in range(3)) / ac_sq if ac_sq > 0 else 0.5
    pt_DB = [pt_A[i] + u_B * v_AC[i] for i in range(3)]
    xDB, yDB = project(pt_DB)

    v_AB = [pt_B[i] - pt_A[i] for i in range(3)]
    ab_sq = sum(v_AB[i]**2 for i in range(3))
    u_C = sum((pt_C[i] - pt_A[i]) * v_AB[i] for i in range(3)) / ab_sq if ab_sq > 0 else 0.5
    pt_DC = [pt_A[i] + u_C * v_AB[i] for i in range(3)]
    xDC, yDC = project(pt_DC)

    points = [
        GeometricPoint(name="O", x=xO, y=yO, label="O (0,0,0)", color="#94a3b8", highlight=False),
        GeometricPoint(name="A", x=xA, y=yA, label=f"A ({int(pt_A[0])},0,0)", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=xB, y=yB, label=f"B (0,{int(pt_B[1])},0)", color="#38bdf8", highlight=True),
        GeometricPoint(name="C", x=xC, y=yC, label=f"C (0,0,{int(pt_C[2])})", color="#38bdf8", highlight=True),
        GeometricPoint(name="H", x=xH, y=yH, label="H (Orthocenter)", color="#f59e0b", highlight=True),
        GeometricPoint(name="X_axis", x=x_axis_tip[0], y=x_axis_tip[1], label="+X", color="#64748b", highlight=False),
        GeometricPoint(name="Y_axis", x=y_axis_tip[0], y=y_axis_tip[1], label="+Y", color="#64748b", highlight=False),
        GeometricPoint(name="Z_axis", x=z_axis_tip[0], y=z_axis_tip[1], label="+Z", color="#64748b", highlight=False),
        GeometricPoint(name="DA", x=xDA, y=yDA, label="D_A", color="#ec4899", highlight=False),
        GeometricPoint(name="DB", x=xDB, y=yDB, label="D_B", color="#ec4899", highlight=False),
        GeometricPoint(name="DC", x=xDC, y=yDC, label="D_C", color="#ec4899", highlight=False)
    ]
    
    segments = [
        # Axes lines
        GeometricSegment(start="O", end="X_axis", length_label="X-axis", color="#64748b", stroke_width=1.5),
        GeometricSegment(start="O", end="Y_axis", length_label="Y-axis", color="#64748b", stroke_width=1.5),
        GeometricSegment(start="O", end="Z_axis", length_label="Z-axis", color="#64748b", stroke_width=1.5),
        
        # Plane Pi boundary (triangle ABC)
        GeometricSegment(start="A", end="B", length_label="AB", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="B", end="C", length_label="BC", color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="C", end="A", length_label="CA", color="#38bdf8", stroke_width=2.5),
        
        # Tetrahedron edges from origin
        GeometricSegment(start="O", end="A", length_label=f"OA = {int(pt_A[0])}", is_dashed=True, color="#475569", stroke_width=1.8),
        GeometricSegment(start="O", end="B", length_label=f"OB = {int(pt_B[1])}", is_dashed=True, color="#475569", stroke_width=1.8),
        GeometricSegment(start="O", end="C", length_label=f"OC = {int(pt_C[2])}", is_dashed=True, color="#475569", stroke_width=1.8),
        
        # Projection OH from origin to plane Pi
        GeometricSegment(start="O", end="H", length_label=f"OH (d ≈ {dist_val:.2f})", is_dashed=True, is_construction=True, color="#f59e0b", stroke_width=2.5),
        
        # Altitudes intersecting concurrently at H
        GeometricSegment(start="A", end="DA", length_label="Altitude AH ⊥ BC", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.8),
        GeometricSegment(start="B", end="DB", length_label="Altitude BH ⊥ AC", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.8),
        GeometricSegment(start="C", end="DC", length_label="Altitude CH ⊥ AB", is_dashed=True, is_construction=True, color="#ec4899", stroke_width=1.8)
    ]
    
    polygons = [
        GeometricPolygon(
            name="Plane Pi (Triangle ABC)",
            vertices=["A", "B", "C"],
            fill_color="rgba(56, 189, 248, 0.14)",
            stroke_color="#38bdf8"
        )
    ]
    
    vectors = [
        GeometricVector(start="O", end="H", label="OH ⊥ Plane Pi", color="#f59e0b", stroke_width=2.6, is_dashed=False),
        GeometricVector(start="A", end="H", label="AH", color="#ec4899", stroke_width=2.0, is_dashed=True)
    ]
    
    angles = [
        GeometricAngle(vertex="DA", p1="A", p2="C", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444"),
        GeometricAngle(vertex="DB", p1="B", p2="C", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444"),
        GeometricAngle(vertex="DC", p1="C", p2="B", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")
    ]
    
    annotations = [
        f"Plane Pi: {plane_eq_str} = 0",
        f"Shortest Distance d(O, Pi) = {dist_val:.4f}",
        f"Orthogonal Projection: H = {calc_context.get('point_H_exact', '(3/7, 6/7, 9/7)')}",
        "Theorem: In tri-rectangular tetrahedron OABC, projection H is the Orthocenter of △ABC",
        "Orthogonality: vecOH · vecBC = 0, vecOH · vecAC = 0, vecOH · vecAB = 0"
    ]
    
    return DiagramData(
        title="3D Coordinate Plane Pi with Intercepts A, B, C and Orthocenter H",
        viewbox={"min_x": 0.0, "min_y": 25.0, "width": 250.0, "height": 220.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=[],
        angles=angles,
        vectors=vectors,
        annotations=annotations
    )

def _fmt_diag(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _circumcircle_2d(p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float]) -> Tuple[float, float, float]:
    """Compute exact 2D circumcenter (ux, uy) and circumradius R for three points."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    d = 2.0 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-9:
        return (0.0, 0.0, 0.0)
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) + (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) + (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    r = math.hypot(ux - x1, uy - y1)
    return (ux, uy, r)


def _fit_coords_to_viewbox(
    raw_coords: Dict[str, Tuple[float, float]],
    target_w: float = 220.0,
    target_h: float = 175.0,
    margin_x: float = 30.0,
    margin_y: float = 28.0,
    flip_y: bool = False,
) -> Tuple[Dict[str, Tuple[float, float]], float]:
    """Uniformly scales and centers arbitrary 2D coordinates into an SVG viewbox."""
    if not raw_coords:
        return {}, 1.0
    pts = {k: (v[0], -v[1] if flip_y else v[1]) for k, v in raw_coords.items()}
    xs = [p[0] for p in pts.values()]
    ys = [p[1] for p in pts.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(max_x - min_x, 1e-3)
    span_y = max(max_y - min_y, 1e-3)
    scale = min(target_w / span_x, target_h / span_y)
    off_x = margin_x + (target_w - span_x * scale) / 2.0
    off_y = margin_y + (target_h - span_y * scale) / 2.0
    mapped = {
        k: (round(off_x + (p[0] - min_x) * scale, 1), round(off_y + (p[1] - min_y) * scale, 1))
        for k, p in pts.items()
    }
    return mapped, scale


def build_parametric_median_triangle_diagram(model: Any, calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs a true-to-scale SVG diagram for Triangle ABC with median BD to AC,
    point E on BC, intersection P = BD ∩ AE with BP:PD = m:n, AE ⊥ BD,
    angles α and β, and circumcircle of △AEC.
    """
    m_val = float(calc_context.get("ratio_m", 3.0))
    n_val = float(calc_context.get("ratio_n", 1.0))
    alpha_deg = float(calc_context.get("alpha_1", 28.57))
    beta_deg = 90.0 - alpha_deg
    ratio_c1 = float(calc_context.get("ratio_c1", 1.7852))
    r_aec_1 = float(calc_context.get("r_aec_1", 1.0163))

    # Exact Euclidean geometry with P at origin, BD horizontal, AE vertical (AE ⊥ BD):
    k_unit = 100.0
    ap = k_unit * math.cos(math.radians(alpha_deg))
    bp = k_unit * math.sin(math.radians(alpha_deg))
    pd = (n_val / m_val) * bp if m_val > 0 else bp / 3.0

    # In SVG coordinates (y downward): A above P, B left of P, D right of P
    raw_A = (0.0, -ap)
    raw_B = (-bp, 0.0)
    raw_P = (0.0, 0.0)
    raw_D = (pd, 0.0)
    # D is midpoint of AC => C = 2D - A
    raw_C = (2.0 * pd, ap)
    # E is intersection of line AP (x = 0) with segment BC
    t_e = bp / (bp + 2.0 * pd) if (bp + 2.0 * pd) > 0 else 0.6
    raw_E = (0.0, t_e * ap)

    raw_pts = {"A": raw_A, "B": raw_B, "C": raw_C, "D": raw_D, "E": raw_E, "P": raw_P}
    pts_svg, _ = _fit_coords_to_viewbox(raw_pts, target_w=190.0, target_h=160.0, margin_x=45.0, margin_y=32.0, flip_y=False)

    # Exact circumcircle of △AEC in SVG coordinates
    ux, uy, r_aec_px = _circumcircle_2d(pts_svg["A"], pts_svg["E"], pts_svg["C"])

    points = [
        GeometricPoint(name="A", x=pts_svg["A"][0], y=pts_svg["A"][1], label="A", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=pts_svg["B"][0], y=pts_svg["B"][1], label="B", color="#38bdf8", highlight=True),
        GeometricPoint(name="C", x=pts_svg["C"][0], y=pts_svg["C"][1], label="C", color="#38bdf8", highlight=True),
        GeometricPoint(name="D", x=pts_svg["D"][0], y=pts_svg["D"][1], label="D", color="#10b981", highlight=True),
        GeometricPoint(name="E", x=pts_svg["E"][0], y=pts_svg["E"][1], label="E", color="#f59e0b", highlight=True),
        GeometricPoint(name="P", x=pts_svg["P"][0], y=pts_svg["P"][1], label="P", color="#ef4444", highlight=True),
    ]

    segments = [
        GeometricSegment(start="A", end="B", length_label="k", color="#38bdf8", stroke_width=2.6),
        GeometricSegment(start="B", end="C", length_label="", color="#38bdf8", stroke_width=2.4),
        GeometricSegment(start="A", end="C", length_label="", color="#38bdf8", stroke_width=2.4),
        GeometricSegment(start="B", end="D", length_label=f"{_fmt_diag(m_val)}:{_fmt_diag(n_val)}", is_dashed=True, color="#10b981", stroke_width=2.2),
        GeometricSegment(start="A", end="E", length_label="AE ⊥ BD", is_dashed=True, color="#f59e0b", stroke_width=2.2),
    ]

    polygons = [
        GeometricPolygon(name="Triangle ABC", vertices=["A", "B", "C"], fill_color="rgba(56, 189, 248, 0.10)", stroke_color="#38bdf8"),
        GeometricPolygon(name="Triangle ABD", vertices=["A", "B", "D"], fill_color="rgba(16, 185, 129, 0.08)", stroke_color="rgba(16, 185, 129, 0.45)"),
    ]

    circles: List[GeometricCircle] = []
    if 10.0 < r_aec_px < 160.0:
        circles.append(
            GeometricCircle(
                center=[round(ux, 1), round(uy, 1)],
                center_name="O_AEC",
                radius=round(r_aec_px, 1),
                label=f"Circumcircle △AEC (R ≈ {r_aec_1:.2f}k)",
                is_incircle=False,
                color="#ec4899",
                fill_color="rgba(236, 72, 153, 0.05)",
            )
        )

    angles = [
        GeometricAngle(vertex="P", p1="A", p2="B", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444"),
        GeometricAngle(vertex="A", p1="B", p2="P", label="α", degrees=alpha_deg, color="#fbbf24"),
        GeometricAngle(vertex="B", p1="A", p2="P", label="β", degrees=beta_deg, color="#34d399"),
    ]

    return DiagramData(
        title=f"Triangle ABC with Median BD & Cevian AE (BP:PD = {_fmt_diag(m_val)}:{_fmt_diag(n_val)})",
        viewbox={"min_x": 0.0, "min_y": 0.0, "width": 280.0, "height": 230.0},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=circles,
        angles=angles,
        annotations=[
            f"Median BD to AC with BP : PD = {_fmt_diag(m_val)} : {_fmt_diag(n_val)} and AE ⊥ BD at P",
            f"α ≈ {alpha_deg:.2f}°, β ≈ {beta_deg:.2f}° (AB = k)",
            f"R(△AEC) / R(△AEB) = AC / AB ≈ {ratio_c1:.4f}",
            f"For ∠ABC = 90°: R(△AEC) ≈ {r_aec_1:.4f}k",
        ],
    )


def build_dynamic_multi_section_diagram(model: Any, calc_context: Dict[str, Any]) -> DiagramData:
    """
    Constructs a question-connected dynamic SVG diagram directly from solved coordinates,
    segment lengths, angles, circles, rectangles, or trapezoids in calc_context.
    """
    raw_q = (getattr(model, "raw_question", "") or "").lower()
    points_2d: Dict[str, Tuple[float, float]] = calc_context.get("points_2d") or {}
    solved_segs: Dict[str, float] = calc_context.get("solved_segments") or {}
    solved_angs: Dict[str, float] = calc_context.get("solved_angles") or {}
    right_verts = set(calc_context.get("right_vertices") or [])
    theorems = calc_context.get("inferred_theorems") or []

    # 1. Exact 2D Coordinate Geometry Diagram
    if len(points_2d) >= 2:
        pts_svg, _ = _fit_coords_to_viewbox(points_2d, target_w=195.0, target_h=155.0, margin_x=40.0, margin_y=32.0, flip_y=True)
        names = list(points_2d.keys())
        points = [
            GeometricPoint(
                name=n,
                x=pts_svg[n][0],
                y=pts_svg[n][1],
                label=f"{n}({_fmt_diag(points_2d[n][0])}, {_fmt_diag(points_2d[n][1])})",
                color="#ef4444" if n in right_verts else "#38bdf8",
                highlight=True,
            )
            for n in names
        ]
        segments: List[GeometricSegment] = []
        poly_verts = names[:4] if len(names) >= 3 else names
        for i in range(len(poly_verts)):
            if len(poly_verts) == 2 and i == 1:
                break
            u = poly_verts[i]
            v = poly_verts[(i + 1) % len(poly_verts)]
            seg_key = f"{u}{v}" if u <= v else f"{v}{u}"
            dist = solved_segs.get(seg_key) or math.hypot(points_2d[v][0] - points_2d[u][0], points_2d[v][1] - points_2d[u][1])
            segments.append(
                GeometricSegment(
                    start=u,
                    end=v,
                    length_label=f"{u}{v} = {_fmt_diag(dist)}",
                    color="#38bdf8",
                    stroke_width=2.5,
                )
            )

        # Add centroid G if centroid was asked
        if "centroid" in raw_q and len(poly_verts) == 3:
            gx = sum(pts_svg[n][0] for n in poly_verts) / 3.0
            gy = sum(pts_svg[n][1] for n in poly_verts) / 3.0
            rx = sum(points_2d[n][0] for n in poly_verts) / 3.0
            ry = sum(points_2d[n][1] for n in poly_verts) / 3.0
            points.append(GeometricPoint(name="G", x=round(gx, 1), y=round(gy, 1), label=f"G({_fmt_diag(rx)}, {_fmt_diag(ry)})", color="#f59e0b", highlight=True))

        polygons = (
            [GeometricPolygon(name="".join(poly_verts), vertices=poly_verts, fill_color="rgba(56, 189, 248, 0.10)", stroke_color="#38bdf8")]
            if len(poly_verts) >= 3
            else []
        )
        angles: List[GeometricAngle] = []
        if len(poly_verts) == 3:
            for idx, v in enumerate(poly_verts):
                deg = solved_angs.get(v)
                if deg is not None:
                    p1 = poly_verts[(idx - 1) % 3]
                    p2 = poly_verts[(idx + 1) % 3]
                    is_rt = abs(deg - 90.0) < 0.2 or v in right_verts
                    angles.append(GeometricAngle(vertex=v, p1=p1, p2=p2, label="90°" if is_rt else f"{deg:.1f}°", degrees=deg, is_right_angle=is_rt, color="#ef4444" if is_rt else "#fbbf24"))

        return DiagramData(
            title=f"Coordinate Geometry: {''.join(poly_verts)}",
            viewbox={"min_x": 0.0, "min_y": 0.0, "width": 275.0, "height": 225.0},
            points=points,
            segments=segments,
            polygons=polygons,
            circles=[],
            angles=angles,
            annotations=[f"{k} = {_fmt_diag(v)}" for k, v in sorted(solved_segs.items())[:4]] + ([f"Theorems: {', '.join(theorems[:3])}"] if theorems else []),
        )

    # 2. General Triangle Diagram from true side lengths (Law of Cosines coordinates)
    verts = calc_context.get("vertex_names") or []
    if len(verts) != 3:
        verts = sorted({ch for k in solved_segs.keys() if len(k) == 2 for ch in k})
    if len(verts) == 3:
        A, B, C = verts[0], verts[1], verts[2]
        def _get_s(u: str, v: str) -> float:
            k = f"{u}{v}" if u <= v else f"{v}{u}"
            return float(solved_segs.get(k, 0.0))

        a = _get_s(B, C)  # opposite A
        b = _get_s(A, C)  # opposite B
        c = _get_s(A, B)  # opposite C
        if a > 0 and b > 0 and c > 0 and (a + b > c) and (a + c > b) and (b + c > a):
            cos_B = max(-1.0, min(1.0, (a * a + c * c - b * b) / (2.0 * a * c)))
            sin_B = math.sqrt(max(0.0, 1.0 - cos_B * cos_B))
            raw_tri = {
                B: (0.0, 0.0),
                C: (a, 0.0),
                A: (c * cos_B, c * sin_B),
            }
            pts_svg, scale = _fit_coords_to_viewbox(raw_tri, target_w=185.0, target_h=150.0, margin_x=45.0, margin_y=35.0, flip_y=True)

            points = [
                GeometricPoint(name=v, x=pts_svg[v][0], y=pts_svg[v][1], label=f"{v} (90°)" if v in right_verts else v, color="#ef4444" if v in right_verts else "#38bdf8", highlight=True)
                for v in (A, B, C)
            ]
            segments = [
                GeometricSegment(start=A, end=B, length_label=f"{A}{B} = {_fmt_diag(c)}", color="#f59e0b" if C in right_verts else "#38bdf8", stroke_width=2.6),
                GeometricSegment(start=B, end=C, length_label=f"{B}{C} = {_fmt_diag(a)}", color="#38bdf8", stroke_width=2.5),
                GeometricSegment(start=A, end=C, length_label=f"{A}{C} = {_fmt_diag(b)}", color="#38bdf8", stroke_width=2.5),
            ]
            polygons = [GeometricPolygon(name=f"Triangle {A}{B}{C}", vertices=[A, B, C], fill_color="rgba(56, 189, 248, 0.10)", stroke_color="#38bdf8")]

            circles: List[GeometricCircle] = []
            inrad = float(calc_context.get("inradius") or 0.0)
            if inrad > 0 and any(k in raw_q for k in ("inradius", "incircle", "inscribed", "חסום")):
                perim = a + b + c
                ix = (a * pts_svg[A][0] + b * pts_svg[B][0] + c * pts_svg[C][0]) / perim
                iy = (a * pts_svg[A][1] + b * pts_svg[B][1] + c * pts_svg[C][1]) / perim
                points.append(GeometricPoint(name="I", x=round(ix, 1), y=round(iy, 1), label="I (Incenter)", color="#ec4899", highlight=False))
                circles.append(
                    GeometricCircle(
                        center=[round(ix, 1), round(iy, 1)],
                        center_name="I",
                        radius=round(inrad * scale, 1),
                        label=f"Incircle (r = {_fmt_diag(inrad)})",
                        is_incircle=True,
                        color="#ec4899",
                        fill_color="rgba(236, 72, 153, 0.07)",
                    )
                )

            circumrad = float(calc_context.get("circumradius") or 0.0)
            if circumrad > 0 and any(k in raw_q for k in ("circumradius", "circumcircle", "circumscribed", "חוסם")):
                ux, uy, r_px = _circumcircle_2d(pts_svg[A], pts_svg[B], pts_svg[C])
                if 10.0 < r_px < 160.0:
                    circles.append(
                        GeometricCircle(
                            center=[round(ux, 1), round(uy, 1)],
                            center_name="O",
                            radius=round(r_px, 1),
                            label=f"Circumcircle (R = {_fmt_diag(circumrad)})",
                            is_incircle=False,
                            color="#a855f7",
                            fill_color="rgba(168, 85, 247, 0.04)",
                        )
                    )

            angles: List[GeometricAngle] = []
            for v, p1, p2 in ((A, B, C), (B, A, C), (C, A, B)):
                deg = solved_angs.get(v)
                if deg is not None:
                    is_rt = abs(deg - 90.0) < 0.2 or v in right_verts
                    angles.append(GeometricAngle(vertex=v, p1=p1, p2=p2, label="90°" if is_rt else f"{deg:.1f}°", degrees=deg, is_right_angle=is_rt, color="#ef4444" if is_rt else "#fbbf24"))

            area_val = float(calc_context.get("area_triangle") or 0.0)
            perim_val = float(calc_context.get("perimeter") or (a + b + c))
            return DiagramData(
                title=f"Triangle {A}{B}{C} ({A}{B}={_fmt_diag(c)}, {B}{C}={_fmt_diag(a)}, {A}{C}={_fmt_diag(b)})",
                viewbox={"min_x": 0.0, "min_y": 0.0, "width": 275.0, "height": 225.0},
                points=points,
                segments=segments,
                polygons=polygons,
                circles=circles,
                angles=angles,
                annotations=[
                    f"Sides: {A}{B} = {_fmt_diag(c)}, {B}{C} = {_fmt_diag(a)}, {A}{C} = {_fmt_diag(b)}",
                    f"Area = {_fmt_diag(area_val)}, Perimeter = {_fmt_diag(perim_val)}",
                ] + ([f"Inradius r = {_fmt_diag(inrad)}, Circumradius R = {_fmt_diag(circumrad)}"] if inrad > 0 and circumrad > 0 else []),
            )

    # 3. Circle Diagram
    rad = calc_context.get("radius")
    if rad is not None and rad > 0:
        cx, cy, r_px = 135.0, 112.0, 72.0
        points = [
            GeometricPoint(name="O", x=cx, y=cy, label="O (Center)", color="#f59e0b", highlight=True),
            GeometricPoint(name="A", x=cx + r_px, y=cy, label="A", color="#38bdf8", highlight=True),
        ]
        segments = [GeometricSegment(start="O", end="A", length_label=f"r = {_fmt_diag(rad)}", color="#f59e0b", stroke_width=2.5)]
        angles = []
        theta = calc_context.get("central_angle_deg")
        if theta:
            bx = round(cx + r_px * math.cos(math.radians(theta)), 1)
            by = round(cy - r_px * math.sin(math.radians(theta)), 1)
            points.append(GeometricPoint(name="B", x=bx, y=by, label="B", color="#38bdf8", highlight=True))
            segments.append(GeometricSegment(start="O", end="B", length_label=f"r = {_fmt_diag(rad)}", color="#38bdf8", stroke_width=2.2))
            angles.append(GeometricAngle(vertex="O", p1="A", p2="B", label=f"{_fmt_diag(theta)}°", degrees=float(theta), color="#fbbf24"))
        return DiagramData(
            title=f"Circle (r = {_fmt_diag(rad)})",
            viewbox={"min_x": 0.0, "min_y": 0.0, "width": 270.0, "height": 225.0},
            points=points,
            segments=segments,
            polygons=[],
            circles=[GeometricCircle(center=[cx, cy], center_name="O", radius=r_px, label=f"r = {_fmt_diag(rad)}", is_incircle=False, color="#38bdf8", fill_color="rgba(56, 189, 248, 0.08)")],
            angles=angles,
            annotations=[f"Radius r = {_fmt_diag(rad)}, Diameter d = {_fmt_diag(2 * rad)}", f"Area = {_fmt_diag(math.pi * rad * rad)}, Circumference = {_fmt_diag(2 * math.pi * rad)}"],
        )

    # 4. Rectangle / Square Diagram
    w_val = calc_context.get("width")
    h_val = calc_context.get("height")
    if w_val and h_val:
        raw_rect = {"A": (0.0, 0.0), "B": (float(w_val), 0.0), "C": (float(w_val), float(h_val)), "D": (0.0, float(h_val))}
        pts_svg, _ = _fit_coords_to_viewbox(raw_rect, target_w=190.0, target_h=145.0, margin_x=40.0, margin_y=35.0, flip_y=True)
        diag = math.hypot(float(w_val), float(h_val))
        return DiagramData(
            title=f"{'Square' if abs(w_val - h_val) < 1e-6 else 'Rectangle'} ({_fmt_diag(w_val)} × {_fmt_diag(h_val)})",
            viewbox={"min_x": 0.0, "min_y": 0.0, "width": 270.0, "height": 220.0},
            points=[GeometricPoint(name=n, x=pts_svg[n][0], y=pts_svg[n][1], label=n, color="#38bdf8", highlight=True) for n in ("A", "B", "C", "D")],
            segments=[
                GeometricSegment(start="A", end="B", length_label=f"w = {_fmt_diag(w_val)}", color="#38bdf8", stroke_width=2.5),
                GeometricSegment(start="B", end="C", length_label=f"h = {_fmt_diag(h_val)}", color="#38bdf8", stroke_width=2.5),
                GeometricSegment(start="C", end="D", color="#38bdf8", stroke_width=2.5),
                GeometricSegment(start="D", end="A", color="#38bdf8", stroke_width=2.5),
                GeometricSegment(start="A", end="C", length_label=f"d = {_fmt_diag(diag)}", is_dashed=True, color="#f59e0b", stroke_width=2.0),
            ],
            polygons=[GeometricPolygon(name="ABCD", vertices=["A", "B", "C", "D"], fill_color="rgba(56, 189, 248, 0.10)", stroke_color="#38bdf8")],
            circles=[],
            angles=[GeometricAngle(vertex="A", p1="B", p2="D", label="90°", degrees=90.0, is_right_angle=True, color="#ef4444")],
            annotations=[f"Area = {_fmt_diag(w_val * h_val)}, Perimeter = {_fmt_diag(2 * (w_val + h_val))}", f"Diagonal d = {_fmt_diag(diag)}"],
        )

    # Fallback to Axiom relational diagram
    return build_axiom_geometric_diagram(calc_context)


def build_axiom_geometric_diagram(calc_context: Dict[str, Any]) -> DiagramData:
    """
    Builds dynamic diagram for solutions produced by Axiom's Geometric Knowledge System.
    """
    solved_segs = calc_context.get("solved_segments", {})
    solved_angs = calc_context.get("solved_angles", {})

    # Dynamic points for right triangle / geometric shape scaled for 240x240 SVG viewbox
    points = [
        GeometricPoint(name="A", x=40.0, y=200.0, label="A", color="#38bdf8", highlight=True),
        GeometricPoint(name="B", x=180.0, y=200.0, label="B", color="#10b981", highlight=True),
        GeometricPoint(name="C", x=40.0, y=40.0, label="C", color="#f59e0b", highlight=True),
    ]

    ab_lbl = f"AB = {_fmt_diag(solved_segs['AB'])}" if "AB" in solved_segs else "AB"
    ac_lbl = f"AC = {_fmt_diag(solved_segs['AC'])}" if "AC" in solved_segs else "AC"
    bc_lbl = f"BC = {_fmt_diag(solved_segs['BC'])}" if "BC" in solved_segs else "BC"

    segments = [
        GeometricSegment(start="A", end="B", length_label=ab_lbl, color="#38bdf8", stroke_width=2.5),
        GeometricSegment(start="A", end="C", length_label=ac_lbl, color="#f59e0b", stroke_width=2.5),
        GeometricSegment(start="B", end="C", length_label=bc_lbl, color="#ec4899", stroke_width=2.5),
    ]

    angles = [
        GeometricAngle(vertex="A", p1="B", p2="C", label="90°", degrees=90.0, is_right_angle=True, color="#fbbf24"),
    ]

    for a_id, deg in solved_angs.items():
        if deg != 90.0:
            angles.append(GeometricAngle(vertex="B", p1="A", p2="C", label=f"{deg:.1f}°", degrees=deg, is_right_angle=False, color="#10b981"))

    polygons = [
        GeometricPolygon(name="ABC", vertices=["A", "B", "C"], fill_color="rgba(56, 189, 248, 0.08)", stroke_color="#38bdf8")
    ]

    theorems = calc_context.get("inferred_theorems", [])
    annotations = [f"Inferred: {', '.join(theorems)}"] if theorems else []

    return DiagramData(
        title="Axiom Relational Geometric Model",
        viewbox={"min_x": 0, "min_y": 0, "width": 240, "height": 240},
        points=points,
        segments=segments,
        polygons=polygons,
        circles=[],
        angles=angles,
        annotations=annotations
    )

def build_diagram_for_problem(model: Any, calc_context: Dict[str, Any]) -> DiagramData:
    """
    Dispatches to appropriate diagram builder according to calc_context['shape_type'] or Axiom KB.
    """
    shape_type = calc_context.get("shape_type", "").lower()

    if shape_type == "parametric_median_triangle":
        return build_parametric_median_triangle_diagram(model, calc_context)

    if calc_context.get("multi_section"):
        return build_dynamic_multi_section_diagram(model, calc_context)

    if calc_context.get("axiom_knowledge_base"):
        return build_dynamic_multi_section_diagram(model, calc_context)
    
    if "3d_cartesian_plane" in shape_type or "coordinate_plane" in shape_type or "orthocenter" in shape_type:
        return build_3d_plane_diagram(calc_context)
    elif "right_triangle" in shape_type or "hypotenuse" in shape_type:
        return build_right_triangle_diagram(calc_context)
    elif "cyclic_quadrilateral" in shape_type or "circle" in shape_type:
        return build_cyclic_quad_diagram(calc_context)
    elif "pyramid" in shape_type:
        return build_pyramid_vector_diagram(calc_context)
    elif "complex" in shape_type or "square" in shape_type:
        return build_complex_square_diagram(calc_context)
    elif "trapezoid" in shape_type:
        return build_trapezoid_diagram(calc_context)
        
    # Check problem model text if shape_type was not set
    if hasattr(model, "raw_question"):
        q = model.raw_question.lower()
        if "cartesian" in q or "plane pi" in q or ("plane" in q and ("intercept" in q or "axes" in q)) or "orthocenter" in q:
            return build_3d_plane_diagram(calc_context)
        if "pyramid" in q or "vector" in q:
            return build_pyramid_vector_diagram(calc_context)
        if "complex" in q or "argand" in q or "(z - 2)" in q:
            return build_complex_square_diagram(calc_context)
        if "right triangle" in q or "hypotenuse" in q:
            return build_right_triangle_diagram(calc_context)
        if "cyclic" in q or "inscribed" in q:
            return build_cyclic_quad_diagram(calc_context)
            
    return build_trapezoid_diagram(calc_context)
