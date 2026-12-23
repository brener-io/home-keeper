---
name: py-test
description: Write pytest tests that check behaviour through real files and real commands, with few mocks. Use when adding or changing Python tests, fixing a bug, or deciding what to mock.
---

# Test Python

## The loop

1. Write one test for the next behaviour and run it. **It must fail, and for the reason you expect.**
2. Write the least code that passes it.
3. Tidy up while everything is green.

A bug fix starts the same way: a test that shows the bug, red, before any change.

## What to test

- **What the caller sees**: return values, output, exit codes, files on disk. A test that breaks when you rename a
  private function is testing the wrong thing.
- **Go in through the front door.** Run the real command or call the public function. Test an inner function directly
  only when it has many cases of its own.
- Cover what goes wrong as well as what works: empty, missing, already done, done twice.
- Leave the standard library and other people's packages to their own tests.

## How to write one

- A plain function whose name is a sentence: `test_two_files_with_the_same_tidy_name_are_refused`. No test classes.
- Shared fixtures live in `tests/conftest.py`; a fixture used by one file stays in that file.
- **Prefer a function that builds data over a shared object.** `make_order(paid=False)` lets each test state what
  matters to it, and no test can spoil another's.
- Use `pytest.mark.parametrize` when only the values differ. When the steps differ, write another test.
- Check the part that matters: `assert "is not a folder" in done.stderr`, not the whole text.

## Real before fake

| Needs | Use |
|---|---|
| Files | `tmp_path` |
| A command-line tool | `subprocess.run([sys.executable, "-m", "<package>", ...])` |
| git, a database | A real, throwaway one |
| Environment variables | `monkeypatch.setenv` |
| The time | Pass the time in |
| The network, or anything that costs money or sends messages | A fake, passed in |

Fake only the last row. When you use a mock, give it the real class (`MagicMock(spec=Client)`), so a wrong method name
fails.

## Example

```python
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "tidy_names", *args],
        text=True,
        capture_output=True,
        check=False,
    )


@pytest.mark.parametrize("name", ["My File.txt", "my_file.txt"])
def test_an_untidy_name_is_reported_but_not_changed(tmp_path: Path, name: str) -> None:
    (tmp_path / name).touch()
    done = run(str(tmp_path))
    assert done.returncode == 1
    assert "my-file.txt" in done.stdout
    assert (tmp_path / name).exists()
```

**Done when** the whole suite passes, and each new test has been seen to fail without the code it covers.
