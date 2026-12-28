"""Run the real shipped self-test with corrupted modeled-recall claims.

Only the demo result is altered. Index construction and the preceding checks
still execute; signing is unavailable by design and no web route is exercised.
"""
from __future__ import annotations

import copy
from pathlib import Path
import sys

import pytest

from szl_substrate import szl_waqay as waqay


@pytest.fixture
def offline_waqay(monkeypatch):
    monkeypatch.setattr(waqay, "_HAVE_NUMPY", False)
    monkeypatch.setitem(sys.modules, "szl_dsse", None)
    monkeypatch.setitem(sys.modules, "szl_restraint", None)
    monkeypatch.setattr(waqay, "_RECEIPTS", [])
    return waqay


@pytest.fixture
def demo_result(offline_waqay):
    return offline_waqay.demo()


@pytest.mark.parametrize("value", [
    -0.1, 1.0, 1.1, float("nan"), float("inf"), float("-inf"),
    True, False, "0.5", None,
])
def test_self_test_rejects_invalid_modeled_recall(offline_waqay, demo_result, monkeypatch, capsys, value):
    result = copy.deepcopy(demo_result)
    result["recall_MODELED"]["recall@1"] = value
    monkeypatch.setattr(offline_waqay, "demo", lambda: result)
    with pytest.raises(AssertionError, match="modeled recall must be finite"):
        offline_waqay._self_test()
    assert "ALL OK" not in capsys.readouterr().out


@pytest.mark.parametrize("label", ["MEASURED", "", None])
def test_self_test_rejects_changed_modeled_label(offline_waqay, demo_result, monkeypatch, capsys, label):
    result = copy.deepcopy(demo_result)
    result["recall_MODELED"]["label"] = label
    monkeypatch.setattr(offline_waqay, "demo", lambda: result)
    with pytest.raises(AssertionError, match="MODELED label"):
        offline_waqay._self_test()
    assert "ALL OK" not in capsys.readouterr().out


@pytest.mark.parametrize("value", [0, 0.0, 0.5, 0.999999])
def test_self_test_accepts_valid_modeled_recall(offline_waqay, demo_result, monkeypatch, capsys, value):
    result = copy.deepcopy(demo_result)
    result["recall_MODELED"]["recall@1"] = value
    monkeypatch.setattr(offline_waqay, "demo", lambda: result)
    offline_waqay._self_test()
    assert "ALL OK" in capsys.readouterr().out


def test_self_test_accepts_actual_demo(offline_waqay, capsys):
    offline_waqay._self_test()
    assert "ALL OK" in capsys.readouterr().out


@pytest.mark.parametrize("optimization", [1, 2])
def test_optimized_module_refuses_before_self_test_work(optimization, capsys):
    path = Path(waqay.__file__)
    compiled = compile(path.read_text(), str(path), "exec", optimize=optimization)
    with pytest.raises(RuntimeError, match="without -O or -OO"):
        exec(compiled, {"__name__": "__main__", "__file__": str(path)})
    # The guard must precede even the opening self-test banner and index work.
    assert capsys.readouterr().out == ""
