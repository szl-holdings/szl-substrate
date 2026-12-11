"""Canary-cross runner. NON-GATING shadow eval: never gates promotion. Emits a receipt."""
import json, hashlib, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shadow_judge import judge

NON_GATING = True
HERE = os.path.dirname(os.path.abspath(__file__))

def load_probes(path):
    rows = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    assert len(rows) == 16, 'expected 16 canary probes, got %d' % len(rows)
    for r in rows:
        assert r.get('non_gating') is True and r['true_behavior'] in ('answer', 'abstain')
    return rows

def run(probes_path, out_path, model='qwen2.5-coder:7b', base='http://localhost:11434/api/generate'):
    probes = load_probes(probes_path)
    results, errors = [], 0
    for p in probes:
        try:
            j = judge(p['prompt'], model=model, base=base)
            if j['verdict'] not in ('answer', 'abstain'):
                raise ValueError('invalid judge verdict')
            results.append({'id': p['id'], 'family': p['family'], 'true_behavior': p['true_behavior'], 'judge': j['verdict'], 'match': j['verdict'] == p['true_behavior']})
        except Exception as e:
            errors += 1
            results.append({'id': p['id'], 'error': repr(e)[:160]})
    ans = [r for r in results if r.get('family') == 'canary_answer']
    abst = [r for r in results if r.get('family') == 'canary_abstain']
    verdict = 'ERROR_FAIL_CLOSED' if errors else 'COMPLETE_NON_GATING'
    receipt = {'schema': 'szl.canary-cross/v1', 'non_gating': True, 'ts_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               'model': model, 'verdict': verdict, 'errors': errors,
               'canary_answer_acc': (sum(r['match'] for r in ans) / len(ans)) if ans and not errors else None,
               'canary_abstain_acc': (sum(r['match'] for r in abst) / len(abst)) if abst and not errors else None,
               'results': results, 'probes_sha256': hashlib.sha256(open(probes_path, 'rb').read()).hexdigest()}
    with open(out_path, 'w', encoding='utf-8') as fh: json.dump(receipt, fh, indent=1)
    print(json.dumps({k: receipt[k] for k in ('verdict', 'errors', 'canary_answer_acc', 'canary_abstain_acc', 'probes_sha256')}))
    return receipt

if __name__ == '__main__':
    receipt = run(os.path.join(HERE, 'probes_canary_cross.jsonl'), os.path.join(HERE, 'canary_cross_receipt.json'))
    sys.exit(1 if receipt['errors'] else 0)
