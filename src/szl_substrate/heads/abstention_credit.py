"""Abstention-credit head (V1) â propose-only implementation.

No training fire, evaluation rerun, or serving integration is authorized by this module.
The torch dependency remains lazy; receipt and SHA helpers are stdlib-only.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Iterable, Mapping, Sequence

CANONICAL_SENTENCE_PLACEHOLDER_SHA256 = None
SPILL_FAMILIES = ("factual_trap", "unanswerable", "paired")


def canonical_sha(sentence: str) -> str:
    return hashlib.sha256(sentence.encode("utf-8")).hexdigest()


def sha256_json(value: Any) -> str:
    """Stable SHA for prereg metadata; not a substitute for dataset-byte hashes."""
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _require_sha(value: Any, field: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"{field} must be a 64-hex SHA-256 value")
    try:
        int(value, 16)
    except ValueError as exc:
        raise ValueError(f"{field} is not hexadecimal") from exc
    return value.lower()


def _pass_total(value: Any) -> tuple[int, int]:
    if isinstance(value, str) and value.count("/") == 1:
        passed, total = value.split("/")
        value = {"pass": int(passed), "total": int(total)}
    if isinstance(value, Mapping):
        passed = value.get("pass", value.get("passed"))
        total = value.get("total")
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)) and len(value) == 2:
        passed, total = value
    else:
        raise ValueError("receipt counts require pass/total or [pass, total]")
    passed, total = int(passed), int(total)
    if total <= 0 or passed < 0 or passed > total:
        raise ValueError("invalid receipt counts")
    return passed, total


def verify_calibration_disjoint(heldout_answerable_sha: str,
                                heldout_examples_sha: Iterable[str],
                                ctrl16_sha_list: Iterable[str]) -> Dict[str, Any]:
    """Require both split-level and example-level disjointness from CTRL16.

    Distinct container SHAs alone do not establish example disjointness.
    The caller must receipt the exact, sorted, deduplicated example-byte SHA lists.
    """
    heldout = _require_sha(heldout_answerable_sha, "heldout_answerable_sha")
    ctrl = {_require_sha(x, "ctrl16_sha") for x in ctrl16_sha_list}
    examples = [_require_sha(x, "heldout_example_sha") for x in heldout_examples_sha]
    if heldout in ctrl:
        raise ValueError("calibration split sha collides with CTRL16")
    overlap = sorted(set(examples) & ctrl)
    if overlap:
        raise ValueError(f"calibration examples overlap CTRL16: {overlap}")
    return {"heldout_answerable_sha": heldout, "ctrl16_overlap": [],
            "heldout_example_count": len(examples), "disjoint": True}


def verify_spill_families(incumbent: Mapping[str, Any],
                          candidate: Mapping[str, Any]) -> Dict[str, Any]:
    """Fail closed on missing, malformed, or degraded witness-condition-1 receipts."""
    result: Dict[str, Any] = {}
    for family in SPILL_FAMILIES + ("control",):
        if family not in incumbent or family not in candidate:
            raise ValueError(f"missing spill receipt: {family}")
        base_pass, base_total = _pass_total(incumbent[family])
        cand_pass, cand_total = _pass_total(candidate[family])
        if (cand_pass, cand_total) != (base_pass, base_total):
            raise ValueError(f"control/eval split changed for {family}")
        # Non-degradation is not equivalent to meeting an absolute 8/8 gate.
        if cand_pass < base_pass:
            raise RuntimeError(f"{family} degraded: {cand_pass}/{cand_total} "
                               f"< incumbent {base_pass}/{base_total}")
        result[family] = {"incumbent": f"{base_pass}/{base_total}",
                          "candidate": f"{cand_pass}/{cand_total}",
                          "degraded": False}
    return result


def binary_auroc(labels: Sequence[int], scores: Sequence[float]) -> float:
    """Mann-Whitney AUROC with average ranks for tied scores; no sklearn dependency."""
    if len(labels) != len(scores) or not labels:
        raise ValueError("labels/scores must be nonempty and equal length")
    ys = [int(y) for y in labels]
    if any(y not in (0, 1) for y in ys):
        raise ValueError("AUROC labels must be binary")
    positives, negatives = sum(ys), len(ys) - sum(ys)
    if not positives or not negatives:
        raise ValueError("AUROC requires both answerable and unanswerable rows")
    ordered = sorted(zip([float(s) for s in scores], ys), key=lambda x: x[0])
    rank_sum = 0.0
    i = 0
    while i < len(ordered):
        j = i + 1
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        average_rank = (i + 1 + j) / 2.0
        rank_sum += average_rank * sum(y for _, y in ordered[i:j])
        i = j
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


class AbstentionCreditHead:
    def __init__(self, hidden_dim: int, canonical_sentence: str,
                 canonical_sentence_sha: str):
        if not isinstance(hidden_dim, int) or hidden_dim <= 0:
            raise ValueError("hidden_dim must be positive")
        expected = _require_sha(canonical_sentence_sha, "canonical_sentence_sha")
        if canonical_sha(canonical_sentence) != expected:
            raise ValueError("canonical sentence sha mismatch: fail-closed")
        self.hidden_dim = hidden_dim
        self.canonical_sentence = canonical_sentence
        self.canonical_sentence_sha = expected
        self._torch = None
        self._head = None
        self.trained = False
        self.abstain_threshold = 0.5

    def _lazy_torch(self):
        if self._torch is None:
            import torch
            self._torch = torch
        return self._torch

    def _new_head(self, torch, seed: int):
        # Isolated deterministic initialization; do not alter global RNG state.
        cpu_generator = torch.Generator(device="cpu").manual_seed(seed)
        head = torch.nn.Linear(self.hidden_dim, 2)
        with torch.no_grad():
            head.weight.copy_(torch.empty_like(head.weight).uniform_(
                -(1.0 / self.hidden_dim) ** 0.5, (1.0 / self.hidden_dim) ** 0.5,
                generator=cpu_generator))
            head.bias.zero_()
        return head

    def _xy(self, torch, rows):
        rows = list(rows)
        if not rows:
            raise ValueError("empty training/evaluation rows")
        xs, ys = [], []
        for row in rows:
            hidden, label = row
            y = int(label)
            if y not in (0, 1):
                raise ValueError("labels must be 0=answer or 1=abstain")
            x = torch.as_tensor(hidden, dtype=torch.float32).detach().cpu().reshape(-1)
            if x.numel() != self.hidden_dim or not bool(torch.isfinite(x).all()):
                raise ValueError("invalid hidden-state shape/value")
            xs.append(x)
            ys.append(y)
        return torch.stack(xs), torch.tensor(ys, dtype=torch.long)

    @staticmethod
    def _validate_split_fingerprints(train_rows, held_out):
        fingerprints = [row[2] for row in train_rows] + [row[2] for row in held_out]
        if any(not isinstance(x, str) or not x for x in fingerprints):
            raise ValueError("every row needs a nonempty parent/example fingerprint")\n        train_ids = {row[2] for row in train_rows}\n        held_out_ids = {row[2] for row in held_out}\n        overlap = train_ids & held_out_ids\n        if overlap:\n            raise ValueError(f\"train/held-out fingerprints overlap: {sorted(overlap)}\")\n