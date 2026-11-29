from .models import AlgorithmPlan, ProgrammingProblem
from .patterns import AlgorithmPattern, PATTERN_LIBRARY


def plan_algorithm(problem: ProgrammingProblem) -> tuple[AlgorithmPlan, AlgorithmPattern]:
    pattern = PATTERN_LIBRARY.get(problem.task_id) or PATTERN_LIBRARY["frequency_count"]
    plan = AlgorithmPlan(
        problem=problem,
        pattern_name=pattern.pattern_name,
        approach_summary=pattern.approach_summary,
        rejected_naive=pattern.rejected_naive,
        state_variables=list(pattern.state_variables),
        invariants=list(pattern.invariants),
        steps_outline=list(pattern.steps_outline),
        expected_time=pattern.expected_time,
        expected_space=pattern.expected_space,
    )
    return plan, pattern
