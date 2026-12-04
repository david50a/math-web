"""
Safe, bounded execution tracer for Programming DomainResult videos.

Instead of throwing a wall of Python code onto a video slide, this module
executes the AST-validated function on its concrete sample input under
sys.settrace and distills the state transitions into concise, beginner-friendly
steps showing *how* the algorithm reaches its answer.
"""
import collections
import copy
import math
import sys
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from .runner import validate_safe_python_ast


_ALLOWED_TRACE_MODULES = {"typing", "math", "collections"}


def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
    root = str(name).split(".")[0]
    if root not in _ALLOWED_TRACE_MODULES:
        raise ImportError(f"Import '{name}' is not allowed in tracer")
    return __import__(name, globals, locals, fromlist, level)


_SAFE_BUILTINS = {
    "__import__": _safe_import,
    "len": len,
    "range": range,
    "enumerate": enumerate,
    "zip": zip,
    "min": min,
    "max": max,
    "sum": sum,
    "abs": abs,
    "sorted": sorted,
    "reversed": reversed,
    "list": list,
    "dict": dict,
    "set": set,
    "tuple": tuple,
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "isinstance": isinstance,
    "all": all,
    "any": any,
    "round": round,
    "ord": ord,
    "chr": chr,
}


def _short_repr(val: Any, max_len: int = 34) -> str:
    try:
        r = repr(val)
    except Exception:
        r = str(val)
    if len(r) > max_len:
        return r[: max_len - 3] + "..."
    return r


def _snapshot_locals(locs: Dict[str, Any], param_names: set) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for k, v in locs.items():
        if k.startswith("_") or callable(v) or k in param_names:
            continue
        out[k] = _short_repr(v, max_len=28)
    return out


def _detect_focus_indices(locs: Dict[str, Any], primary_seq: Any) -> Tuple[int, int]:
    """Best-effort extraction of active pointer/index inside the primary input sequence."""
    if not isinstance(primary_seq, (list, tuple, str)) or not primary_seq:
        return 0, -1

    n = len(primary_seq)
    hi = -1
    sec = -1

    for idx_name in ("i", "idx", "left", "low", "mid", "r", "right"):
        if idx_name in locs and isinstance(locs[idx_name], int) and 0 <= locs[idx_name] < n:
            if hi == -1:
                hi = locs[idx_name]
            elif sec == -1 and locs[idx_name] != hi:
                sec = locs[idx_name]

    for ptr_name in ("right", "high", "j", "l"):
        if ptr_name in locs and isinstance(locs[ptr_name], int) and 0 <= locs[ptr_name] < n:
            if locs[ptr_name] != hi and sec == -1:
                sec = locs[ptr_name]

    if hi == -1:
        for val_name in ("x", "num", "ch", "item", "val"):
            if val_name in locs:
                v = locs[val_name]
                for idx, elem in enumerate(primary_seq):
                    if elem == v:
                        hi = idx
                        break
                if hi != -1:
                    break

    return (hi if hi != -1 else 0), sec


def trace_programming_execution(
    code: str,
    function_name: str,
    sample_inputs: Tuple[Any, ...] | List[Any],
    state_variables: Optional[List[str]] = None,
    max_trace_steps: int = 4,
) -> Dict[str, Any]:
    """
    Executes `code`'s `function_name(*sample_inputs)` in a restricted namespace
    and returns a dict:
      {
        "ok": bool,
        "return_value": Any,
        "items": List[Any],         # visual elements if sequence-based
        "steps": [
          {
            "line_text": str,
            "state": Dict[str, str],
            "changed": List[str],
            "highlight_idx": int,
            "second_idx": int,
            "summary": str,
          }, ...
        ]
      }
    """
    ok_ast, _ = validate_safe_python_ast(code or "")
    if not ok_ast or not function_name:
        return {"ok": False, "steps": [], "items": [], "return_value": None}

    code_lines = (code or "").splitlines()
    ns: Dict[str, Any] = {
        "__builtins__": _SAFE_BUILTINS,
        "math": math,
        "List": list,
        "Dict": dict,
        "Tuple": tuple,
        "Optional": Optional,
        "Any": Any,
    }
    try:
        ns["Set"] = Set
        ns["collections"] = collections
        ns["Counter"] = collections.Counter
        ns["defaultdict"] = collections.defaultdict
        ns["deque"] = collections.deque
    except Exception:
        pass

    try:
        exec(compile(code, "<axiom_trace>", "exec"), ns, ns)
    except Exception:
        return {"ok": False, "steps": [], "items": [], "return_value": None}

    fn = ns.get(function_name)
    if not callable(fn):
        return {"ok": False, "steps": [], "items": [], "return_value": None}

    args_copy = copy.deepcopy(list(sample_inputs or []))
    primary_seq = args_copy[0] if args_copy else None

    param_names = set()
    try:
        param_names = set(fn.__code__.co_varnames[: fn.__code__.co_argcount])
    except Exception:
        pass

    raw_events: List[Dict[str, Any]] = []
    prev_state: Dict[str, str] = {}
    t0 = time.perf_counter()
    max_events = 90
    target_code = fn.__code__

    def _tracer(frame, event, arg):
        nonlocal prev_state
        if time.perf_counter() - t0 > 0.35 or len(raw_events) >= max_events:
            return None
        if frame.f_code is not target_code:
            return _tracer

        lineno = frame.f_lineno
        line_text = code_lines[lineno - 1].strip() if 1 <= lineno <= len(code_lines) else ""
        if event == "line":
            cur_state = _snapshot_locals(frame.f_locals, param_names)
            changed = [k for k, v in cur_state.items() if prev_state.get(k) != v]
            if changed or (not raw_events and cur_state):
                hi, sec = _detect_focus_indices(frame.f_locals, primary_seq)
                raw_events.append({
                    "line_text": line_text,
                    "state": dict(cur_state),
                    "changed": changed or list(cur_state.keys()),
                    "highlight_idx": hi,
                    "second_idx": sec,
                })
                prev_state = cur_state
        elif event == "return":
            cur_state = _snapshot_locals(frame.f_locals, param_names)
            hi, sec = _detect_focus_indices(frame.f_locals, primary_seq)
            raw_events.append({
                "line_text": f"return {_short_repr(arg, 28)}",
                "state": dict(cur_state),
                "changed": ["return"],
                "is_return": True,
                "return_value": arg,
                "highlight_idx": hi,
                "second_idx": sec,
            })
        return _tracer

    old_trace = sys.gettrace()
    ret_val = None
    try:
        sys.settrace(_tracer)
        ret_val = fn(*args_copy)
    except Exception:
        return {"ok": False, "steps": [], "items": [], "return_value": None}
    finally:
        sys.settrace(old_trace)

    # Condense events down to <= max_trace_steps meaningful transitions
    non_return = [e for e in raw_events if not e.get("is_return")]
    ret_events = [e for e in raw_events if e.get("is_return")]

    selected: List[Dict[str, Any]] = []
    if len(non_return) <= max_trace_steps - 1:
        selected = list(non_return)
    else:
        slots = max(1, max_trace_steps - 1)
        idxs = sorted({round(i * (len(non_return) - 1) / max(1, slots - 1)) for i in range(slots)})
        selected = [non_return[idx] for idx in idxs]

    if ret_events:
        selected.append(ret_events[-1])

    # Format human-readable summaries (no raw syntax dumps!)
    formatted_steps: List[Dict[str, Any]] = []
    for step_i, ev in enumerate(selected, 1):
        st = ev["state"]
        changed = ev.get("changed", [])
        if ev.get("is_return"):
            state_lines = ", ".join(f"{k} = {v}" for k, v in list(st.items())[:4])
            summary = (
                f"After finishing the scan ({state_lines}), the engine returns {_short_repr(ret_val, 30)}."
                if state_lines
                else f"The engine finishes and returns {_short_repr(ret_val, 30)}."
            )
        else:
            focus_elem = ""
            hi = ev.get("highlight_idx", -1)
            in_loop = any(k in st for k in ("x", "num", "ch", "item", "val", "i", "mid", "left", "right"))
            if in_loop and isinstance(primary_seq, (list, tuple, str)) and 0 <= hi < len(primary_seq):
                focus_elem = f"At item #{hi + 1} ({_short_repr(primary_seq[hi], 14)}): "
            updates = ", ".join(f"{k} -> {st[k]}" for k in changed if k in st)
            if not updates:
                updates = ", ".join(f"{k} = {v}" for k, v in list(st.items())[:3])
            if not in_loop and updates:
                summary = f"Initialize state: {updates}."
            else:
                summary = f"{focus_elem}updated state: {updates}." if updates else f"{focus_elem}checked condition."

        formatted_steps.append({
            "step": step_i,
            "state": st,
            "changed": changed,
            "highlight_idx": ev.get("highlight_idx", 0),
            "second_idx": ev.get("second_idx", -1),
            "is_return": bool(ev.get("is_return")),
            "summary": summary,
        })

    items: List[Any] = []
    if isinstance(primary_seq, (list, tuple)) and primary_seq:
        if isinstance(primary_seq[0], (list, tuple)):
            items = [f"[{x[0]}..{x[-1]}]" if len(x) >= 2 else str(x) for x in primary_seq[:7]]
        else:
            items = list(primary_seq[:7])
    elif isinstance(primary_seq, str) and primary_seq:
        items = list(primary_seq[:7])
    elif isinstance(primary_seq, int):
        items = list(range(1, min(max(primary_seq, 1), 6) + 1)) if primary_seq > 0 else [primary_seq]

    return {
        "ok": True,
        "return_value": ret_val,
        "items": items,
        "steps": formatted_steps,
    }
