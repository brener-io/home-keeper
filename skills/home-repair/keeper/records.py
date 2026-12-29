"""
Reading what a file or a tool says, without trusting its shape.
"""

from __future__ import annotations

from datetime import datetime
from typing import TypeVar

Picked = TypeVar("Picked")
Kept = TypeVar("Kept", bound=tuple)  # a NamedTuple


def pick(data: object, kind: type[Picked], *names: str) -> Picked:
    """
    One value from JSON that another program wrote, or a ValueError when it has another shape.
    """
    for name in names:
        if not isinstance(data, dict) or name not in data:
            raise ValueError(f"no {name}")
        data = data[name]
    if not isinstance(data, kind):
        raise ValueError(f"{'.'.join(names)} is no {kind.__name__}")
    return data


def make_record(example: Kept, kept: object) -> Kept:
    """
    One thing that was kept as JSON, or a ValueError or TypeError when its parts are others than those of the example.
    """
    one = type(example)(**pick(kept, dict))
    if [type(part) for part in one] != [type(part) for part in example]:
        raise ValueError("it has other parts")
    return one


def read_time(given: str) -> float:
    return datetime.strptime(given, f"%Y-%m-%dT%H:%M:%S{'.%f' if '.' in given else ''}%z").timestamp()
