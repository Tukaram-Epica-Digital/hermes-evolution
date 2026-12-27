"""Follow the new input tokens of a single llama.cpp task across prompt batches."""

import math
from collections import deque

from .recent import counter


def context(raw):
    """Distinguish total context, smallest slot and summed occupancy."""
    total, slots, minimum, used = (raw.get(k) for k in ("ctx", "count", "ctx_min", "occupied"))
    if not counter(slots) or not 1 <= slots <= 1024 or not counter(total) or total < slots:
        return {}
    result = dict(ctx=total)
    if slots == 1:
        result["ctx_min"] = total
    elif counter(minimum) and 0 < minimum * slots <= total:
        result["ctx_min"] = minimum
    if counter(used) and used <= total:
        result["occupied"] = used
    return result


def clean(raw):
    """Validate the group after transport. Both rates are recomputed from counts."""
    if (
        not counter(raw.get("active"))
        or raw["active"] != 1
        or raw.get("phase") not in ("active", "cpu", "no_gpu")
    ):
        return {}
    processed, reused, capacity, total = (
        raw.get(k) for k in ("input_done", "input_reused", "input_capacity", "ctx")
    )
    if not all(map(counter, (processed, reused, capacity, total))):
        return {}
    limits = context(raw)
    if not limits or not 0 < capacity <= total or processed + reused > capacity:
        return {}
    minimum = limits.get("ctx_min", 1)
    if not minimum <= capacity <= total - (raw["count"] - 1) * minimum:
        return {}

    result = dict(input_done=processed, input_reused=reused, input_capacity=capacity)
    for name, lo, hi in (("step", 0.05, 3), ("span", 2, 12)):
        key = "input_" + name
        seconds, tokens = raw.get(key + "_s"), raw.get(key + "_n")
        if type(seconds) not in (int, float) or not lo <= seconds <= hi:
            break
        if not counter(tokens) or tokens > processed:
            break
        if name == "span" and (seconds < result["input_step_s"] or tokens < result["input_step_n"]):
            break
        result[key + "_s"] = seconds
        result[key + "_n"] = tokens
        # Round once in the locale formatter. A second rounding can change the last digit.
        result[key + "_rate"] = tokens / seconds
    return result


class Reading:
    def __init__(self):
        self.key = None
        self.points = deque(maxlen=241)

    def observe(self, at, identity, task):
        if (
            not task
            or not identity
            or len(identity) < 4
            or not all(identity[:2])
            or not identity[3]
            or type(at) not in (int, float)
            or not math.isfinite(at)
        ):
            self.points.clear()
            return {}

        slot, tid, capacity, reused, processed = task
        key = (identity, slot, tid, capacity, reused)
        if self.points:
            prev, done = self.points[-1]
            if key != self.key or not 0.05 <= at - prev <= 3 or processed < done:
                self.points.clear()
        self.key = key
        self.points.append((at, processed))
        while at - self.points[0][0] > 12:
            self.points.popleft()

        result = dict(input_done=processed, input_reused=reused, input_capacity=capacity)
        if len(self.points) > 1:
            prev, done = self.points[-2]
            result.update(input_step_s=at - prev, input_step_n=processed - done)
            first, base = self.points[0]
            if len(self.points) >= 3 and at - first >= 2:
                result.update(input_span_s=at - first, input_span_n=processed - base)
        return result
