"""What would quietly spoil a result: a key in the wrong place, a wrong price, a trajectory Harbor refuses."""
import json
import tarfile
from datetime import datetime, timezone

import pytest

from sb_harbor import run_inside
from sb_harbor.agent import SecondBrain
from sb_harbor.trajectory import convert

JOB = {"backend": "openai_compat", "provider": "deepseek", "model": "deepseek-flash", "mode": "auto", "judge": "jev-latest",
       "hosts": ["api.deepseek.com"], "disabled": ["http"], "params": {}}
TOTAL = {"input": 3_000_000, "cached": 1_000_000, "output": 1_000_000}


def agent(tmp_path, **kwargs):
    return SecondBrain(logs_dir=tmp_path, model_name="deepseek/deepseek-flash", **kwargs)


def test_each_key_goes_to_its_own_setting_and_yolo_needs_no_judge():
    auto = run_inside.settings(JOB, "model-key", "judge-key")
    assert auto["openai_compat.secret_deepseek_key"] == "model-key"
    assert auto["typesafe_compat.secret_typesafe_key"] == "judge-key" and auto["kernel.approval_mode_from"] == "auto_approve"
    assert "judge-key" not in json.dumps(run_inside.settings({**JOB, "mode": "yolo"}, "model-key", "judge-key"))


def test_cost_counts_cached_input_apart_and_doubles_at_peak(tmp_path):
    a = agent(tmp_path)
    assert a._cost(TOTAL, datetime(2026, 12, 21, 22, tzinfo=timezone.utc)) == pytest.approx(0.003 + 0.30 + 0.60)
    assert a._cost(TOTAL, datetime(2026, 12, 22, 2, tzinfo=timezone.utc)) == pytest.approx(2 * 0.903)       # a Tuesday
    assert a._cost(TOTAL, datetime(2026, 12, 26, 2, tzinfo=timezone.utc)) == pytest.approx(0.903)           # a Saturday


def test_the_package_holds_the_kernel_and_plugins_and_nothing_stray(tmp_path):
    agent(tmp_path)._pack(tmp_path / "code.tar.gz")
    names = tarfile.open(tmp_path / "code.tar.gz").getnames()
    assert {"app/kernel/run.py", "app/bundled/plugins/agent/plugin.py", "run_inside.py", "cacert.pem"} <= set(names)
    assert not [n for n in names if "__pycache__" in n or n.startswith("app/tests") or "settings.json" in n]


def test_a_transcript_becomes_a_trajectory_harbor_accepts():
    nodes = [{"kind": "UserSaid", "at": 1.0, "body": {"text": "do it"}},
             {"kind": "ModelSaid", "at": 2.0, "body": {"text": "", "tool_calls": [{"id": "a", "name": "run_command", "args": {"command": "ls"}}],
                                                       "usage": {"input_tokens": 10, "output_tokens": 2, "cached_tokens": 5}}},
             {"kind": "ToolAnswered", "at": 3.0, "body": {"call_id": "a", "result": "x.txt"}},
             {"kind": "ModelSaid", "at": 4.0, "body": {"text": "done", "tool_calls": [], "usage": {}}}]
    got = convert({"main": "c", "conversations": {"c": {"nodes": nodes}}}, "s", "second-brain", "1", "m", TOTAL, 0.5)
    assert [s["source"] for s in got["steps"]] == ["user", "agent", "agent"]
    assert got["steps"][1]["observation"]["results"][0]["content"] == "x.txt"
