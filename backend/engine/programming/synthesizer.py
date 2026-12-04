import ast
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

try:
    import dotenv
    _BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    dotenv.load_dotenv(os.path.join(_BACKEND_DIR, ".env"))
except Exception:
    pass


from ..core.llm_client import call_llm_json as _shared_call_llm_json


def _call_llm_json(prompt: str) -> Optional[Dict[str, Any]]:
    """Delegates to shared core.llm_client.call_llm_json while preserving mockability."""
    return _shared_call_llm_json(
        prompt,
        system_prompt="You are a Python algorithm synthesizer. Output ONLY valid JSON.",
    )


def _offline_general_synthesis(problem_text: str) -> Optional[Dict[str, Any]]:
    """
    Deterministic offline fallback synthesizer for general programming problems
    when no external LLM API key is configured. Every synthesized implementation
    is still verified via AST sandbox + isolated subprocess test execution.
    """
    low = (problem_text or "").lower()

    # Pre-check string/word-oriented extrema and transformations before numeric array reductions
    is_word_subject = any(w in low for w in ("word", "words", "string", "strings", "sentence", "text"))
    is_max_cue = any(w in low for w in ("largest", "longest", "biggest", "max"))
    is_min_cue = any(w in low for w in ("shortest", "smallest", "min"))

    if is_word_subject and (is_max_cue or is_min_cue):
        in_sentence = any(w in low for w in ("sentence", "text", "in a string")) and not any(w in low for w in ("array", "list"))
        if is_min_cue and not is_max_cue:
            fn_name = "shortest_word"
            title = "Shortest Word in Sentence" if in_sentence else "Shortest Word in Array"
            cmp_op = "<"
            expected_1 = "cat"
            expected_2 = "go"
            approach = "Split into words if needed and track the word with the smallest character length (`len(w) < len(best)`)."
            invariant = "`best` holds the shortest word seen so far by character count."
        else:
            fn_name = "longest_word"
            title = "Longest Word in Sentence" if in_sentence else "Longest Word in Array"
            cmp_op = ">"
            expected_1 = "elephant"
            expected_2 = "programming"
            approach = "Track the word with the greatest character length (`len(w) > len(best)`) in a single linear pass."
            invariant = "`best` holds the longest word seen so far by character count."

        if in_sentence:
            code = (
                f"def {fn_name}(sentence: str):\n"
                f"    words = sentence.split()\n"
                f"    if not words:\n"
                f"        return None\n"
                f"    best = words[0]\n"
                f"    for w in words[1:]:\n"
                f"        if len(w) {cmp_op} len(best):\n"
                f"            best = w\n"
                f"    return best\n"
            )
            params = ["sentence"]
            ret_type = "Optional[str]"
            tcs = [
                {"inputs": ["the cat saw an elephant"], "expected": expected_1, "label": "standard"},
                {"inputs": ["go learn programming"], "expected": expected_2, "label": "second"},
                {"inputs": [""], "expected": None, "label": "empty"},
            ]
        else:
            code = (
                f"def {fn_name}(words):\n"
                f"    if not words:\n"
                f"        return None\n"
                f"    best = words[0]\n"
                f"    for w in words[1:]:\n"
                f"        if len(w) {cmp_op} len(best):\n"
                f"            best = w\n"
                f"    return best\n"
            )
            params = ["words"]
            ret_type = "Optional[str]"
            tcs = [
                {"inputs": [["cat", "elephant", "dog"]], "expected": expected_1, "label": "standard"},
                {"inputs": [["go", "programming", "hi"]], "expected": expected_2, "label": "second"},
                {"inputs": [[]], "expected": None, "label": "empty"},
            ]

        return {
            "title": title,
            "function_name": fn_name,
            "params": params,
            "return_type": ret_type,
            "pattern_name": "Length-Keyed Linear Scan",
            "approach_summary": approach,
            "rejected_naive": "Comparing strings directly (`w > best`) compares alphabetically instead of by word length, and sorting takes O(n log n).",
            "invariants": [invariant],
            "steps_outline": [
                "Handle empty input by returning `None`.",
                "Initialize `best = words[0]`.",
                f"Compare `len(w) {cmp_op} len(best)` for each remaining word and update `best`.",
            ],
            "expected_time": "O(n)",
            "expected_space": "O(1)" if not in_sentence else "O(n)",
            "code": code,
            "test_cases": tcs,
            "checkpoint_prompt": "Why shouldn't we compare two words directly with `w > best` when finding the largest/longest word?",
            "checkpoint_expected": ["len", "length", "alphabet", "lexicograph", "character", "size"],
            "checkpoint_choices": [
                "Comparing strings directly checks alphabetical order, so we must compare `len(w)`",
                "`>` raises a TypeError on strings in Python",
            ],
            "checkpoint_hint": "In Python, `'zoo' > 'apple'` is True because `'z' > 'a'`, even though `'apple'` is longer.",
            "checkpoint_reveal": "Use `len(w)` as the comparison key so `'elephant'` beats `'zebra'` in length.",
        }

    # Catalog of general reusable algorithmic templates beyond the 21 primary patterns
    catalog: List[Tuple[Tuple[str, ...], Dict[str, Any]]] = [
        (
            ("factorial",),
            {
                "title": "Iterative Factorial",
                "function_name": "factorial",
                "params": ["n"],
                "return_type": "int",
                "pattern_name": "Iterative Accumulator",
                "approach_summary": "Multiply integers from 2 up to n iteratively in O(n) time and O(1) space.",
                "rejected_naive": "Deep recursion uses O(n) call-stack frames and risks RecursionError.",
                "invariants": ["acc == i! after processing i"],
                "steps_outline": ["Validate n >= 0", "Initialize acc = 1", "Multiply acc by each i from 2 to n"],
                "expected_time": "O(n)",
                "expected_space": "O(1)",
                "code": "def factorial(n: int) -> int:\n    if n < 0:\n        raise ValueError('n must be non-negative')\n    acc = 1\n    for i in range(2, n + 1):\n        acc *= i\n    return acc\n",
                "test_cases": [
                    {"inputs": [5], "expected": 120, "label": "five"},
                    {"inputs": [0], "expected": 1, "label": "base_zero"},
                    {"inputs": [7], "expected": 5040, "label": "seven"},
                ],
                "checkpoint_prompt": "Why is an iterative loop preferred over naive recursion for large factorial inputs?",
                "checkpoint_expected": ["stack", "o(1)", "space", "memory", "overflow", "iterative"],
                "checkpoint_choices": ["O(1) space without call-stack overflow", "Loops run exponentially faster"],
                "checkpoint_hint": "Think about stack frames created by recursive calls.",
                "checkpoint_reveal": "Iterative multiplication uses O(1) auxiliary space instead of O(n) stack frames.",
            },
        ),
        (
            ("fizzbuzz", "fizz buzz"),
            {
                "title": "FizzBuzz Sequence",
                "function_name": "fizzbuzz",
                "params": ["n"],
                "return_type": "List[str]",
                "pattern_name": "Divisibility Dispatch",
                "approach_summary": "Check divisibility by 15 (both 3 and 5) first, then 3 and 5 independently.",
                "rejected_naive": "Checking 3 before 15 misses 'FizzBuzz'.",
                "invariants": ["Each 1..n maps to exactly one label"],
                "steps_outline": ["Iterate i from 1 to n", "Check i % 15 == 0, then % 3, then % 5", "Fallback to str(i)"],
                "expected_time": "O(n)",
                "expected_space": "O(n)",
                "code": "def fizzbuzz(n: int):\n    out = []\n    for i in range(1, n + 1):\n        if i % 15 == 0:\n            out.append('FizzBuzz')\n        elif i % 3 == 0:\n            out.append('Fizz')\n        elif i % 5 == 0:\n            out.append('Buzz')\n        else:\n            out.append(str(i))\n    return out\n",
                "test_cases": [
                    {"inputs": [5], "expected": ["1", "2", "Fizz", "4", "Buzz"], "label": "five"},
                    {"inputs": [15], "expected": ["1", "2", "Fizz", "4", "Buzz", "Fizz", "7", "8", "Fizz", "Buzz", "11", "Fizz", "13", "14", "FizzBuzz"], "label": "fifteen"},
                ],
                "checkpoint_prompt": "Which divisibility condition must be checked first so multiples of 15 are labeled properly?",
                "checkpoint_expected": ["15", "both", "3 and 5"],
                "checkpoint_choices": ["Divisible by both 3 and 5 (15)", "Divisible by 3 first"],
                "checkpoint_hint": "15 is divisible by 3 as well as 5.",
                "checkpoint_reveal": "Check `i % 15 == 0` (or build a string) before checking 3 or 5 alone.",
            },
        ),
        (
            ("vowel", "vowels"),
            {
                "title": "Count Vowels in String",
                "function_name": "count_vowels",
                "params": ["s"],
                "return_type": "int",
                "pattern_name": "Set-Membership Linear Scan",
                "approach_summary": "Scan each character once and count membership in the lowercase/uppercase vowel set.",
                "rejected_naive": "Scanning the string 5 times with s.count() for each vowel.",
                "invariants": ["count equals total vowels in processed prefix"],
                "steps_outline": ["Define vowel set 'aeiouAEIOU'", "Sum 1 for each ch in vowels"],
                "expected_time": "O(n)",
                "expected_space": "O(1)",
                "code": "def count_vowels(s: str) -> int:\n    vowels = set('aeiouAEIOU')\n    return sum(1 for ch in s if ch in vowels)\n",
                "test_cases": [
                    {"inputs": ["hello world"], "expected": 3, "label": "standard"},
                    {"inputs": ["AEIOU"], "expected": 5, "label": "uppercase"},
                    {"inputs": ["xyz"], "expected": 0, "label": "none"},
                ],
                "checkpoint_prompt": "Why use a `set` of vowels instead of calling `s.count(v)` in a loop?",
                "checkpoint_expected": ["one pass", "single pass", "o(1)", "set"],
                "checkpoint_choices": ["Single O(n) pass with O(1) set lookup", "Sets automatically sort the string"],
                "checkpoint_hint": "One scan over the string avoids 5 or 10 repeated scans.",
                "checkpoint_reveal": "Checking `ch in vowels` during one linear pass runs in O(n) time.",
            },
        ),
        (
            ("missing number",),
            {
                "title": "Find Missing Number in 0..n",
                "function_name": "missing_number",
                "params": ["nums"],
                "return_type": "int",
                "pattern_name": "Gauss Arithmetic Sum",
                "approach_summary": "Subtract the actual sum of nums from the expected sum n*(n+1)//2.",
                "rejected_naive": "Sorting the array takes O(n log n) time.",
                "invariants": ["expected_sum - actual_sum equals the single missing value"],
                "steps_outline": ["Compute n = len(nums)", "Compute expected = n * (n + 1) // 2", "Return expected - sum(nums)"],
                "expected_time": "O(n)",
                "expected_space": "O(1)",
                "code": "def missing_number(nums):\n    n = len(nums)\n    return n * (n + 1) // 2 - sum(nums)\n",
                "test_cases": [
                    {"inputs": [[3, 0, 1]], "expected": 2, "label": "standard"},
                    {"inputs": [[0, 1]], "expected": 2, "label": "missing_end"},
                    {"inputs": [[9, 6, 4, 2, 3, 5, 7, 0, 1]], "expected": 8, "label": "larger"},
                ],
                "checkpoint_prompt": "How can we find the missing number from 0..n in O(n) time and O(1) space without sorting?",
                "checkpoint_expected": ["sum", "gauss", "xor", "formula", "subtract"],
                "checkpoint_choices": ["Compare sum(nums) with n*(n+1)//2 (or XOR)", "Sort the array first"],
                "checkpoint_hint": "We know the exact sum of all integers from 0 to n.",
                "checkpoint_reveal": "Subtracting sum(nums) from n*(n+1)//2 immediately reveals the missing number.",
            },
        ),
        (
            ("single number", "appears once", "unique element xor"),
            {
                "title": "Single Number (Bitwise XOR)",
                "function_name": "single_number",
                "params": ["nums"],
                "return_type": "int",
                "pattern_name": "Bitwise XOR Cancellation",
                "approach_summary": "XOR all elements together; pairs cancel out because a ^ a == 0 and a ^ 0 == a.",
                "rejected_naive": "Using a frequency hash map takes O(n) extra space.",
                "invariants": ["acc equals XOR of all unpaired values so far"],
                "steps_outline": ["Initialize acc = 0", "XOR acc with every x in nums", "Return acc"],
                "expected_time": "O(n)",
                "expected_space": "O(1)",
                "code": "def single_number(nums):\n    acc = 0\n    for x in nums:\n        acc ^= x\n    return acc\n",
                "test_cases": [
                    {"inputs": [[2, 2, 1]], "expected": 1, "label": "standard"},
                    {"inputs": [[4, 1, 2, 1, 2]], "expected": 4, "label": "middle"},
                ],
                "checkpoint_prompt": "Which bitwise operator cancels identical pairs (x op x = 0) in O(1) space?",
                "checkpoint_expected": ["xor", "^", "exclusive"],
                "checkpoint_choices": ["Bitwise XOR (^)", "Bitwise AND (&)"],
                "checkpoint_hint": "a ^ a = 0 and a ^ 0 = a.",
                "checkpoint_reveal": "XOR cancels every duplicate pair, leaving only the unique number.",
            },
        ),
        (
            ("power of two", "power of 2"),
            {
                "title": "Power of Two Check",
                "function_name": "is_power_of_two",
                "params": ["n"],
                "return_type": "bool",
                "pattern_name": "Bitwise Power-of-Two Trick",
                "approach_summary": "A positive integer is a power of two iff it has exactly one 1-bit: n > 0 and (n & (n - 1)) == 0.",
                "rejected_naive": "Repeatedly dividing by 2 takes O(log n) iterations.",
                "invariants": ["Powers of two have single set bit in binary"],
                "steps_outline": ["Check n > 0", "Return (n & (n - 1)) == 0"],
                "expected_time": "O(1)",
                "expected_space": "O(1)",
                "code": "def is_power_of_two(n: int) -> bool:\n    return n > 0 and (n & (n - 1)) == 0\n",
                "test_cases": [
                    {"inputs": [16], "expected": True, "label": "sixteen"},
                    {"inputs": [1], "expected": True, "label": "one"},
                    {"inputs": [18], "expected": False, "label": "non_power"},
                    {"inputs": [0], "expected": False, "label": "zero"},
                ],
                "checkpoint_prompt": "How many 1-bits does a power of two have in binary, and how does `n & (n - 1)` test that?",
                "checkpoint_expected": ["one", "1", "bit", "n & (n - 1)", "zero"],
                "checkpoint_choices": ["Exactly one 1-bit, so n & (n - 1) == 0", "Two 1-bits"],
                "checkpoint_hint": "Subtracting 1 flips the lowest set bit and all trailing zeros.",
                "checkpoint_reveal": "`n > 0 and (n & (n - 1)) == 0` checks for a single set bit in O(1) time.",
            },
        ),
        (
            ("transpose",),
            {
                "title": "Matrix Transpose",
                "function_name": "transpose_matrix",
                "params": ["matrix"],
                "return_type": "List[List[int]]",
                "pattern_name": "Index Swapping",
                "approach_summary": "Swap row and column indices so output[j][i] = matrix[i][j].",
                "rejected_naive": "Manual column slicing with nested appends obscures dimensions.",
                "invariants": ["Result has dimensions cols x rows"],
                "steps_outline": ["Handle empty matrix", "Build transposed rows [row[c] for row in matrix]"],
                "expected_time": "O(R * C)",
                "expected_space": "O(R * C)",
                "code": "def transpose_matrix(matrix):\n    if not matrix or not matrix[0]:\n        return []\n    rows, cols = len(matrix), len(matrix[0])\n    return [[matrix[r][c] for r in range(rows)] for c in range(cols)]\n",
                "test_cases": [
                    {"inputs": [[[1, 2, 3], [4, 5, 6]]], "expected": [[1, 4], [2, 5], [3, 6]], "label": "rect"},
                    {"inputs": [[[1, 2], [3, 4]]], "expected": [[1, 3], [2, 4]], "label": "square"},
                ],
                "checkpoint_prompt": "If an R x C matrix is transposed, what are its new dimensions?",
                "checkpoint_expected": ["c x r", "cols", "swap", "flipped"],
                "checkpoint_choices": ["C x R (rows and columns swap)", "R x C unchanged"],
                "checkpoint_hint": "Each column becomes a row.",
                "checkpoint_reveal": "Swapping indices `(r, c) -> (c, r)` yields a C x R transposed matrix.",
            },
        ),
        (
            ("flatten",),
            {
                "title": "Flatten Nested List",
                "function_name": "flatten_list",
                "params": ["nested"],
                "return_type": "List[Any]",
                "pattern_name": "Recursive / Stack Flattening",
                "approach_summary": "Traverse elements recursively (or with a stack), expanding any nested list into a single flat list.",
                "rejected_naive": "Single-level comprehension fails on arbitrarily nested lists.",
                "invariants": ["Order of scalar elements is preserved left-to-right"],
                "steps_outline": ["Create output list", "For each item, extend recursively if it is a list, else append"],
                "expected_time": "O(n)",
                "expected_space": "O(n)",
                "code": "def flatten_list(nested):\n    out = []\n    for item in nested:\n        if isinstance(item, list):\n            out.extend(flatten_list(item))\n        else:\n            out.append(item)\n    return out\n",
                "test_cases": [
                    {"inputs": [[1, [2, [3, 4]], 5]], "expected": [1, 2, 3, 4, 5], "label": "deep"},
                    {"inputs": [[]], "expected": [], "label": "empty"},
                ],
                "checkpoint_prompt": "How do we handle arbitrarily deep nested lists vs 1-level nesting?",
                "checkpoint_expected": ["recurs", "stack", "isinstance", "depth"],
                "checkpoint_choices": ["Recurse (or use an explicit stack) whenever an item is a list", "Use a single for loop"],
                "checkpoint_hint": "Check `isinstance(item, list)` and recurse.",
                "checkpoint_reveal": "Recursing when `isinstance(item, list)` handles arbitrary nesting depth.",
            },
        ),
        (
            ("sort", "mergesort", "merge sort", "quicksort", "quick sort"),
            {
                "title": "Merge Sort (Divide & Conquer)",
                "function_name": "sort_array",
                "params": ["nums"],
                "return_type": "List[int]",
                "pattern_name": "Divide and Conquer Merge Sort",
                "approach_summary": "Recursively split the array in half and merge sorted halves in O(n log n) worst-case time.",
                "rejected_naive": "Bubble/insertion sort degrades to O(n^2) on reversed inputs.",
                "invariants": ["Each recursive call returns a sorted copy of its slice"],
                "steps_outline": ["Base case: len <= 1", "Split at mid = len // 2", "Merge sorted left and right halves"],
                "expected_time": "O(n log n)",
                "expected_space": "O(n)",
                "code": "def sort_array(nums):\n    if len(nums) <= 1:\n        return list(nums)\n    mid = len(nums) // 2\n    left = sort_array(nums[:mid])\n    right = sort_array(nums[mid:])\n    res = []\n    i = j = 0\n    while i < len(left) and j < len(right):\n        if left[i] <= right[j]:\n            res.append(left[i]); i += 1\n        else:\n            res.append(right[j]); j += 1\n    res.extend(left[i:])\n    res.extend(right[j:])\n    return res\n",
                "test_cases": [
                    {"inputs": [[5, 2, 9, 1, 5, 6]], "expected": [1, 2, 5, 5, 6, 9], "label": "standard"},
                    {"inputs": [[]], "expected": [], "label": "empty"},
                ],
                "checkpoint_prompt": "What is the worst-case time complexity of Merge Sort?",
                "checkpoint_expected": ["n log n", "nlogn", "o(n log n)"],
                "checkpoint_choices": ["O(n log n)", "O(n^2)"],
                "checkpoint_hint": "There are log2(n) split levels, each doing O(n) merge work.",
                "checkpoint_reveal": "Merge Sort always takes O(n log n) time across log(n) merge levels.",
            },
        ),
        (
            ("rotate array", "rotate list"),
            {
                "title": "Rotate Array Right by K",
                "function_name": "rotate_array",
                "params": ["nums", "k"],
                "return_type": "List[int]",
                "pattern_name": "Modulo Reversal / Slice Rotation",
                "approach_summary": "Normalize k %= len(nums) and reverse whole array, first k, and remaining n-k elements.",
                "rejected_naive": "Popping and inserting at index 0 k times takes O(n * k) time.",
                "invariants": ["k is reduced modulo n so k >= n wraps cleanly"],
                "steps_outline": ["Handle empty array", "k %= len(nums)", "Return nums[-k:] + nums[:-k] if k else list(nums)"],
                "expected_time": "O(n)",
                "expected_space": "O(n)",
                "code": "def rotate_array(nums, k):\n    if not nums:\n        return []\n    k = k % len(nums)\n    if k == 0:\n        return list(nums)\n    return nums[-k:] + nums[:-k]\n",
                "test_cases": [
                    {"inputs": [[1, 2, 3, 4, 5], 2], "expected": [4, 5, 1, 2, 3], "label": "standard"},
                    {"inputs": [[1, 2], 5], "expected": [2, 1], "label": "k_gt_n"},
                ],
                "checkpoint_prompt": "Why should we compute `k = k % len(nums)` before rotating?",
                "checkpoint_expected": ["wrap", "modulo", "greater", "cycle", "len"],
                "checkpoint_choices": ["Rotating by len(nums) returns the original array", "To sort the array"],
                "checkpoint_hint": "Every `n` rotations brings every item back to where it started.",
                "checkpoint_reveal": "Reducing `k % len(nums)` handles rotations larger than the array length in one pass.",
            },
        ),
        (
            ("sum of digits", "digit sum"),
            {
                "title": "Sum of Digits",
                "function_name": "sum_of_digits",
                "params": ["n"],
                "return_type": "int",
                "pattern_name": "Modulo-10 Digit Extraction",
                "approach_summary": "Extract digits of abs(n) repeatedly via n % 10 and n //= 10.",
                "rejected_naive": "Converting to string allocates extra memory.",
                "invariants": ["total equals sum of processed least-significant digits"],
                "steps_outline": ["n = abs(n)", "While n > 0: total += n % 10; n //= 10"],
                "expected_time": "O(log10 n)",
                "expected_space": "O(1)",
                "code": "def sum_of_digits(n: int) -> int:\n    n = abs(n)\n    total = 0\n    while n > 0:\n        total += n % 10\n        n //= 10\n    return total\n",
                "test_cases": [
                    {"inputs": [1234], "expected": 10, "label": "standard"},
                    {"inputs": [0], "expected": 0, "label": "zero"},
                    {"inputs": [-59], "expected": 14, "label": "negative"},
                ],
                "checkpoint_prompt": "Which arithmetic operations extract the last digit and remove it?",
                "checkpoint_expected": ["%", "//", "mod", "divide"],
                "checkpoint_choices": ["`n % 10` extracts, `n // 10` removes", "`n * 10` extracts"],
                "checkpoint_hint": "Remainder by 10 gives the ones digit.",
                "checkpoint_reveal": "Using `n % 10` and `n //= 10` sums digits in O(1) extra space.",
            },
        ),
        (
            ("even number", "odd number", "filter even", "filter odd", "even elements", "odd elements"),
            {
                "title": "Filter Even / Odd Numbers",
                "function_name": "filter_numbers",
                "params": ["nums"],
                "return_type": "List[int]",
                "pattern_name": "Linear Predicate Filter",
                "approach_summary": "Scan the list once and keep elements matching `x % 2 == 0` (even) or `x % 2 != 0` (odd).",
                "rejected_naive": "Modifying the list in place while iterating skips elements.",
                "invariants": ["Result preserves original relative order of matching elements"],
                "steps_outline": ["Iterate over each x in nums", "Append x when parity condition holds"],
                "expected_time": "O(n)",
                "expected_space": "O(n)",
                "code": (
                    "def filter_numbers(nums):\n    return [x for x in nums if x % 2 != 0]\n"
                    if "odd" in low and "even" not in low else
                    "def filter_numbers(nums):\n    return [x for x in nums if x % 2 == 0]\n"
                ),
                "test_cases": (
                    [{"inputs": [[1, 2, 3, 4, 5]], "expected": [1, 3, 5], "label": "standard"}, {"inputs": [[]], "expected": [], "label": "empty"}]
                    if "odd" in low and "even" not in low else
                    [{"inputs": [[1, 2, 3, 4, 5]], "expected": [2, 4], "label": "standard"}, {"inputs": [[]], "expected": [], "label": "empty"}]
                ),
                "checkpoint_prompt": "How do we check if an integer `x` is even or odd in O(1) time?",
                "checkpoint_expected": ["%", "mod", "remainder", "2"],
                "checkpoint_choices": ["Check `x % 2 == 0`", "Convert `x` to string and check length"],
                "checkpoint_hint": "Look at the remainder when dividing by 2.",
                "checkpoint_reveal": "`x % 2 == 0` checks evenness in O(1) time.",
            },
        ),
        (
            ("longest common prefix", "common prefix"),
            {
                "title": "Longest Common Prefix",
                "function_name": "longest_common_prefix",
                "params": ["words"],
                "return_type": "str",
                "pattern_name": "Horizontal Prefix Shrinking",
                "approach_summary": "Start with `prefix = words[0]` and shorten it while subsequent words do not start with it.",
                "rejected_naive": "Checking all substrings of every word wastes quadratic time.",
                "invariants": ["`prefix` is a common prefix of all words scanned so far"],
                "steps_outline": ["Return '' if empty", "Initialize prefix = words[0]", "Trim prefix until w.startswith(prefix)"],
                "expected_time": "O(S)",
                "expected_space": "O(1)",
                "code": "def longest_common_prefix(words):\n    if not words:\n        return ''\n    prefix = words[0]\n    for w in words[1:]:\n        while not w.startswith(prefix):\n            prefix = prefix[:-1]\n            if not prefix:\n                return ''\n    return prefix\n",
                "test_cases": [
                    {"inputs": [["flower", "flow", "flight"]], "expected": "fl", "label": "standard"},
                    {"inputs": [["dog", "racecar", "car"]], "expected": "", "label": "none"},
                ],
                "checkpoint_prompt": "What happens to the common prefix if any pair of words shares no starting letter?",
                "checkpoint_expected": ["empty", "''", "stop", "return"],
                "checkpoint_choices": ["It shrinks to `''` and we can return immediately", "We skip that word"],
                "checkpoint_hint": "A common prefix must appear at the start of every word.",
                "checkpoint_reveal": "Shrinking `prefix` until `w.startswith(prefix)` returns `''` early if no prefix exists.",
            },
        ),
        (
            ("reverse words",),
            {
                "title": "Reverse Words in Sentence",
                "function_name": "reverse_words",
                "params": ["s"],
                "return_type": "str",
                "pattern_name": "Tokenize & Reverse",
                "approach_summary": "Split on whitespace to collapse extra spaces, reverse the token list, and join with single spaces.",
                "rejected_naive": "Reversing characters reverses each word instead of word order.",
                "invariants": ["Words remain intact while word order reverses"],
                "steps_outline": ["Split s with s.split()", "Reverse word list", "Join with ' '"],
                "expected_time": "O(n)",
                "expected_space": "O(n)",
                "code": "def reverse_words(s: str) -> str:\n    return ' '.join(s.split()[::-1])\n",
                "test_cases": [
                    {"inputs": ["hello world from python"], "expected": "python from world hello", "label": "standard"},
                    {"inputs": ["  spaced   out  "], "expected": "out spaced", "label": "spaces"},
                ],
                "checkpoint_prompt": "Why does `s.split()` work better than `s.split(' ')` when reversing words?",
                "checkpoint_expected": ["whitespace", "space", "extra", "trim", "multiple"],
                "checkpoint_choices": ["`s.split()` strips leading/trailing and collapses multiple spaces", "They behave identically"],
                "checkpoint_hint": "Consider inputs with multiple spaces between words.",
                "checkpoint_reveal": "`s.split()` cleanly handles arbitrary whitespace around and between words.",
            },
        ),
        (
            ("sum of", "sum all", "average", "mean", "product of", "minimum", "maximum", "min and max", "largest", "smallest"),
            {
                "title": "Array Reduction / Aggregation",
                "function_name": "aggregate_array",
                "params": ["nums"],
                "return_type": "float",
                "pattern_name": "Single-Pass Linear Reduction",
                "approach_summary": "Scan the list once updating the accumulator (sum, product, min, max, or mean).",
                "rejected_naive": "Sorting the entire list just to find extrema takes O(n log n).",
                "invariants": ["Accumulator reflects all elements visited so far"],
                "steps_outline": ["Handle empty input", "Scan elements once updating accumulator"],
                "expected_time": "O(n)",
                "expected_space": "O(1)",
                "code": (
                    "def aggregate_array(nums):\n    if not nums:\n        return 0\n    acc = 1\n    for x in nums:\n        acc *= x\n    return acc\n"
                    if "product" in low or "multiply" in low else
                    "def aggregate_array(nums):\n    if not nums:\n        return None\n    return sum(nums) / len(nums)\n"
                    if "average" in low or "mean" in low else
                    "def aggregate_array(nums):\n    if not nums:\n        return None\n    best = nums[0]\n    for x in nums[1:]:\n        if x < best:\n            best = x\n    return best\n"
                    if "min" in low or "smallest" in low else
                    "def aggregate_array(nums):\n    if not nums:\n        return None\n    best = nums[0]\n    for x in nums[1:]:\n        if x > best:\n            best = x\n    return best\n"
                    if "max" in low or "largest" in low else
                    "def aggregate_array(nums):\n    total = 0\n    for x in nums:\n        total += x\n    return total\n"
                ),
                "test_cases": (
                    [{"inputs": [[2, 3, 4]], "expected": 24, "label": "standard"}, {"inputs": [[]], "expected": 0, "label": "empty"}]
                    if "product" in low or "multiply" in low else
                    [{"inputs": [[2, 4, 6]], "expected": 4.0, "label": "standard"}]
                    if "average" in low or "mean" in low else
                    [{"inputs": [[4, 1, 9, 2]], "expected": 1, "label": "standard"}]
                    if "min" in low or "smallest" in low else
                    [{"inputs": [[4, 1, 9, 2]], "expected": 9, "label": "standard"}]
                    if "max" in low or "largest" in low else
                    [{"inputs": [[1, 2, 3, 4]], "expected": 10, "label": "standard"}, {"inputs": [[]], "expected": 0, "label": "empty"}]
                ),
                "checkpoint_prompt": "What time and space complexity does a single-pass reduction achieve?",
                "checkpoint_expected": ["o(n)", "o(1)", "linear"],
                "checkpoint_choices": ["O(n) time, O(1) space", "O(n log n) time"],
                "checkpoint_hint": "Each element is visited once with one accumulator variable.",
                "checkpoint_reveal": "A single linear scan runs in O(n) time and O(1) auxiliary space.",
            },
        ),
    ]

    for keywords, spec in catalog:
        if any(kw in low for kw in keywords):
            # Guard numeric aggregation from matching string/word problems
            if "aggregate_array" == spec["function_name"] and is_word_subject:
                continue
            res = dict(spec)
            # Also extract any inline array/int from prompt and test it cleanly
            arr_m = re.search(r"\[[^\[\]]+\]", problem_text)
            if arr_m and res["params"] in (["nums"], ["words"], ["items"]):
                try:
                    arr_val = ast.literal_eval(arr_m.group(0))
                    if isinstance(arr_val, list):
                        ns: Dict[str, Any] = {}
                        exec(res["code"], {}, ns)
                        fn = ns[res["function_name"]]
                        exp_val = fn(list(arr_val))
                        res["test_cases"] = [{"inputs": [arr_val], "expected": exp_val, "label": "from_prompt"}] + list(res["test_cases"])
                except Exception:
                    pass
            return res

    # Formula-based function synthesis: e.g. "Write a Python function f(x) = 3*x + 5" or "returns x**2 + 1"
    m_formula = re.search(r"(?:def\s+)?([a-zA-Z_]\w*)\s*\(([a-zA-Z_,\s]*)\)\s*(?:=|->|returns?)\s*([^\n;]+)", problem_text, re.IGNORECASE)
    if m_formula:
        fn_name = m_formula.group(1)
        params = [p.strip() for p in m_formula.group(2).split(",") if p.strip()] or ["x"]
        expr_raw = m_formula.group(3).strip().rstrip(".")
        expr_py = expr_raw.replace("^", "**")
        try:
            ast.parse(f"def {fn_name}({', '.join(params)}):\n    return {expr_py}")
            code = f"def {fn_name}({', '.join(params)}):\n    return {expr_py}\n"
            ns: Dict[str, Any] = {}
            exec(code, {}, ns)
            fn = ns[fn_name]
            sample_in = [2 for _ in params]
            exp_val = fn(*sample_in)
            return {
                "title": f"Function `{fn_name}`",
                "function_name": fn_name,
                "params": params,
                "return_type": "float",
                "pattern_name": "Direct Expression Synthesis",
                "approach_summary": f"Evaluate `{expr_py}` directly for inputs ({', '.join(params)}).",
                "rejected_naive": "Lookup tables cannot cover continuous or unbounded inputs.",
                "invariants": [f"{fn_name}({', '.join(params)}) == {expr_py}"],
                "steps_outline": [f"Accept parameters ({', '.join(params)})", f"Return `{expr_py}`"],
                "expected_time": "O(1)",
                "expected_space": "O(1)",
                "code": code,
                "test_cases": [
                    {"inputs": sample_in, "expected": exp_val, "label": "sample_2"},
                    {"inputs": [0 for _ in params], "expected": fn(*[0 for _ in params]), "label": "zero"},
                ],
                "checkpoint_prompt": f"What is the time complexity of evaluating `{expr_py}` directly?",
                "checkpoint_expected": ["o(1)", "constant"],
                "checkpoint_choices": ["O(1) constant time", "O(n) linear time"],
                "checkpoint_hint": "A fixed number of arithmetic operations does not grow with input size.",
                "checkpoint_reveal": "Direct formula evaluation runs in O(1) time and O(1) space.",
            }
        except Exception:
            pass

    return None


def synthesize_programming_solution(problem_text: str) -> Optional[Dict[str, Any]]:
    """
    Attempts LLM-assisted structured synthesis for unseen programming problems,
    falling back to deterministic offline synthesis for general CS/math-in-code tasks.
    The returned Python code is ALWAYS validated by AST sandbox + isolated subprocess
    tests before being accepted by engine.py.
    """
    prompt = f"""You are Axiom, a rigorous algorithmic problem solver.
Solve the following programming problem and return ONLY valid JSON with these exact keys:
{{
  "title": "short title",
  "function_name": "valid_python_identifier",
  "params": ["arg1"],
  "return_type": "type hint string",
  "pattern_name": "algorithmic pattern name",
  "approach_summary": "1-2 sentence explanation of the optimal strategy",
  "rejected_naive": "1 sentence explaining a slower naive approach",
  "invariants": ["key invariant"],
  "steps_outline": ["step 1", "step 2", "step 3"],
  "expected_time": "O(...)",
  "expected_space": "O(...)",
  "code": "pure Python function using only standard builtins or typing/math/collections, no file/network/os/eval",
  "test_cases": [
    {{"inputs": [[1, 2, 3]], "expected": 3, "label": "standard"}},
    {{"inputs": [[]], "expected": null, "label": "empty"}}
  ],
  "checkpoint_prompt": "A Socratic question asking the student about the key insight before showing code",
  "checkpoint_expected": ["keyword1", "keyword2"],
  "checkpoint_choices": ["Optimal choice", "Suboptimal choice"],
  "checkpoint_hint": "Helpful nudge",
  "checkpoint_reveal": "Concise reveal explanation"
}}

Problem:
{problem_text}
"""
    data = _call_llm_json(prompt)
    if isinstance(data, dict) and data.get("code") and data.get("function_name") and data.get("test_cases"):
        return data
    return _offline_general_synthesis(problem_text)
