"""Per-process counter changes across up to one minute of continuous observation."""

import math
from collections import deque


def counter(value):
    # Avoid pretending to resolve unit increments above the browser's safe range.
    return type(value) is int and 0 <= value < 2**53


class Recent:
    def __init__(self):
        # The probe normally runs at most 2.5 times per second. Bound faster callers too.
        self.points = deque(maxlen=1201)
        self.identity = None

    def observe(self, at, identity, node):
        values = tuple(node.get(k) for k in ("generated", "prompt", "cached"))
        if (
            not identity
            or not all(identity[:2])
            or len(identity) < 4
            or not identity[3]
            or type(at) not in (int, float)
            or not math.isfinite(at)
            or not counter(values[0])
            or any(v is not None and not counter(v) for v in values[1:])
        ):
            self.points.clear()
            return {}

        if self.points:
            prev, counts = self.points[-1]
            if (
                identity != self.identity
                or not 0.05 <= at - prev <= 3
                or any(
                    (a is None) != (b is None) or a is not None and a < b
                    for a, b in zip(values, counts, strict=True)
                )
            ):
                self.points.clear()

        self.identity = identity
        self.points.append((at, values))
        while self.points and at - self.points[0][0] > 60:
            self.points.popleft()
        if len(self.points) < 2:
            return {}
        start, first = self.points[0]
        seconds = at - start
        changes = [v - a if v is not None else None for v, a in zip(values, first, strict=True)]
        return dict(
            recent_s=round(seconds, 3),
            recent_output=changes[0],
            recent_prompt=changes[1],
            recent_cached=changes[2],
            recent_rate=round(changes[0] / seconds, 3),
        )
