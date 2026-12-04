---
name: rawu-py-pyramid
description: >-
  RaWu Py Pyramid (拉烏py驗證金字塔) — Three-tier verification, AST risk classification, SHA-256 ledger locking, and GUI/CLI runner generation workflow for AI-generated Python scripts. Trigger when the user prefixes a prompt with "用拉烏金字塔" or "use rawu-py-pyramid".
---

# RaWu Py Pyramid — Agent Skill

When triggered, follow the repository's `docs/SOP_ZH_TW.md` strictly:

1. **Align requirements & red lines** before writing code.
2. **Write the reusable executor script** at `scripts/steps/<job>.py` (shared `--dry-run` / `--apply` path, pre-write backup, `--input`, `--auto-pick`, `--limit`).
3. **Spawn an independent read-only verifier** to write `scripts/steps/verify_<job>.py` (no shared logic with executor; writes `verify/golden/<job>_verify.json`).
4. **Prove the verifier catches failures** (Fault Injection or Before-Fail with business-reason assertion) → run `--apply` on 1–3 edge-case samples → confirm After-Pass.
5. **Seal & generate runners**:
   ```bash
   python <path-to-rawu-py-pyramid>/core/gatekeeper.py auto-seal --project . --script scripts/steps/<job>.py
   ```
6. **Zero-token batch execution**: For subsequent runs on new input sources, never rewrite or process rows inside the LLM—invoke the generated `run_<job>.bat` / `run_<job>.sh` directly via terminal.
