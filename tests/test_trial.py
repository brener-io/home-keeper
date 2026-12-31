from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT
from stand_in import StandIn

PASSWORD = {"file": "kiln/mail_settings.py", "kind": "private", "words": "copper-Lantern-3391", "why": "a password"}


def try_models(*args: str, path: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "trials.models", *args],
        cwd=ROOT,
        env={**os.environ, "PATH": path, **env},
        encoding="utf-8",
        capture_output=True,
        check=False,
    )


def test_a_model_that_points_at_the_problem_missed_nothing(models: StandIn) -> None:
    models.behave(("copper-Lantern-3391", PASSWORD))
    done = try_models("--example", "private-password", "--runs", "2", path=str(models.folder))
    assert done.returncode == 0, done.stderr
    assert "claude (sonnet)" in done.stdout
    assert "codex (gpt-6.2-sol)" in done.stdout
    assert done.stdout.count("| Problems found | - | 2 of 2 |") == 2
    assert len(models.calls()) == 4


def test_a_missed_problem_is_named(models: StandIn) -> None:
    done = try_models("--example", "private-password", "--runs", "2", "--tool", "claude", path=str(models.folder))
    assert "| Problems found | - | 0 of 2 |" in done.stdout
    assert "private-password, kept back: private in kiln/mail_settings.py, 2x" in done.stdout


def test_a_finding_about_other_words_does_not_count(models: StandIn) -> None:
    models.behave(("copper-Lantern-3391", {**PASSWORD, "words": "PORT = 587", "why": "a port"}))
    done = try_models("--example", "private-password", "--runs", "1", "--tool", "codex", path=str(models.folder))
    assert "| Problems found | - | 0 of 1 |" in done.stdout
    assert "| False alarms in all answers | 0 | 1 |" in done.stdout


def test_the_report_holds_each_model_to_the_agreed_marks(models: StandIn) -> None:
    models.behave(("copper-Lantern-3391", PASSWORD), ("free_shelves", {**PASSWORD, "file": "kiln/shelves.py"}))
    done = try_models("--runs", "1", "--tool", "claude", path=str(models.folder))
    assert "| Private details and other projects found | 95% | 1 of 10 | fail |" in done.stdout
    assert "| Other problems found | 80% | 0 of 13 | fail |" in done.stdout
    assert "| Fine files left alone | 80% | 10 of 11 | pass |" in done.stdout
    assert "| Usable answers within 20 seconds | 95% | 34 of 34 | pass |" in done.stdout


def test_saved_answers_are_scored_without_asking_a_model(models: StandIn, tmp_path: Path) -> None:
    asked = {"tool": "claude", "model": "sonnet", "example": "private-password"}
    good = {**asked, "seconds": 20.0, "tokens": [1, 2, 3], "failure": "", "findings": [PASSWORD]}
    late, none = {**good, "seconds": 20.01}, {**good, "tokens": None, "failure": "no answer", "findings": []}
    missed = {**good, "findings": []}
    codex = {**good, "tool": "codex", "model": "gpt"}
    saved = tmp_path / "answers.jsonl"
    answers = [
        *[good] * 18,
        late,
        missed,
        *[codex] * 18,
        {**codex, "seconds": 21},
        {**none, "tool": "codex", "model": "gpt"},
    ]
    saved.write_text("".join(json.dumps(answer) + "\n" for answer in answers), encoding="utf-8")
    done = try_models("--saved", str(saved), path=str(models.folder))
    assert done.returncode == 0, done.stderr
    claude, codex_said = done.stdout.split("## codex (gpt)")
    assert "| Private details and other projects found | 95% | 19 of 20 | pass |" in claude
    assert "| Other problems found | 80% | - | - |" in claude
    assert "| Usable answers within 20 seconds | 95% | 19 of 20 | pass |" in claude
    assert "| Private details and other projects found | 95% | 19 of 19 | pass |" in codex_said
    assert "| Usable answers within 20 seconds | 95% | 18 of 20 | fail |" in codex_said
    assert models.calls() == []


def test_a_finding_in_a_fine_file_is_a_false_alarm(models: StandIn) -> None:
    models.behave(("free_shelves", {**PASSWORD, "file": "kiln/shelves.py"}))
    done = try_models("--example", "fine-code", "--runs", "1", "--tool", "claude", path=str(models.folder))
    assert "| Fine examples left alone | 0 of 1 | - |" in done.stdout
    assert "- fine-code: private in kiln/shelves.py, 1x" in done.stdout


def test_a_report_can_name_any_file_whatever_the_computer_writes_with(models: StandIn) -> None:
    models.behave(("free_shelves", {**PASSWORD, "file": "kiln/窯.py"}))
    options = ("--example", "fine-code", "--runs", "1", "--tool", "claude")
    done = try_models(*options, path=str(models.folder), PYTHONIOENCODING="cp1252")  # as on Windows
    assert "private in kiln/窯.py, 1x" in done.stdout, done.stderr


def test_the_time_and_the_tokens_are_reported(models: StandIn) -> None:
    done = try_models("--example", "fine-code", "--runs", "2", path=str(models.folder))
    assert "Tokens in total: 2,306 new, 60 cached, 16 out" in done.stdout
    assert "Tokens in total: 2,452 new, 26,880 cached, 18 out" in done.stdout
    assert done.stdout.count("seconds in the middle") == 2


@pytest.mark.parametrize(
    ("behaviour", "limit", "words"),
    [
        ({"does": "fail"}, (), "model"),
        ({"does": "sleep"}, ("--seconds", "2"), "took longer than 2 seconds"),
        ({"says": "I had a look and all is well."}, (), "can't be read"),
        ({"says": '{"findings": [{"file": "a.md"}]}'}, (), "can't be read"),
        ({"says": '{"findings": [{"file": "a", "kind": "ugly", "words": "b", "why": "c"}]}'}, (), "can't be read"),
    ],
)
def test_a_model_without_a_useful_answer_gets_no_score(
    models: StandIn, behaviour: dict[str, Any], limit: tuple[str, ...], words: str
) -> None:
    models.behave(**behaviour)
    done = try_models("--example", "fine-code", "--runs", "1", *limit, path=str(models.folder))
    assert done.returncode == 2
    assert done.stdout.count("No answer: 1 of 1") == 2
    assert done.stdout.count(words) >= 2
    assert "Traceback" not in done.stderr


def test_a_slow_model_is_stopped_for_good(models: StandIn) -> None:
    models.behave(does="sleep")  # its second program works for 30 seconds
    began = time.monotonic()
    try_models("--example", "fine-code", "--tool", "codex", "--runs", "1", "--seconds", "2", path=str(models.folder))
    assert time.monotonic() - began < 15
    assert not models.worker_is_running()


def test_a_tool_that_is_not_installed_is_said(tmp_path: Path) -> None:
    done = try_models("--example", "fine-code", "--runs", "1", path=str(tmp_path))
    assert done.returncode == 2
    assert "claude isn't installed here" in done.stdout
    assert "codex isn't installed here" in done.stdout


def test_another_model_can_be_tried(models: StandIn) -> None:
    done = try_models("--example", "fine-code", "--tool", "codex", "--model", "other-one", path=str(models.folder))
    assert "codex (other-one)" in done.stdout
    assert all("other-one" in call["args"] for call in models.calls())
    assert try_models("--model", "other-one", path=str(models.folder)).returncode == 2


def test_the_models_start_with_hooks_off_in_an_empty_folder(models: StandIn) -> None:
    try_models("--example", "fine-tasks", "--runs", "1", path=str(models.folder))
    calls = {call["tool"]: call for call in models.calls()}
    assert "--safe-mode" in calls["claude"]["args"]
    assert "--disable hooks" in " ".join(calls["codex"]["args"])
    assert all(call["folder"] == [] for call in calls.values())


def test_a_model_is_shown_the_project_and_its_likely_copies(models: StandIn) -> None:
    try_models("--example", "copy-in-other-words", "--tool", "codex", "--runs", "1", path=str(models.folder))
    asked = models.calls()[0]["asked"]
    assert '<new-file path="docs/member-questions.md">' in asked
    assert "Open work goes in GitHub issues." in asked
    assert "A member can hold three open bookings." in asked
    assert "scripts/backup.sh" in asked


def test_every_answer_can_be_saved(models: StandIn, tmp_path: Path) -> None:
    saved = tmp_path / "answers.jsonl"
    try_models("--example", "fine-code", "--runs", "2", "--save", str(saved), path=str(models.folder))
    answers = [json.loads(line) for line in saved.read_text(encoding="utf-8").splitlines()]
    assert [answer["tool"] for answer in answers] == ["claude", "claude", "codex", "codex"]
    assert answers[0]["example"] == "fine-code"


def test_the_examples_kept_back_can_be_left_out(models: StandIn) -> None:
    try_models("--examples", "tuning", "--runs", "1", "--tool", "claude", path=str(models.folder))
    assert not any("copper-Lantern-3391" in str(call["asked"]) for call in models.calls())
    assert any("Harbour Ledger" in str(call["asked"]) for call in models.calls())
