from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class TestCase:
    inputs: Tuple[Any, ...]
    expected: Any
    label: str = "standard"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "inputs": list(self.inputs),
            "expected": self.expected,
            "label": self.label,
        }


@dataclass
class ProgrammingProblem:
    task_id: str
    title: str
    raw_text: str
    function_name: str
    params: List[str]
    return_type: str
    constraints: List[str] = field(default_factory=list)
    examples: List[TestCase] = field(default_factory=list)
    difficulty: str = "intermediate"


@dataclass
class AlgorithmPlan:
    problem: ProgrammingProblem
    pattern_name: str
    approach_summary: str
    rejected_naive: str
    state_variables: List[str]
    invariants: List[str]
    steps_outline: List[str]
    expected_time: str
    expected_space: str


@dataclass
class TestCaseResult:
    label: str
    inputs: List[Any]
    expected: Any
    actual: Any
    passed: bool
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionReport:
    passed_count: int
    total_count: int
    all_passed: bool
    runtime_ms: float
    results: List[TestCaseResult] = field(default_factory=list)
    security_blocked: bool = False
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed_count": self.passed_count,
            "total_count": self.total_count,
            "all_passed": self.all_passed,
            "runtime_ms": self.runtime_ms,
            "results": [r.to_dict() for r in self.results],
            "security_blocked": self.security_blocked,
            "error": self.error,
        }


@dataclass
class ComplexityReport:
    time_complexity: str
    space_complexity: str
    loop_depth: int
    uses_recursion: bool
    uses_auxiliary_ds: bool
    justification: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
