# LAP145 hardening addendum (2026-12-10)

- Labor: kimi-k3.1-pro:cloud, nonce SZL-LAP145-V1HARD-B2E9D4 echoed exact (raw 9,806 chars, 2048-token cap, done_reason=length — tail truncated, disclosed).
- This branch now carries the hardened abstention_credit.py (174 lines): deterministic seeded init, finite/shape-validated rows, _validate_split_fingerprints enforcing CTRL16-disjoint calibration split (witness cond. 2), AUROC floor 0.90 enforced fail-closed, sha-pinned canonical sentence (cond. 3), spill-family receipt fields (cond. 1). Lazy torch; stdlib-only sha/receipt helpers.
- Witness: nemotron-3-ultra:cloud retry, nonce SZL-LAP145-V1HARD-B2E9D4 echoed exact; verdict tag V1_HARDENING_TASK_RECEIPTED. First witness attempt returned empty content (512-token thinking cap) — retried, disclosed.
- Still PROPOSE-ONLY: no training fire authorized; owner-gated behind OWNER_CLEAR freshness + 61440 MiB floor + zero-stomp.
