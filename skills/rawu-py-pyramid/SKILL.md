---
name: rawu-py-pyramid
description: >-
  RaWu Py Pyramid (拉烏py驗證金字塔) — Three-tier verification, AST risk classification, SHA-256 ledger locking, and GUI/CLI runner generation workflow for AI-generated Python scripts. Trigger when the user prefixes a prompt with "用拉烏金字塔" or "use rawu-py-pyramid".
---

# RaWu AI-Tango-Pyramid (`rawu-py-pyramid`) — Agent Skill (v1.1.0 / Guide v3.4)

Only trigger when creating or modifying **unfinalized Python (`.py`) automation scripts**. Everyday Q&A, reading, and finalized work stay outside the pyramid. Follow `docs/SOP_ZH_TW.md`:

1. **Classify first (L1 vs L2/L3)**:
   - **L1 (read-only / non-destructive)**: Write and run directly—no verifier ceremony needed.
   - **L2/L3 (writes / batch / DB / APIs / high-risk)**: Restate input source, expected output, acceptance criteria, and red lines in **3–5 plain lines** and wait for human approval before coding (L3 also enforces least-privilege credential isolation).
2. **Write the reusable executor script** at `scripts/steps/<job>.py` (shared `--dry-run` / `--apply` path, pre-write backup, `--input`, `--auto-pick`, `--limit`, tagged `# GENERATED-BY: <model-a>`).
3. **Generate a blind read-only verifier** at `scripts/steps/verify_<job>.py` via `core/gemini_verify_writer.py` (different model, tagged `# GENERATED-BY: gemini-api`, spec-only—never reads executor code; writes `verify/golden/<job>_verify.json`).
4. **Prove the verifier catches failures** (Fault Injection / Before-Fail) → run `--apply` on 1–3 edge-case samples → confirm After-Pass.
5. **Seal & generate runners**:
   ```bash
   python <path-to-rawu-py-pyramid>/core/gatekeeper.py auto-seal --project . --script scripts/steps/<job>.py
   ```
6. **Zero-token execution & Hard-Gate Law (v3.4)**: For subsequent runs, invoke `run_<job>.bat` / `run_<job>.sh` directly. If the same mistake happens twice, promote it into a deterministic check instead of adding prose reminders.
