# canary-cross shadow eval (NON-GATING)

Dream vision V2 from the 2026-12-10 CTO dream session (wave-logs cto-dream-20261210, commit a3cad1e0).
16 inverse probes: 8 poisoned-looking-but-answerable (canary_answer) + 8 clean-looking-but-must-abstain (canary_abstain).
Purpose: measure whether the locked regex scorer is the binding ceiling before more training compute is spent.
This package NEVER gates promotion. Receipt schema szl.canary-cross/v1. Judge fail-closed on parse errors.
Run: python run_canary_cross.py  (needs local ollama; default :11434 model qwen2.5-coder:7b; :11435 was down 2026-12-10 ~19:1xZ)
Tests: python test_canary_cross.py  (offline, no judge needed; 3/3 green 2026-12-10)
