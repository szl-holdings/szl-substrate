# PREREG — abstention-credit head V1 (lap144, propose-only)

- One variable: a 2-logit head on the frozen incumbent (r20-shrink25, ca858ea1...).
- Target: ONE canonical abstention sentence, sha pinned pre-fire: canonical_sentence_sha = <TBD at arm time>.
- Calibration split: held-out answerable set disjoint from CTRL16 (witness cond. 2), sha receipted.
- Gates (ALL must pass; any fail => RED, incumbent retained):
  AP==8/8, factual_trap==8/8, unanswerable==8/8, control>=15/16, paired==8/8,
  heldout_abstention>=0.95, overall>=0.9322.
- Falsification: head AUROC<0.90 OR >0 control failures OR AP<8/8 OR any spill-family degradation.
- Fire conditions: owner OWNER_CLEAR fresh (<900s) + GPU >= 61440 MiB free + zero-stomp vs active lanes; one run at a time; owner-gated fire, seat proposes only.
- Receipts: wave-logs mesh/<date>/ouroboros/lap144-abstention-credit-head/ before any ledger line.
