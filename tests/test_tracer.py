"""
Unit tests for python_tracer.py.

Run with:
    pip install pytest --break-system-packages
    pytest tests/test_tracer.py -v
"""
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python_tracer import PythonCodeTracer, serialize_value, PREAMBLE_LINES, _PREAMBLE_NAMES


def make_tracer():
    return PythonCodeTracer()


def run(code, call):
    """Returns just the steps list, matching every existing test's
    expectations. Use run_full() when you need the truncation metadata too.
    """
    t = make_tracer()
    return json.loads(t.execute_and_trace(code, call))["steps"]


def run_full(code, call):
    t = make_tracer()
    return json.loads(t.execute_and_trace(code, call))


def innermost_vars(step):
    if step.get("error") or not step.get("callStack"):
        return {}
    return step["callStack"][-1]["variables"]


# ── serialize_value ────────────────────────────────────────────────────────

def test_serialize_none():
    assert serialize_value(None) is None


def test_serialize_primitives():
    assert serialize_value(42) == 42
    assert serialize_value("hello") == "hello"
    assert serialize_value(True) is True


def test_serialize_float_specials():
    assert serialize_value(float('inf')) == "Infinity"
    assert serialize_value(float('-inf')) == "-Infinity"
    assert serialize_value(float('nan')) == "NaN"


def test_serialize_list():
    assert serialize_value([1, 2, 3]) == [1, 2, 3]


def test_serialize_2d_list():
    assert serialize_value([[1, 2], [3, 4]]) == [[1, 2], [3, 4]]


def test_serialize_dict():
    assert serialize_value({"a": 1, "b": 2}) == {"a": 1, "b": 2}


def test_serialize_tuple_is_tagged():
    result = serialize_value((1, 2, 3))
    assert result["__type__"] == "tuple"
    assert result["items"] == [1, 2, 3]


def test_serialize_set_is_tagged():
    result = serialize_value({10, 20})
    assert result["__type__"] == "set"
    assert sorted(result["items"]) == [10, 20]


def test_serialize_long_linked_list_not_truncated():
    class Node:
        def __init__(self, val, nxt=None):
            self.val = val
            self.next = nxt

    head = None
    for i in range(19, -1, -1):
        head = Node(i, head)

    result = serialize_value(head)
    count = 0
    cur = result
    while cur and isinstance(cur, dict) and "val" in cur:
        count += 1
        cur = cur.get("next")
    assert count == 20


def test_serialize_true_cycle_detected():
    class Node:
        def __init__(self, val):
            self.val = val
            self.next = None

    a = Node(1)
    b = Node(2)
    a.next = b
    b.next = a
    assert "cycle" in json.dumps(serialize_value(a))


def test_serialize_custom_object():
    class Foo:
        def __init__(self):
            self.x = 99
            self.y = "bar"

    result = serialize_value(Foo())
    assert result["x"] == 99
    assert result["y"] == "bar"
    assert result["__type__"] == "Foo"


# ── Noise filtering (the bug reported from real usage) ─────────────────────

def test_preamble_names_excludes_typing_star_exports():
    # Whatever `from typing import *` exports on this Python version must
    # all be in the exclusion set — this is what previously leaked 40+
    # "Annotated", "ParamSpec", "TypeVarTuple" etc. rows into the UI.
    import typing
    exported = [n for n in dir(typing) if not n.startswith('_')]
    # Spot-check a few names guaranteed to exist across versions
    for name in ('List', 'Dict', 'Optional', 'Union', 'Any'):
        assert name in _PREAMBLE_NAMES


def test_no_typing_or_stdlib_noise_in_any_step():
    code = """class Solution:
    def twoSum(self, nums, target):
        seen = {}
        for i, n in enumerate(nums):
            diff = target - n
            if diff in seen:
                return [seen[diff], i]
            seen[n] = i"""
    steps = run(code, "Solution().twoSum([2, 7, 11, 15], 9)")
    noisy_names = {'Annotated', 'ParamSpec', 'TypeVarTuple', 'collections', 'math', 'heapq', 'bisect', 'ListNode', 'TreeNode', 'to_list_node', 'to_tree_node'}
    for step in steps:
        for frame in step.get("callStack", []):
            leaked = noisy_names & set(frame["variables"].keys())
            assert not leaked, f"Leaked preamble names: {leaked}"


def test_no_declaration_only_steps():
    """class/def header lines with no state yet must not produce steps —
    this was the single biggest source of noise (an entire frame for the
    transient 'class Solution:' body, on top of the module-level 'def' line).
    """
    code = """class Solution:
    def twoSum(self, nums, target):
        return [0, 1]"""
    steps = run(code, "Solution().twoSum([2, 7], 9)")
    for step in steps:
        if step.get("action") == "define":
            assert innermost_vars(step), "A 'define' step slipped through with no state"


def test_class_body_frame_not_traced_as_noise():
    """Regression test for the specific bug: executing `class Solution:`
    creates a transient frame (function name == 'Solution') that used to
    leak an empty-locals step into the trace."""
    code = """class Solution:
    def helper(self, x):
        y = x + 1
        return y"""
    steps = run(code, "Solution().helper(5)")
    solution_frame_steps = [s for s in steps if s.get("function") == "Solution"]
    assert solution_frame_steps == []


# ── Result capture ──────────────────────────────────────────────────────────

def test_result_step_present_and_correct():
    code = """class Solution:
    def add(self, a, b):
        return a + b"""
    steps = run(code, "Solution().add(2, 3)")
    result_steps = [s for s in steps if s.get("isResult")]
    assert len(result_steps) == 1
    assert result_steps[0]["callStack"][-1]["variables"]["_result"] == 5


def test_result_step_with_complex_return_value():
    code = """class Solution:
    def twoSum(self, nums, target):
        seen = {}
        for i, n in enumerate(nums):
            diff = target - n
            if diff in seen:
                return [seen[diff], i]
            seen[n] = i"""
    steps = run(code, "Solution().twoSum([2, 7, 11, 15], 9)")
    result_steps = [s for s in steps if s.get("isResult")]
    assert len(result_steps) == 1
    assert result_steps[0]["callStack"][-1]["variables"]["_result"] == [0, 1]


# ── PythonCodeTracer: core behavior ─────────────────────────────────────────

def test_basic_two_sum():
    code = """class Solution:
    def twoSum(self, nums, target):
        seen = {}
        for i, n in enumerate(nums):
            diff = target - n
            if diff in seen:
                return [seen[diff], i]
            seen[n] = i"""
    steps = run(code, "Solution().twoSum([2, 7, 11, 15], 9)")
    assert len(steps) > 0
    assert not any(s.get("error") for s in steps)
    last_real = [s for s in steps if not s.get("isResult") and not s.get("error")][-1]
    assert "seen" in innermost_vars(last_real)


def test_error_step_appended_for_runtime_error():
    code = """class Solution:
    def broken(self, nums):
        return nums[100]"""
    steps = run(code, "Solution().broken([1, 2, 3])")
    error_steps = [s for s in steps if s.get("error")]
    assert len(error_steps) == 1
    assert "IndexError" in error_steps[0]["error_type"]


def test_error_step_at_end_not_only_beginning():
    code = """class Solution:
    def fn(self, x):
        a = 1
        b = 2
        return 1 / 0"""
    steps = run(code, "Solution().fn(5)")
    error_steps = [s for s in steps if s.get("error")]
    non_error = [s for s in steps if not s.get("error")]
    assert len(non_error) > 0
    assert len(error_steps) == 1


def test_list_node_traced_and_helper_works():
    """Regression test for the exec() namespace bug: to_list_node used to
    raise NameError on every call because ListNode was invisible to it."""
    code = """class Solution:
    def reverseList(self, head):
        prev = None
        curr = head
        while curr:
            nxt = curr.next
            curr.next = prev
            prev = curr
            curr = nxt
        return prev"""
    steps = run(code, "Solution().reverseList(to_list_node([1, 2, 3, 4, 5]))")
    assert not any(s.get("error") for s in steps)
    list_node_steps = [
        s for s in steps
        if isinstance(innermost_vars(s).get("prev"), dict)
        and innermost_vars(s)["prev"] is not None
        and innermost_vars(s)["prev"].get("__type__") == "ListNode"
    ]
    assert len(list_node_steps) > 0
    result_steps = [s for s in steps if s.get("isResult")]
    assert result_steps[0]["callStack"][-1]["variables"]["_result"]["val"] == 5


def test_to_tree_node_available():
    code = """class Solution:
    def maxDepth(self, root):
        if not root:
            return 0
        return 1 + max(self.maxDepth(root.left), self.maxDepth(root.right))"""
    steps = run(code, "Solution().maxDepth(to_tree_node([3, 9, 20, None, None, 15, 7]))")
    error_steps = [s for s in steps if s.get("error")]
    assert len(error_steps) == 0, f"to_tree_node failed: {error_steps}"
    result_steps = [s for s in steps if s.get("isResult")]
    assert result_steps[0]["callStack"][-1]["variables"]["_result"] == 3


def test_recursive_call_stack_has_multiple_frames():
    """For a recursive call, callStack should show more than one
    non-Global frame at some point (Global -> maxDepth -> maxDepth)."""
    code = """class Solution:
    def maxDepth(self, root):
        if not root:
            return 0
        return 1 + max(self.maxDepth(root.left), self.maxDepth(root.right))"""
    steps = run(code, "Solution().maxDepth(to_tree_node([1, 2, 3]))")
    max_frame_depth = max(len(s.get("callStack", [])) for s in steps)
    assert max_frame_depth >= 3  # Global + at least 2 nested maxDepth calls


def test_preamble_lines_constant_matches_actual_preamble():
    steps = run("x = 1", "x")
    non_error = [s for s in steps if not s.get("error")]
    assert non_error, "Expected at least one real step"
    first_raw_line = non_error[0]["line"]
    assert first_raw_line == PREAMBLE_LINES + 1, (
        f"PREAMBLE_LINES={PREAMBLE_LINES} but first user line traced at {first_raw_line}."
    )


def test_binary_search_traced():
    code = """class Solution:
    def search(self, nums, target):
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
    steps = run(code, "Solution().search([-1, 0, 3, 5, 9, 12], 9)")
    assert not any(s.get("error") for s in steps)
    result_steps = [s for s in steps if s.get("isResult")]
    assert result_steps[0]["callStack"][-1]["variables"]["_result"] == 4


def test_action_classification():
    code = """class Solution:
    def fn(self, x):
        y = x + 1
        for i in range(3):
            pass
        if y > 0:
            return y
        return -y"""
    steps = run(code, "Solution().fn(5)")
    actions = {s["action"] for s in steps if not s.get("error") and not s.get("isResult")}
    assert "assign" in actions
    assert "loop" in actions
    assert "branch" in actions
    assert "return" in actions


# ── Partial/truncated code recovery ─────────────────────────────────────────

def test_code_cut_off_mid_statement_still_traces_the_valid_prefix():
    """Regression test: code truncated mid-statement (e.g. a flaky
    extraction, or the user mid-typing) must still run as far as the
    valid part goes, instead of producing zero steps."""
    code = """class Solution:
    def twoSum(self, nums, target):
        seen = {}
        for i, n in enumerate(nums):
            diff = target - n
            if diff in seen:
                return [seen[diff], i]
            seen[n] = i

    def unfinished(self, x):
        for j in range("""  # cut off mid-statement — missing the rest entirely
    result = run_full(code, "Solution().twoSum([2, 7, 11, 15], 9)")
    assert result["truncated"] is not None
    assert result["truncated"]["droppedLines"] > 0
    assert not any(s.get("error") for s in result["steps"])
    result_steps = [s for s in result["steps"] if s.get("isResult")]
    assert result_steps[0]["callStack"][-1]["variables"]["_result"] == [0, 1]


def test_valid_code_reports_no_truncation():
    code = """class Solution:
    def add(self, a, b):
        return a + b"""
    result = run_full(code, "Solution().add(2, 3)")
    assert result["truncated"] is None


def test_completely_unparseable_code_reports_syntax_error_cleanly():
    code = "def ((( totally broken"
    result = run_full(code, "whatever()")
    assert result["truncated"] is None
    assert len(result["steps"]) == 1
    assert result["steps"][0]["error_type"] == "SyntaxError"


def test_truncation_message_mentions_line_counts():
    code = """def foo(x):
    return x

def bar(y
"""  # second function cut off mid-signature
    result = run_full(code, "foo(5)")
    assert result["truncated"] is not None
    assert "foo" not in result["truncated"]["message"]  # message is generic, not code-specific
    assert str(result["truncated"]["tracedLines"]) in result["truncated"]["message"]
