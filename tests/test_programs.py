"""
What the tests themselves start: it ends when it takes too long, and when the tests are stopped.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from programs import NEEDS_PS, is_running, run_apart

# Never ends, and has started a program of its own, in a session of its own as the sweep does.
ENDLESS = """
import os, subprocess, sys, time
worker = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
with open("started", "w", encoding="utf-8") as file:
    file.write(f"{os.getpid()} {worker.pid}\\n")
time.sleep(60)
"""
TESTS = f"""
import os, signal, sys
from pathlib import Path
from programs import run_apart
signal.signal(signal.SIGINT, signal.default_int_handler)  # what a script starts in the background would ignore it
run_apart([sys.executable, "-c", {ENDLESS!r}], Path("."), os.environ)
"""


def wait_for_numbers(folder: Path) -> list[str]:
    started = folder / "started"
    limit = time.monotonic() + 20
    while not (started.is_file() and started.read_text(encoding="utf-8").endswith("\n")):
        assert time.monotonic() < limit, "it never started"
        time.sleep(0.02)
    return started.read_text(encoding="utf-8").split()


def find_left(numbers: list[str]) -> list[str]:
    """
    Those that still run after a while.
    """
    limit = time.monotonic() + 10
    while (left := [number for number in numbers if is_running(number)]) and time.monotonic() < limit:
        time.sleep(0.1)
    return left


def test_a_command_that_takes_too_long_is_stopped_with_all_it_started(tmp_path: Path) -> None:
    with pytest.raises(subprocess.TimeoutExpired):
        run_apart([sys.executable, "-c", ENDLESS], tmp_path, os.environ, limit=3)
    assert find_left(wait_for_numbers(tmp_path)) == []


@NEEDS_PS
@pytest.mark.parametrize("how", ["SIGINT", "SIGTERM", "SIGKILL"])
def test_nothing_goes_on_after_the_tests_were_stopped(tmp_path: Path, how: str) -> None:
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parent)}
    tests = subprocess.Popen([sys.executable, "-c", TESTS], cwd=tmp_path, env=env, stderr=subprocess.DEVNULL)
    numbers = wait_for_numbers(tmp_path)
    tests.send_signal(getattr(signal, how))
    tests.wait(20)
    assert find_left(numbers) == []
