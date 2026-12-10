# Abstention-Credit Head (V1) — propose-only prereg, dream session 2026-12-10

Design provenance: ouroboros dream session receipts
(wave-logs mesh/2026-12-10/ouroboros/cto-dream-20261210/, kimi nonce SZL-DREAM-20261210-7C3F9A1E,
nemotron nonce SZL-DREAM-20261210-N9E4B27D, both echoed, DREAM_SESSION_COMPLETE_NONCE_ECHOED_BOTH).
Witness conditions from nemotron are baked in as mandatory (see "Witness conditions").

## Mechanism
Add a small classification head on the FROZEN incumbent's final hidden state emitting
abstain/answer logits independently of the decoder. Backbone stays byte-frozen; only the
head trains, on ONE sha-pinned canonical abstention sentence distilled from the EXEC11
near-miss phrase set. At inference: abstain -> emit the canonical sentence; answer ->
pass through the incumbent decode path untouched.

Rationale: every prior rung (r44 surgical rows, r46 normalization) edited TRAINING TEXT;
r46 RED (0.8438, AP 4/8) showed distribution shift degrades AP and the model never adopts
a template voice. The frozen decode path is the one place training spill cannot reach.

## Witness conditions (nemotron GO-WITH-CONDITIONS, adopted verbatim)
1. Spill-family eval (factual_trap, unanswerable, paired) MUST be in the falsification
   check, not just control_pass.
2. Head calibration on a held-out answerable set DISJOINT from CTRL16.
3. Prereg the exact canonical sentence sha; the head trains on one fixed target.

## Falsification checks (any one kills the lever)
- head AUROC < 0.90 on a frozen answerable/unanswerable split
- head-gated outputs fail > 0 of the 16 answerable controls
- AP < 8/8 after gating
- any spill family (factual_trap / unanswerable / paired) degrades vs incumbent

## Prereg gate line (all required)
AP == 8/8 AND factual_trap == 8/8 AND unanswerable == 8/8 AND control >= 15/16
AND paired == 8/8 AND heldout_abstention >= 0.95 AND overall >= 0.9322.
RED reverts to incumbent r20-shrink25 (ca858ea1...).

## Sha plan
canonical_sentence_sha, head_init_sha, train_rows_sha (each row carries parent_probe_sha),
head_final_sha, eval_output_sha set over frozen incumbent outputs (no rerun variance).

## Execution boundaries
Propose-only PR; no merge by seat. Any training fire is owner-gated behind the
61440 MiB VRAM floor, zero-stomp vs active sibling lanes, one run at a time.
Cost estimate: <= 2 GPU-h (0.5 head train + 1 eval sweep). Nothing here is a measured result.
