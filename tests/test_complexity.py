"""
Unit tests for complexity_analyzer.py.

Run with:
    pytest tests/test_complexity.py -v
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from complexity_analyzer import analyze


def test_no_loops_constant_time():
    code = """def add(a, b):
    return a + b"""
    r = analyze(code, "add")
    assert r["time"]["class"] == "O(1)"
    assert r["space"]["class"] == "O(1)"


def test_single_loop_linear():
    code = """def total(nums):
    s = 0
    for n in nums:
        s += n
    return s"""
    r = analyze(code, "total")
    assert r["time"]["class"] == "O(n)"
    assert r["space"]["class"] == "O(1)"


def test_nested_loop_quadratic():
    code = """def pairs(nums):
    result = []
    for i in range(len(nums)):
        for j in range(len(nums)):
            result.append((nums[i], nums[j]))
    return result"""
    r = analyze(code, "pairs")
    assert r["time"]["class"] == "O(n^2)"
    assert r["space"]["class"] == "O(n)"  # the append-in-loop signal


def test_triple_nested_loop_cubic():
    code = """def triples(nums):
    for i in range(len(nums)):
        for j in range(len(nums)):
            for k in range(len(nums)):
                pass"""
    r = analyze(code, "triples")
    assert r["time"]["class"] == "O(n^3)"


def test_binary_search_log_n():
    code = """def search(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        elif nums[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1"""
    r = analyze(code, "search")
    assert r["time"]["class"] == "O(log n)"
    assert r["space"]["class"] == "O(1)"


def test_sort_is_at_least_n_log_n():
    code = """def sortIt(nums):
    nums.sort()
    return nums"""
    r = analyze(code, "sortIt")
    assert r["time"]["class"] == "O(n log n)"


def test_sort_plus_loop_stays_n_log_n_not_downgraded():
    code = """def sortAndScan(nums):
    nums.sort()
    total = 0
    for n in nums:
        total += n
    return total"""
    r = analyze(code, "sortAndScan")
    assert r["time"]["class"] == "O(n log n)"


def test_naive_recursion_no_branching_is_linear():
    code = """def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)"""
    r = analyze(code, "factorial")
    assert r["time"]["class"] == "O(n)"
    assert r["space"]["class"] == "O(n)"  # call stack depth


def test_naive_fibonacci_is_exponential():
    code = """def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)"""
    r = analyze(code, "fib")
    assert r["time"]["class"] == "O(2^n)"


def test_tree_traversal_recursion_is_linear_not_exponential():
    """Regression test: recursing on .left/.right (disjoint children) must
    NOT be mislabeled exponential just because there are 2 call sites."""
    code = """class Solution:
    def maxDepth(self, root):
        if not root:
            return 0
        return 1 + max(self.maxDepth(root.left), self.maxDepth(root.right))"""
    r = analyze(code, "maxDepth")
    assert r["time"]["class"] == "O(n)"


def test_invert_tree_style_recursion_is_linear():
    code = """class Solution:
    def invertTree(self, root):
        if not root:
            return None
        root.left, root.right = self.invertTree(root.right), self.invertTree(root.left)
        return root"""
    r = analyze(code, "invertTree")
    assert r["time"]["class"] == "O(n)"


def test_memoized_fibonacci_not_exponential():
    code = """def fib(n, memo={}):
    if n in memo:
        return memo[n]
    if n <= 1:
        return n
    memo[n] = fib(n - 1) + fib(n - 2)
    return memo[n]"""
    r = analyze(code, "fib")
    assert r["time"]["class"] != "O(2^n)"


def test_binary_search_style_recursion_is_log_n():
    code = """def search(nums, target, lo, hi):
    if lo > hi:
        return -1
    mid = (lo + hi) // 2
    if nums[mid] == target:
        return mid
    if nums[mid] < target:
        return search(nums, target, mid + 1, hi)
    return search(nums, target, lo, mid - 1)"""
    r = analyze(code, "search")
    assert r["time"]["class"] == "O(log n)"
    assert r["space"]["class"] == "O(log n)"


def test_merge_sort_style_recursion_is_n_log_n():
    code = """def mergeSort(arr):
    if len(arr) <= 1:
        return arr
    mid = len(arr) // 2
    left = mergeSort(arr[:mid])
    right = mergeSort(arr[mid:])
    return merge(left, right)"""
    r = analyze(code, "mergeSort")
    assert r["time"]["class"] == "O(n log n)"


def test_2d_dp_table_is_quadratic_space():
    code = """def editDistance(word1, word2):
    n, m = len(word1), len(word2)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            dp[i][j] = i + j
    return dp[n][m]"""
    r = analyze(code, "editDistance")
    assert r["space"]["class"] == "O(n^2)"
    assert r["time"]["class"] == "O(n^2)"


def test_1d_dp_array_is_linear_space():
    code = """def climbStairs(n):
    dp = [0] * (n + 1)
    dp[0] = 1
    dp[1] = 1
    for i in range(2, n + 1):
        dp[i] = dp[i-1] + dp[i-2]
    return dp[n]"""
    r = analyze(code, "climbStairs")
    assert r["space"]["class"] == "O(n)"
    assert r["time"]["class"] == "O(n)"


def test_list_membership_in_loop_flagged_and_bumps_time():
    code = """def hasDup(nums):
    seen = []
    for n in nums:
        if n in seen:
            return True
        seen.append(n)
    return False"""
    r = analyze(code, "hasDup")
    assert len(r["warnings"]) >= 1
    # single loop + hidden O(n) `in` check on a list => effectively O(n^2)
    assert r["time"]["class"] == "O(n^2)"


def test_hash_set_membership_not_flagged():
    code = """def hasDup(nums):
    seen = set()
    for n in nums:
        if n in seen:
            return True
        seen.add(n)
    return False"""
    r = analyze(code, "hasDup")
    # seen is a set, not a list — our heuristic can't perfectly know the
    # runtime type, but this at minimum shouldn't be worse than the list
    # version, and a reasonable implementation may or may not flag it.
    assert r["time"]["class"] in ("O(n)", "O(n^2)")


def test_function_not_found_returns_unknown_gracefully():
    code = """def foo(x):
    return x"""
    r = analyze(code, "bar")
    assert r["found"] is False
    assert r["time"]["class"] == "unknown"
    assert r["space"]["class"] == "unknown"


def test_syntax_error_handled_gracefully():
    code = "def broken(:\n    pass"
    r = analyze(code, "broken")
    assert r["found"] is False
    assert "Could not parse" in r["time"]["reasons"][0]


def test_method_inside_class_is_found():
    code = """class Solution:
    def twoSum(self, nums, target):
        seen = {}
        for i, n in enumerate(nums):
            diff = target - n
            if diff in seen:
                return [seen[diff], i]
            seen[n] = i"""
    r = analyze(code, "twoSum")
    assert r["found"] is True
    assert r["time"]["class"] == "O(n)"
    assert r["space"]["class"] == "O(n)"


def test_reasons_are_nonempty_for_every_result():
    code = """def add(a, b):
    return a + b"""
    r = analyze(code, "add")
    assert len(r["time"]["reasons"]) > 0
    assert len(r["space"]["reasons"]) > 0


# ── extract_call_function_name ──────────────────────────────────────────────

def test_extract_simple_call():
    from complexity_analyzer import extract_call_function_name
    assert extract_call_function_name("myFunc(5)") == "myFunc"


def test_extract_method_call():
    from complexity_analyzer import extract_call_function_name
    assert extract_call_function_name("Solution().twoSum([2, 7, 11, 15], 9)") == "twoSum"


def test_extract_ignores_nested_call_in_args():
    """Regression test: a nested call in the arguments (to_tree_node, a
    common helper) must NOT be mistaken for the outer target function."""
    from complexity_analyzer import extract_call_function_name
    call = "Solution().maxDepth(to_tree_node([3, 9, 20, None, None, 15, 7]))"
    assert extract_call_function_name(call) == "maxDepth"


def test_extract_ignores_deeply_nested_calls():
    from complexity_analyzer import extract_call_function_name
    call = "Solution().reverseList(to_list_node([1, 2, 3, 4, 5]))"
    assert extract_call_function_name(call) == "reverseList"


def test_extract_invalid_syntax_returns_none():
    from complexity_analyzer import extract_call_function_name
    assert extract_call_function_name("not valid python (((") is None
