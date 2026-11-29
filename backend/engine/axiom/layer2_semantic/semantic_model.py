from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict

@dataclass
class SemanticEntity:
    """
    Represents an entity participating in the problem.
    The entity type does NOT need to be predefined in the mathematical solver.
    """
    id: str
    name: str
    entity_type: str = "object"  # "object", "agent", "geometric_body", "container", "system"
    properties: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SemanticQuantity:
    """
    Represents a mathematical quantity associated with an entity or the overall system.
    """
    id: str
    dimension: str = "dimensionless"  # "length", "time", "rate", "angle", "mass", "money", "area", "volume", "dimensionless"
    value: Optional[float] = None
    unit: Optional[str] = None
    entity_id: Optional[str] = None
    is_target: bool = False
    symbol_hint: Optional[str] = None
    source_text: str = ""

@dataclass
class SemanticRelation:
    """
    Represents a relationship between quantities or entities.
    Example: rate = distance / time, or orthogonal(wall, ground).
    """
    id: str
    relation_type: str  # "rate_definition", "sum", "difference", "product", "ratio", "right_triangle", "pythagorean", "algebraic_equality", "proportional"
    operands: List[str] = field(default_factory=list)  # quantity IDs
    source_clause: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SemanticProblem:
    """
    Layer 2 Output:
    Pure semantic representation of the mathematical problem,
    completely independent of whether the subject is a car, train, ladder, or triangle.
    """
    entities: List[SemanticEntity] = field(default_factory=list)
    quantities: List[SemanticQuantity] = field(default_factory=list)
    relations: List[SemanticRelation] = field(default_factory=list)
    target_quantity_ids: List[str] = field(default_factory=list)
    original_text: str = ""

    def get_quantity(self, q_id: str) -> Optional[SemanticQuantity]:
        for q in self.quantities:
            if q.id == q_id:
                return q
        return None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entities": [asdict(e) for e in self.entities],
            "quantities": [asdict(q) for q in self.quantities],
            "relations": [asdict(r) for r in self.relations],
            "target_quantity_ids": self.target_quantity_ids,
            "original_text": self.original_text
        }
