from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional


@dataclass
class TutorCheckpoint:
    """Interactive Socratic checkpoint shown before revealing a solution step."""
    checkpoint_id: str
    step_index: int
    prompt: str
    expected_concepts: List[str]
    choices: Optional[List[str]] = None
    hint: str = ""
    reveal: str = ""
    rejected_concepts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SolutionStep:
    """Unified step representation shared across Programming, Physics, Logic, and Math."""
    index: int
    title: str
    explanation: str
    math_or_code: str = ""
    kind: str = "text"  # 'text' | 'latex' | 'code' | 'table' | 'test_report'
    data: Any = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class VerificationReport:
    """Machine-checked verification summary for the generated solution."""
    verified: bool
    method: str
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DomainResult:
    """Unified Axiom multi-domain output returned by all domain engines and orchestrator."""
    domain: str  # 'programming' | 'physics' | 'logic' | 'math'
    problem_text: str
    success: bool
    final_answer: Any
    steps: List[SolutionStep]
    verification: VerificationReport
    checkpoints: List[TutorCheckpoint] = field(default_factory=list)
    difficulty: str = "intermediate"  # 'beginner' | 'intermediate' | 'advanced'
    complexity: Optional[Dict[str, str]] = None
    code: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "domain": self.domain,
            "problem_text": self.problem_text,
            "success": self.success,
            "final_answer": self.final_answer,
            "steps": [s.to_dict() for s in self.steps],
            "verification": self.verification.to_dict(),
            "checkpoints": [c.to_dict() for c in self.checkpoints],
            "difficulty": self.difficulty,
            "complexity": self.complexity,
            "code": self.code,
            "metadata": self.metadata,
        }
