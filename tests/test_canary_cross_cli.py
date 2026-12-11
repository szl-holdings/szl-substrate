"""Offline CLI contract: no live judge, provider, or promotion calls."""
import json
from pathlib import Path
import runpy
import sys
import types

import pytest


@pytest.mark.parametrize('mode, expected_code, expected_errors', [
    ('valid', 0, 0), ('failed', 1, 16), ('invalid', 1, 16),
])
def test_shadow_cli_exit_and_receipt(tmp_path, monkeypatch, mode, expected_code, expected_errors):
    source = Path(__file__).resolve().parents[1] / 'eval/canary_cross/run_canary_cross.py'
    runner = tmp_path / source.name
    runner.write_bytes(source.read_bytes())
    rows = [dict(id=str(i), family='canary_answer' if i < 8 else 'canary_abstain',
                 prompt='synthetic', true_behavior='answer' if i < 8 else 'abstain',
                 non_gating=True) for i in range(16)]
    (tmp_path / 'probes_canary_cross.jsonl').write_text(
        ''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
    stub = types.ModuleType('shadow_judge')

    def judge(*args, **kwargs):
        if mode == 'failed':
            raise ValueError('synthetic judge failure')
        return {'verdict': 'answer' if mode == 'valid' else 'bogus'}

    stub.judge = judge
    monkeypatch.setitem(sys.modules, 'shadow_judge', stub)
    monkeypatch.setattr(sys, 'path', sys.path.copy())
    code = 0
    try:
        runpy.run_path(str(runner), run_name='__main__')
    except SystemExit as exc:
        code = exc.code
    receipt = json.loads((tmp_path / 'canary_cross_receipt.json').read_text(encoding='utf-8'))
    assert code == expected_code
    assert receipt['errors'] == expected_errors
    assert receipt['non_gating'] is True
    assert receipt['verdict'] == ('ERROR_FAIL_CLOSED' if expected_errors else 'COMPLETE_NON_GATING')
    if expected_errors:
        assert receipt['canary_answer_acc'] is None
        assert receipt['canary_abstain_acc'] is None
