import ast
import re
from typing import Any, List, Tuple

from .models import ProgrammingProblem, TestCase


_TASK_SPECS = [
    {
        "task_id": "second_largest_distinct",
        "title": "Second-Largest Distinct Element",
        "function_name": "second_largest_distinct",
        "params": ["nums"],
        "return_type": "Optional[int]",
        "difficulty": "intermediate",
        "patterns": [r"second[- ]largest", r"second\s+biggest", r"second\s+max"],
        "constraints": ["Handle duplicates (must be strictly distinct)", "Return None if fewer than 2 distinct elements"],
    },
    {
        "task_id": "two_sum",
        "title": "Two Sum",
        "function_name": "two_sum",
        "params": ["nums", "target"],
        "return_type": "Optional[List[int]]",
        "difficulty": "intermediate",
        "patterns": [r"\btwo[- ]sum\b", r"two\s+numbers.*add\s+up", r"pair.*sum.*target", r"indices.*sum.*target"],
        "constraints": ["Do not use the same element twice", "Return 0-based indices [i, j]"],
    },
    {
        "task_id": "max_subarray",
        "title": "Maximum Subarray Sum (Kadane's Algorithm)",
        "function_name": "max_subarray_sum",
        "params": ["nums"],
        "return_type": "int",
        "difficulty": "intermediate",
        "patterns": [r"max(?:imum)?\s+subarray", r"kadane", r"largest\s+sum\s+contiguous"],
        "constraints": ["Handle all-negative arrays cleanly", "O(n) single pass"],
    },
    {
        "task_id": "sliding_window_max_sum",
        "title": "Maximum Sum of Subarray of Size K",
        "function_name": "max_window_sum",
        "params": ["nums", "k"],
        "return_type": "Optional[int]",
        "difficulty": "intermediate",
        "patterns": [r"sliding\s+window", r"subarray\s+of\s+size\s+k", r"window\s+of\s+size"],
        "constraints": ["Return None if len(nums) < k or k <= 0"],
    },
    {
        "task_id": "palindrome_check",
        "title": "Valid Palindrome Check",
        "function_name": "is_palindrome",
        "params": ["s"],
        "return_type": "bool",
        "difficulty": "beginner",
        "patterns": [r"\bpalindrome\b"],
        "constraints": ["Ignore case and non-alphanumeric characters"],
    },
    {
        "task_id": "anagram_check",
        "title": "Valid Anagram",
        "function_name": "is_anagram",
        "params": ["s", "t"],
        "return_type": "bool",
        "difficulty": "beginner",
        "patterns": [r"\banagram\b"],
        "constraints": ["Strings must contain exact same character frequencies"],
    },
    {
        "task_id": "first_unique_char",
        "title": "First Non-Repeating Character Index",
        "function_name": "first_unique_char",
        "params": ["s"],
        "return_type": "int",
        "difficulty": "beginner",
        "patterns": [r"first\s+(?:unique|non[- ]repeating)\s+char"],
        "constraints": ["Return -1 if no unique character exists"],
    },
    {
        "task_id": "deduplicate_preserve_order",
        "title": "Remove Duplicates Preserving Order",
        "function_name": "deduplicate",
        "params": ["nums"],
        "return_type": "List[int]",
        "difficulty": "beginner",
        "patterns": [r"remove\s+duplicates", r"deduplicate", r"unique\s+elements.*order"],
        "constraints": ["Preserve first-seen order"],
    },
    {
        "task_id": "reverse_sequence",
        "title": "Reverse Array / String In-Place",
        "function_name": "reverse_items",
        "params": ["items"],
        "return_type": "List[Any]",
        "difficulty": "beginner",
        "patterns": [r"\breverse\s+(?:an?\s+)?(?:array|list|string)\b"],
        "constraints": ["Two-pointer O(n) time, O(1) extra swaps"],
    },
    {
        "task_id": "majority_element",
        "title": "Majority Element (Boyer-Moore Voting)",
        "function_name": "majority_element",
        "params": ["nums"],
        "return_type": "Optional[int]",
        "difficulty": "intermediate",
        "patterns": [r"majority\s+element", r"appears\s+more\s+than\s+n/2"],
        "constraints": ["Verify candidate count > len(nums) // 2"],
    },
    {
        "task_id": "binary_search",
        "title": "Binary Search in Sorted Array",
        "function_name": "binary_search",
        "params": ["nums", "target"],
        "return_type": "int",
        "difficulty": "intermediate",
        "patterns": [r"binary\s+search", r"search.*sorted\s+(?:array|list)"],
        "constraints": ["Return index of target or -1 if absent", "O(log n) time"],
    },
    {
        "task_id": "valid_parentheses",
        "title": "Valid Parentheses / Brackets",
        "function_name": "is_valid_parentheses",
        "params": ["s"],
        "return_type": "bool",
        "difficulty": "intermediate",
        "patterns": [r"valid\s+parentheses", r"balanced\s+(?:parentheses|brackets)"],
        "constraints": ["Support (), [], {} using a LIFO stack"],
    },
    {
        "task_id": "fibonacci_dp",
        "title": "Nth Fibonacci Number (Iterative DP)",
        "function_name": "fibonacci",
        "params": ["n"],
        "return_type": "int",
        "difficulty": "beginner",
        "patterns": [r"\bfibonacci\b"],
        "constraints": ["n >= 0", "O(n) time and O(1) space"],
    },
    {
        "task_id": "is_prime",
        "title": "Primality Check (Trial Division up to sqrt(n))",
        "function_name": "is_prime",
        "params": ["n"],
        "return_type": "bool",
        "difficulty": "beginner",
        "patterns": [r"\bprime\b", r"primality"],
        "constraints": ["Handle n <= 1 as False", "Check divisors up to sqrt(n)"],
    },
    {
        "task_id": "merge_sorted_arrays",
        "title": "Merge Two Sorted Arrays",
        "function_name": "merge_sorted",
        "params": ["a", "b"],
        "return_type": "List[int]",
        "difficulty": "beginner",
        "patterns": [r"merge\s+two\s+sorted", r"merge\s+sorted\s+(?:arrays|lists)"],
        "constraints": ["Two-pointer linear merge without re-sorting"],
    },
    {
        "task_id": "gcd_lcm",
        "title": "Greatest Common Divisor (Euclidean Algorithm)",
        "function_name": "gcd",
        "params": ["a", "b"],
        "return_type": "int",
        "difficulty": "beginner",
        "patterns": [r"\bgcd\b", r"greatest\s+common\s+divisor", r"euclid"],
        "constraints": ["Handle negative numbers and zero safely"],
    },
    {
        "task_id": "climbing_stairs",
        "title": "Climbing Stairs (1D Dynamic Programming)",
        "function_name": "climb_stairs",
        "params": ["n"],
        "return_type": "int",
        "difficulty": "intermediate",
        "patterns": [r"climb(?:ing)?\s+stairs", r"1\s+or\s+2\s+steps"],
        "constraints": ["O(n) time and O(1) space DP"],
    },
    {
        "task_id": "longest_substring_unique",
        "title": "Longest Substring Without Repeating Characters",
        "function_name": "length_of_longest_substring",
        "params": ["s"],
        "return_type": "int",
        "difficulty": "intermediate",
        "patterns": [r"longest\s+substring\s+without\s+repeating", r"longest\s+unique\s+substring"],
        "constraints": ["Variable-size sliding window + last-seen index map"],
    },
    {
        "task_id": "merge_intervals",
        "title": "Merge Overlapping Intervals",
        "function_name": "merge_intervals",
        "params": ["intervals"],
        "return_type": "List[List[int]]",
        "difficulty": "intermediate",
        "patterns": [r"merge\s+(?:overlapping\s+)?intervals"],
        "constraints": ["Sort by start time, merge overlapping ranges"],
    },
    {
        "task_id": "top_k_frequent",
        "title": "Top K Frequent Elements",
        "function_name": "top_k_frequent",
        "params": ["nums", "k"],
        "return_type": "List[int]",
        "difficulty": "intermediate",
        "patterns": [r"top\s+k\s+frequent", r"k\s+most\s+frequent"],
        "constraints": ["Use frequency map + bucket sort / sorting"],
    },
    {
        "task_id": "frequency_count",
        "title": "Frequency Count & Summary",
        "function_name": "count_frequencies",
        "params": ["items"],
        "return_type": "Dict[Any, int]",
        "difficulty": "beginner",
        "patterns": [r"\bfrequency\b", r"\bfrequencies\b", r"\boccurrences\b", r"\bhistogram\b", r"count\s+each"],
        "constraints": ["Return frequency dictionary preserving counts"],
    },
]


def _extract_inline_array(text: str) -> List[Any]:
    matches = re.findall(r"\[[^\[\]]*\]", text)
    for m in matches:
        try:
            val = ast.literal_eval(m)
            if isinstance(val, list):
                return val
        except Exception:
            continue
    return []


def _extract_target_number(text: str) -> Any:
    m = re.search(r"(?:target|k)\s*(?:=|is|:)\s*(-?\d+)", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return None


def _extract_inline_string(text: str) -> Any:
    m = re.search(r"['\"]([^'\"]{1,80})['\"]", text)
    return m.group(1) if m else None


def _extract_inline_int(text: str) -> Any:
    m = re.search(r"\b(?:n|num|number|value)\s*(?:=|is|:)?\s*(-?\d+)\b", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    m2 = re.search(r"\b(\d+)\b", text)
    return int(m2.group(1)) if m2 else None


def parse_programming_problem(problem_text: str) -> ProgrammingProblem:
    text = (problem_text or "").strip()
    lower = text.lower()

    matched_spec = None
    for spec in _TASK_SPECS:
        if any(re.search(pat, lower) for pat in spec["patterns"]):
            matched_spec = spec
            break

    if matched_spec is None:
        matched_spec = {
            "task_id": "custom",
            "title": "Custom Programming Task",
            "function_name": "solve",
            "params": ["data"],
            "return_type": "Any",
            "difficulty": "intermediate",
            "constraints": ["Must pass AST safety check and generated unit tests"],
        }

    examples: List[TestCase] = []
    tid = matched_spec["task_id"]
    inline_arr = _extract_inline_array(text)
    inline_target = _extract_target_number(text)
    inline_str = _extract_inline_string(text)
    inline_int = _extract_inline_int(text)

    if inline_arr and tid == "second_largest_distinct":
        uniq = sorted(set(inline_arr), reverse=True)
        exp = uniq[1] if len(uniq) >= 2 else None
        examples.append(TestCase(inputs=(inline_arr,), expected=exp, label="from_prompt"))
    elif inline_arr and tid == "two_sum" and inline_target is not None:
        seen = {}
        exp = None
        for idx, v in enumerate(inline_arr):
            if inline_target - v in seen:
                exp = [seen[inline_target - v], idx]
                break
            seen[v] = idx
        examples.append(TestCase(inputs=(inline_arr, inline_target), expected=exp, label="from_prompt"))
    elif inline_arr and tid == "max_subarray":
        cur = best = inline_arr[0]
        for x in inline_arr[1:]:
            cur = max(x, cur + x)
            best = max(best, cur)
        examples.append(TestCase(inputs=(inline_arr,), expected=best, label="from_prompt"))
    elif inline_arr and tid == "deduplicate_preserve_order":
        examples.append(TestCase(inputs=(inline_arr,), expected=list(dict.fromkeys(inline_arr)), label="from_prompt"))
    elif inline_arr and tid == "reverse_sequence":
        examples.append(TestCase(inputs=(inline_arr,), expected=list(reversed(inline_arr)), label="from_prompt"))
    elif inline_arr and tid == "binary_search" and inline_target is not None:
        exp = inline_arr.index(inline_target) if inline_target in inline_arr else -1
        examples.append(TestCase(inputs=(inline_arr, inline_target), expected=exp, label="from_prompt"))
    elif inline_str is not None and tid == "palindrome_check":
        alnum = "".join(ch.lower() for ch in inline_str if ch.isalnum())
        examples.append(TestCase(inputs=(inline_str,), expected=(alnum == alnum[::-1]), label="from_prompt"))
    elif inline_int is not None and tid == "fibonacci_dp" and 0 <= inline_int <= 40:
        a, b = 0, 1
        for _ in range(inline_int):
            a, b = b, a + b
        examples.append(TestCase(inputs=(inline_int,), expected=a, label="from_prompt"))
    elif inline_int is not None and tid == "is_prime" and inline_int <= 100000:
        n_v = inline_int
        is_p = n_v > 1 and all(n_v % d != 0 for d in range(2, int(n_v ** 0.5) + 1))
        examples.append(TestCase(inputs=(n_v,), expected=is_p, label="from_prompt"))

    return ProgrammingProblem(
        task_id=matched_spec["task_id"],
        title=matched_spec["title"],
        raw_text=text,
        function_name=matched_spec["function_name"],
        params=list(matched_spec["params"]),
        return_type=matched_spec["return_type"],
        constraints=list(matched_spec["constraints"]),
        examples=examples,
        difficulty=matched_spec["difficulty"],
    )
