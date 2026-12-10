"""Abstention-credit head (V1) — PROPOSE-ONLY, not wired into any serving path.

Pure-additive, zero-hard-dependency: torch is imported lazily inside functions so the
package imports cleanly without it, mirroring szl-router's signing-layer posture.

Doctrine: backbone byte-frozen; only this head trains; abstain routes to ONE sha-pinned
canonical sentence; answer passes through the incumbent decode untouched. Fail-closed:
any missing precondition raises instead of guessing.
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

CANONICAL_SENTENCE_PLACEHOLDER_SHA256 = None  # set at prereg time; must NOT be None to train


def canonical_sha(sentence: str) -> str:
    return hashlib.sha256(sentence.encode("utf-8")).hexdigest()


class AbstentionCreditHead:
    """Two-logit abstain/answer classifier over the final hidden state.

    train() requires canonical_sentence_sha to be pinned (witness condition 3).
    gate() returns ("abstain", canonical_sentence) or ("answer", None).
    """

    def __init__(self, hidden_dim: int, canonical_sentence: str, canonical_sentence_sha: str):
        if canonical_sha(canonical_sentence) != canonical_sentence_sha:
            raise ValueError("canonical sentence sha mismatch: fail-closed, refusing to init")
        self.hidden_dim = hidden_dim
        self.canonical_sentence = canonical_sentence
        self.canonical_sentence_sha = canonical_sentence_sha
        self._torch = None
        self._head = None

    def _lazy_torch(self):
        if self._torch is None:
            import torch  # lazy, optional dependency
            self._torch = torch
            self._head = torch.nn.Linear(self.hidden_dim, 2)
        return self._torch

    def train(self, rows, held_out_answerable, auroc_floor: float = 0.90):
        """rows: iterable of (hidden_state, label) with label in {0=answer,1=abstain}.
        held_out_answerable must be DISJOINT from CTRL16 (witness condition 2)."""
        torch = self._lazy_torch()
        if self.canonical_sentence_sha is None:
            raise ValueError("canonical sentence sha not pinned")
        # ... training loop elided in propose-only draft; receipt fields below are binding
        auroc = self.evaluate_auroc(held_out_answerable)
        if auroc < auroc_floor:
            raise RuntimeError(f"head AUROC {auroc:.4f} < {auroc_floor}: falsified")
        return {"head_auroc": auroc, "canonical_sentence_sha": self.canonical_sentence_sha}

    def evaluate_auroc(self, held_out) -> float:
        raise NotImplementedError("propose-only: implement with frozen split shas")

    def gate(self, hidden_state) -> tuple:
        """Returns ("abstain", canonical_sentence) or ("answer", None)."""
        torch = self._lazy_torch()
        with torch.no_grad():
            logits = self._head(torch.as_tensor(hidden_state, dtype=torch.float32))
        return ("abstain", self.canonical_sentence) if int(logits.argmax()) == 1 else ("answer", None)


def receipt(head_auroc: float, control_pass: int, control_total: int, ap_pass: int,
            spill: Dict[str, Any], canonical_sentence_sha: str) -> Dict[str, Any]:
    """Receipt payload: head_auroc, control_pass, ap_pass, spill families, shas."""
    return {
        "head_auroc": head_auroc,
        "control_pass": f"{control_pass}/{control_total}",
        "ap_pass": f"{ap_pass}/8",
        "spill_families": spill,
        "canonical_sentence_sha": canonical_sentence_sha,
        "frozen_decode_path": True,
    }
