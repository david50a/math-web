import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from typing import Dict, List

from .models import ExecutionReport, ProgrammingProblem, TestCase, TestCaseResult

_ALLOWED_IMPORTS = {"typing", "math", "collections"}
_FORBIDDEN_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"}

try:
    import resource
except ImportError:  # non-POSIX (e.g. Windows dev)
    resource = None


def _limit_resources():
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))


_DEFAULT_TESTS: Dict[str, List[TestCase]] = {
    "second_largest_distinct": [
        TestCase(([4, 1, 9, 9, 7],), 7, "duplicates_of_max"),
        TestCase(([10, 5, 8],), 8, "standard"),
        TestCase(([5, 5, 5],), None, "all_equal"),
        TestCase(([42],), None, "single_element"),
        TestCase(([],), None, "empty"),
        TestCase(([-10, -3, -20, -3],), -10, "all_negatives"),
    ],
    "two_sum": [
        TestCase(([2, 7, 11, 15], 9), [0, 1], "standard"),
        TestCase(([3, 2, 4], 6), [1, 2], "non_zero_start"),
        TestCase(([3, 3], 6), [0, 1], "duplicate_values"),
        TestCase(([1, 2, 3], 10), None, "no_solution"),
        TestCase(([], 5), None, "empty"),
    ],
    "max_subarray": [
        TestCase(([-2, 1, -3, 4, -1, 2, 1, -5, 4],), 6, "classic"),
        TestCase(([1],), 1, "single"),
        TestCase(([-5, -2, -8],), -2, "all_negative"),
        TestCase(([],), 0, "empty"),
    ],
    "sliding_window_max_sum": [
        TestCase(([2, 1, 5, 1, 3, 2], 3), 9, "standard"),
        TestCase(([1, 2], 3), None, "window_larger_than_array"),
        TestCase(([4, 2, 1], 0), None, "zero_k"),
        TestCase(([-1, -2, -3, -4], 2), -3, "negatives"),
    ],
    "palindrome_check": [
        TestCase(("A man, a plan, a canal: Panama",), True, "punctuation_and_case"),
        TestCase(("race a car",), False, "non_palindrome"),
        TestCase(("",), True, "empty_string"),
        TestCase(("a",), True, "single_char"),
    ],
    "anagram_check": [
        TestCase(("anagram", "nagaram"), True, "valid_anagram"),
        TestCase(("rat", "car"), False, "mismatch"),
        TestCase(("ab", "a"), False, "different_lengths"),
        TestCase(("", ""), True, "empty_strings"),
    ],
    "first_unique_char": [
        TestCase(("leetcode",), 0, "first_char"),
        TestCase(("loveleetcode",), 2, "middle_char"),
        TestCase(("aabb",), -1, "no_unique"),
        TestCase(("",), -1, "empty"),
    ],
    "deduplicate_preserve_order": [
        TestCase(([3, 1, 2, 3, 2, 4],), [3, 1, 2, 4], "preserve_order"),
        TestCase(([1, 1, 1],), [1], "all_same"),
        TestCase(([],), [], "empty"),
    ],
    "reverse_sequence": [
        TestCase(([1, 2, 3, 4],), [4, 3, 2, 1], "even_len"),
        TestCase(([1, 2, 3],), [3, 2, 1], "odd_len"),
        TestCase(([],), [], "empty"),
    ],
    "majority_element": [
        TestCase(([2, 2, 1, 1, 1, 2, 2],), 2, "standard"),
        TestCase(([1, 2, 3],), None, "no_majority"),
        TestCase(([7],), 7, "single"),
        TestCase(([],), None, "empty"),
    ],
    "binary_search": [
        TestCase(([-1, 0, 3, 5, 9, 12], 9), 4, "found"),
        TestCase(([-1, 0, 3, 5, 9, 12], 2), -1, "not_found"),
        TestCase(([], 5), -1, "empty"),
        TestCase(([5], 5), 0, "single_match"),
    ],
    "valid_parentheses": [
        TestCase(("()[]{}",), True, "all_types"),
        TestCase(("([{}])",), True, "nested"),
        TestCase(("([)]",), False, "interleaved"),
        TestCase(("(",), False, "unclosed"),
        TestCase(("",), True, "empty"),
    ],
    "fibonacci_dp": [
        TestCase((0,), 0, "zero"),
        TestCase((1,), 1, "one"),
        TestCase((10,), 55, "ten"),
    ],
    "is_prime": [
        TestCase((1,), False, "one"),
        TestCase((2,), True, "two"),
        TestCase((17,), True, "prime_17"),
        TestCase((25,), False, "square_25"),
        TestCase((-7,), False, "negative"),
    ],
    "merge_sorted_arrays": [
        TestCase(([1, 3, 5], [2, 4, 6]), [1, 2, 3, 4, 5, 6], "interleaved"),
        TestCase(([], [1, 2]), [1, 2], "one_empty"),
        TestCase(([1, 2], []), [1, 2], "second_empty"),
    ],
    "gcd_lcm": [
        TestCase((48, 18), 6, "standard"),
        TestCase((0, 7), 7, "with_zero"),
        TestCase((-24, 16), 8, "negative"),
    ],
    "climbing_stairs": [
        TestCase((1,), 1, "one"),
        TestCase((3,), 3, "three"),
        TestCase((5,), 8, "five"),
    ],
    "longest_substring_unique": [
        TestCase(("abcabcbb",), 3, "standard"),
        TestCase(("bbbbb",), 1, "all_same"),
        TestCase(("pwwkew",), 3, "middle_window"),
        TestCase(("",), 0, "empty"),
    ],
    "merge_intervals": [
        TestCase(([[1, 3], [2, 6], [8, 10], [15, 18]],), [[1, 6], [8, 10], [15, 18]], "standard"),
        TestCase(([[1, 4], [4, 5]],), [[1, 5]], "touching"),
        TestCase(([],), [], "empty"),
    ],
    "top_k_frequent": [
        TestCase(([1, 1, 1, 2, 2, 3], 2), [1, 2], "standard"),
        TestCase(([1], 1), [1], "single"),
        TestCase(([], 2), [], "empty"),
    ],
    "frequency_count": [
        TestCase((["a", "b", "a"],), {"a": 2, "b": 1}, "strings"),
        TestCase(([],), {}, "empty"),
    ],
}


def validate_safe_python_ast(code: str) -> tuple[bool, str]:
    """Rejects unsafe imports, attribute dunders, and dynamic eval/exec calls."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return False, f"Syntax error: {exc}"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in _ALLOWED_IMPORTS:
                    return False, f"Disallowed import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod not in _ALLOWED_IMPORTS:
                return False, f"Disallowed import from: {node.module}"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _FORBIDDEN_CALLS:
                return False, f"Disallowed call: {node.func.id}"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return False, f"Disallowed dunder attribute: {node.attr}"
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in _FORBIDDEN_CALLS:
            return False, f"Disallowed name: {node.id}"
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            return False, "Disallowed global/nonlocal statement"
    return True, "OK"


def build_test_suite(problem: ProgrammingProblem) -> List[TestCase]:
    suite = list(problem.examples)
    defaults = _DEFAULT_TESTS.get(problem.task_id, [])
    existing_keys = {repr(tc.inputs) for tc in suite}
    for tc in defaults:
        if repr(tc.inputs) not in existing_keys:
            suite.append(tc)
    return suite


def execute_generated_tests(code: str, problem: ProgrammingProblem, timeout_sec: float = 3.0) -> ExecutionReport:
    safe, reason = validate_safe_python_ast(code)
    if not safe:
        return ExecutionReport(
            passed_count=0,
            total_count=0,
            all_passed=False,
            runtime_ms=0.0,
            security_blocked=True,
            error=reason,
        )

    suite = build_test_suite(problem)
    payload = {
        "code": code,
        "fn": problem.function_name,
        "tests": [tc.to_dict() for tc in suite],
    }

    harness = (
        "import builtins, json, sys\n"
        "payload = json.loads(sys.stdin.read())\n"
        "_allowed = ('abs','min','max','sum','len','range','enumerate','zip','sorted',"
        "'list','dict','set','tuple','int','float','str','bool','print','round',"
        "'reversed','any','all','isinstance','chr','ord','divmod','pow')\n"
        # __import__ is required for the AST-allowlisted import statements;
        # generated code cannot reference it by name (AST check rejects it).
        "ns = {'__builtins__': {k: getattr(builtins, k) for k in _allowed + ('__import__',)}}\n"
        "exec(payload['code'], ns, ns)\n"
        "fn = ns[payload['fn']]\n"
        "out = []\n"
        "for t in payload['tests']:\n"
        "    try:\n"
        "        actual = fn(*t['inputs'])\n"
        "        out.append({'label': t['label'], 'inputs': t['inputs'], 'expected': t['expected'], "
        "'actual': actual, 'passed': actual == t['expected'], 'error': None})\n"
        "    except Exception as e:\n"
        "        out.append({'label': t['label'], 'inputs': t['inputs'], 'expected': t['expected'], "
        "'actual': None, 'passed': False, 'error': str(e)})\n"
        "print(json.dumps(out))\n"
    )

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", harness],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
            env={"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"},
            cwd=tempfile.gettempdir(),
            preexec_fn=_limit_resources if (os.name == "posix" and resource is not None) else None,
        )
    except subprocess.TimeoutExpired:
        return ExecutionReport(
            passed_count=0,
            total_count=len(suite),
            all_passed=False,
            runtime_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            error="Execution timed out.",
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if proc.returncode != 0:
        return ExecutionReport(
            passed_count=0,
            total_count=len(suite),
            all_passed=False,
            runtime_ms=elapsed_ms,
            error=proc.stderr.strip() or f"Process exited with code {proc.returncode}",
        )

    if len(proc.stdout) > 1024 * 1024:
        return ExecutionReport(
            passed_count=0,
            total_count=len(suite),
            all_passed=False,
            runtime_ms=elapsed_ms,
            error="Generated code produced excessive output.",
        )

    raw_results = json.loads(proc.stdout.strip() or "[]")
    results = [
        TestCaseResult(
            label=r["label"],
            inputs=r["inputs"],
            expected=r["expected"],
            actual=r["actual"],
            passed=bool(r["passed"]),
            error=r.get("error"),
        )
        for r in raw_results
    ]
    passed = sum(1 for r in results if r.passed)
    return ExecutionReport(
        passed_count=passed,
        total_count=len(results),
        all_passed=(passed == len(results) and len(results) > 0),
        runtime_ms=elapsed_ms,
        results=results,
    )
