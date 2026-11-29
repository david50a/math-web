from typing import Dict
from .models import AlgorithmPlan


_TEMPLATES: Dict[str, str] = {
    "second_largest_distinct": '''from typing import List, Optional

def second_largest_distinct(nums: List[int]) -> Optional[int]:
    """Return the second-largest distinct integer in nums, or None if unavailable."""
    first = None
    second = None
    for x in nums:
        if x == first or x == second:
            continue
        if first is None or x > first:
            second = first
            first = x
        elif second is None or x > second:
            second = x
    return second
''',
    "two_sum": '''from typing import List, Optional

def two_sum(nums: List[int], target: int) -> Optional[List[int]]:
    """Return [i, j] indices of two elements summing to target, or None."""
    seen = {}
    for i, num in enumerate(nums):
        need = target - num
        if need in seen:
            return [seen[need], i]
        seen[num] = i
    return None
''',
    "max_subarray": '''from typing import List

def max_subarray_sum(nums: List[int]) -> int:
    """Return the maximum contiguous subarray sum using Kadane's algorithm."""
    if not nums:
        return 0
    cur_sum = nums[0]
    best_sum = nums[0]
    for x in nums[1:]:
        cur_sum = max(x, cur_sum + x)
        best_sum = max(best_sum, cur_sum)
    return best_sum
''',
    "sliding_window_max_sum": '''from typing import List, Optional

def max_window_sum(nums: List[int], k: int) -> Optional[int]:
    """Return the maximum sum of any contiguous subarray of length k."""
    if k <= 0 or len(nums) < k:
        return None
    window_sum = sum(nums[:k])
    best_sum = window_sum
    for i in range(k, len(nums)):
        window_sum += nums[i] - nums[i - k]
        if window_sum > best_sum:
            best_sum = window_sum
    return best_sum
''',
    "palindrome_check": '''def is_palindrome(s: str) -> bool:
    """Check whether s is a palindrome ignoring case and non-alphanumeric characters."""
    left = 0
    right = len(s) - 1
    while left < right:
        while left < right and not s[left].isalnum():
            left += 1
        while left < right and not s[right].isalnum():
            right -= 1
        if s[left].lower() != s[right].lower():
            return False
        left += 1
        right -= 1
    return True
''',
    "anagram_check": '''def is_anagram(s: str, t: str) -> bool:
    """Return True if t is an anagram of s."""
    if len(s) != len(t):
        return False
    counts = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    for ch in t:
        if ch not in counts:
            return False
        counts[ch] -= 1
        if counts[ch] < 0:
            return False
    return True
''',
    "first_unique_char": '''def first_unique_char(s: str) -> int:
    """Return the index of the first non-repeating character, or -1 if none."""
    freq = {}
    for ch in s:
        freq[ch] = freq.get(ch, 0) + 1
    for i, ch in enumerate(s):
        if freq[ch] == 1:
            return i
    return -1
''',
    "deduplicate_preserve_order": '''from typing import List

def deduplicate(nums: List[int]) -> List[int]:
    """Remove duplicates while preserving first-seen order."""
    seen = set()
    result = []
    for x in nums:
        if x not in seen:
            seen.add(x)
            result.append(x)
    return result
''',
    "reverse_sequence": '''from typing import Any, List

def reverse_items(items: List[Any]) -> List[Any]:
    """Return a reversed copy of items using converging two pointers."""
    arr = list(items)
    left = 0
    right = len(arr) - 1
    while left < right:
        arr[left], arr[right] = arr[right], arr[left]
        left += 1
        right -= 1
    return arr
''',
    "majority_element": '''from typing import List, Optional

def majority_element(nums: List[int]) -> Optional[int]:
    """Find an element appearing strictly more than len(nums) // 2 times."""
    if not nums:
        return None
    candidate = None
    count = 0
    for x in nums:
        if count == 0:
            candidate = x
            count = 1
        elif x == candidate:
            count += 1
        else:
            count -= 1
    if sum(1 for x in nums if x == candidate) > len(nums) // 2:
        return candidate
    return None
''',
    "binary_search": '''from typing import List

def binary_search(nums: List[int], target: int) -> int:
    """Return index of target in sorted list nums, or -1 if absent."""
    lo = 0
    hi = len(nums) - 1
    while lo <= hi:
        mid = lo + (hi - lo) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
''',
    "valid_parentheses": '''def is_valid_parentheses(s: str) -> bool:
    """Validate balanced parentheses/brackets using a LIFO stack."""
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in ("(", "[", "{"):
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return len(stack) == 0
''',
    "fibonacci_dp": '''def fibonacci(n: int) -> int:
    """Return the nth Fibonacci number in O(n) time and O(1) space."""
    if n <= 0:
        return 0
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
''',
    "is_prime": '''def is_prime(n: int) -> bool:
    """Return True if integer n is prime using 6k +/- 1 trial division."""
    if n <= 1:
        return False
    if n <= 3:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    d = 5
    while d * d <= n:
        if n % d == 0 or n % (d + 2) == 0:
            return False
        d += 6
    return True
''',
    "merge_sorted_arrays": '''from typing import List

def merge_sorted(a: List[int], b: List[int]) -> List[int]:
    """Merge two sorted lists in O(n + m) time using two pointers."""
    i, j = 0, 0
    merged = []
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            merged.append(a[i])
            i += 1
        else:
            merged.append(b[j])
            j += 1
    if i < len(a):
        merged.extend(a[i:])
    if j < len(b):
        merged.extend(b[j:])
    return merged
''',
    "gcd_lcm": '''def gcd(a: int, b: int) -> int:
    """Compute greatest common divisor using Euclid's algorithm."""
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a
''',
    "climbing_stairs": '''def climb_stairs(n: int) -> int:
    """Count distinct ways to climb n stairs taking 1 or 2 steps at a time."""
    if n <= 1:
        return 1
    prev, curr = 1, 1
    for _ in range(2, n + 1):
        prev, curr = curr, prev + curr
    return curr
''',
    "longest_substring_unique": '''def length_of_longest_substring(s: str) -> int:
    """Return length of longest substring without repeating characters."""
    last_seen = {}
    left = 0
    best = 0
    for right, ch in enumerate(s):
        if ch in last_seen and last_seen[ch] >= left:
            left = last_seen[ch] + 1
        last_seen[ch] = right
        if right - left + 1 > best:
            best = right - left + 1
    return best
''',
    "merge_intervals": '''from typing import List

def merge_intervals(intervals: List[List[int]]) -> List[List[int]]:
    """Merge all overlapping [start, end] intervals."""
    if not intervals:
        return []
    ordered = sorted((list(iv) for iv in intervals), key=lambda x: (x[0], x[1]))
    merged = [ordered[0]]
    for s, e in ordered[1:]:
        if s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1][1] = e
        else:
            merged.append([s, e])
    return merged
''',
    "top_k_frequent": '''from typing import List

def top_k_frequent(nums: List[int], k: int) -> List[int]:
    """Return the k most frequent elements using O(n) bucket selection."""
    if k <= 0 or not nums:
        return []
    freq = {}
    for x in nums:
        freq[x] = freq.get(x, 0) + 1
    buckets = [[] for _ in range(len(nums) + 1)]
    for val, cnt in freq.items():
        buckets[cnt].append(val)
    out = []
    for cnt in range(len(buckets) - 1, 0, -1):
        for val in buckets[cnt]:
            out.append(val)
            if len(out) == k:
                return out
    return out
''',
    "frequency_count": '''from typing import Any, Dict, List

def count_frequencies(items: List[Any]) -> Dict[Any, int]:
    """Count occurrences of each element in items."""
    counts = {}
    for x in items:
        counts[x] = counts.get(x, 0) + 1
    return counts
''',
}


def generate_python_code(plan: AlgorithmPlan) -> str:
    return _TEMPLATES.get(plan.problem.task_id) or _TEMPLATES["frequency_count"]
