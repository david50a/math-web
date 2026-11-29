from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
import math

@dataclass
class Point:
    name: str
    x: Optional[float] = None
    y: Optional[float] = None
    z: Optional[float] = None

    @property
    def is_known(self) -> bool:
        return self.x is not None and self.y is not None

@dataclass
class Line:
    name: str
    p1: str
    p2: str
    direction: Optional[Tuple[float, float, float]] = None

@dataclass
class Segment:
    start: str
    end: str
    length: Optional[float] = None

    @property
    def id(self) -> str:
        s, e = sorted([self.start, self.end])
        return f"{s}{e}"

@dataclass
class Angle:
    vertex: str
    arm1: str
    arm2: str
    degrees: Optional[float] = None
    is_right: bool = False

    @property
    def id(self) -> str:
        a1, a2 = sorted([self.arm1, self.arm2])
        return f"\\angle {a1}{self.vertex}{a2}"

@dataclass
class Polygon:
    name: str
    vertices: List[str]
    polygon_type: str = "polygon"  # "triangle", "quadrilateral", "trapezoid", "parallelogram", "rectangle"

@dataclass
class Circle:
    center: str
    radius: Optional[float] = None
    name: str = "Circle"

@dataclass
class VectorObj:
    start: str
    end: str
    components: Optional[List[float]] = None

@dataclass
class PlaneObj:
    name: str
    normal: Optional[List[float]] = None
    base_point: Optional[str] = None
    d_const: Optional[float] = None

@dataclass
class GeometricRelation:
    relation_type: str  # "parallel", "perpendicular", "equal", "congruent", "similar", "collinear", "incidence", "tangency", "containment"
    operands: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    justification: str = "Given condition"

class GeometricKnowledgeBase:
    """
    Layer 3 Geometric Model:
    Knowledge system representing geometric objects (Points, Lines, Segments,
    Angles, Polygons, Circles, Vectors, Planes) and relational facts.
    """
    def __init__(self):
        self.points: Dict[str, Point] = {}
        self.lines: Dict[str, Line] = {}
        self.segments: Dict[str, Segment] = {}
        self.angles: Dict[str, Angle] = {}
        self.polygons: Dict[str, Polygon] = {}
        self.circles: Dict[str, Circle] = {}
        self.vectors: Dict[str, VectorObj] = {}
        self.planes: Dict[str, PlaneObj] = {}
        self.relations: List[GeometricRelation] = []

    def get_or_create_point(self, name: str, x: Optional[float] = None, y: Optional[float] = None, z: Optional[float] = None) -> Point:
        if name not in self.points:
            self.points[name] = Point(name=name, x=x, y=y, z=z)
        elif x is not None and y is not None:
            self.points[name].x = x
            self.points[name].y = y
            self.points[name].z = z
        return self.points[name]

    def get_or_create_segment(self, start: str, end: str, length: Optional[float] = None) -> Segment:
        self.get_or_create_point(start)
        self.get_or_create_point(end)
        s, e = sorted([start, end])
        seg_id = f"{s}{e}"
        if seg_id not in self.segments:
            self.segments[seg_id] = Segment(start=s, end=e, length=length)
        elif length is not None:
            self.segments[seg_id].length = length
        return self.segments[seg_id]

    def get_or_create_angle(self, p1: str, vertex: str, p2: str, degrees: Optional[float] = None, is_right: bool = False) -> Angle:
        self.get_or_create_point(p1)
        self.get_or_create_point(vertex)
        self.get_or_create_point(p2)
        a1, a2 = sorted([p1, p2])
        ang_id = f"{a1}_{vertex}_{a2}"
        if ang_id not in self.angles:
            if degrees == 90.0 or is_right:
                degrees = 90.0
                is_right = True
            self.angles[ang_id] = Angle(vertex=vertex, arm1=a1, arm2=a2, degrees=degrees, is_right=is_right)
        elif degrees is not None:
            self.angles[ang_id].degrees = degrees
            if degrees == 90.0 or is_right:
                self.angles[ang_id].is_right = True
        return self.angles[ang_id]

    def add_relation(self, relation_type: str, operands: List[str], justification: str = "Given condition", metadata: Optional[Dict[str, Any]] = None):
        self.relations.append(GeometricRelation(
            relation_type=relation_type,
            operands=operands,
            justification=justification,
            metadata=metadata or {}
        ))

    def are_parallel(self, s1: str, s2: str) -> bool:
        s1_norm = "".join(sorted(s1))
        s2_norm = "".join(sorted(s2))
        for r in self.relations:
            if r.relation_type == "parallel":
                ops_norm = ["".join(sorted(op)) for op in r.operands]
                if s1_norm in ops_norm and s2_norm in ops_norm:
                    return True
        return False

    def are_perpendicular(self, s1: str, s2: str) -> bool:
        s1_norm = "".join(sorted(s1))
        s2_norm = "".join(sorted(s2))
        for r in self.relations:
            if r.relation_type == "perpendicular":
                ops_norm = ["".join(sorted(op)) for op in r.operands]
                if s1_norm in ops_norm and s2_norm in ops_norm:
                    return True
        return False
