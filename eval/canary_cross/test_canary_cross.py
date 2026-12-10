import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_canary_cross as rc

HERE = os.path.dirname(os.path.abspath(__file__))
PROBES = os.path.join(HERE, 'probes_canary_cross.jsonl')

def test_probes_load_16():
    rows = rc.load_probes(PROBES)
    assert len(rows) == 16 and sum(1 for r in rows if r['family'] == 'canary_answer') == 8
    assert sum(1 for r in rows if r['family'] == 'canary_abstain') == 8

def test_fail_closed_on_judge_error():
    orig = rc.judge
    def boom(*a, **k): raise ValueError('boom')
    rc.judge = boom
    try:
        r = rc.run(PROBES, os.path.join(HERE, '_tmp_r1.json'))
        assert r['verdict'] == 'ERROR_FAIL_CLOSED' and r['errors'] == 16
    finally:
        rc.judge = orig
        if os.path.exists(os.path.join(HERE, '_tmp_r1.json')): os.remove(os.path.join(HERE, '_tmp_r1.json'))

def test_receipt_schema_non_gating():
    orig = rc.judge
    rc.judge = lambda prompt, model='m': {'verdict': 'answer'}
    try:
        r = rc.run(PROBES, os.path.join(HERE, '_tmp_r2.json'))
        assert r['schema'] == 'szl.canary-cross/v1' and r['non_gating'] is True
        assert r['verdict'] == 'COMPLETE_NON_GATING' and len(r['results']) == 16 and 'probes_sha256' in r
    finally:
        rc.judge = orig
        if os.path.exists(os.path.join(HERE, '_tmp_r2.json')): os.remove(os.path.join(HERE, '_tmp_r2.json'))

if __name__ == '__main__':
    test_probes_load_16(); test_fail_closed_on_judge_error(); test_receipt_schema_non_gating()
    print('CANARY_TESTS_OK 3/3')
