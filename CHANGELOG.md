# Changelog

All notable changes to **RaWu AI-Tango-Pyramid (`rawu-py-pyramid`)** will be documented in this file.

## [1.1.0] - 2026-12-26 (Guide v3.4 Alignment)
### Added
- `core/gemini_verify_writer.py`: Independent Model-B blind verifier generator (reads spec only, emits read-only `verify_<job>.py` tagged `# GENERATED-BY: gemini-api`).
- **Dual-Source Guard** in `core/gatekeeper.py`: Enforces `# GENERATED-BY:` tags on both executor and verifier scripts—hard-blocking missing tags or same-model self-verification (`test_dual_source_guard_blocks_same_model_and_missing_mark`).
- **v3.4 Hard-Gate Evolution Law**: Formalized in README—escalate any 2nd-time failure into a deterministic check instead of adding prose reminders; prioritize AI quota for independent verification.
- **L1 Zero-Friction Exemption & Pre-Coding Alignment**: Read-only/non-destructive L1 scripts run without verifier ceremony; L2/L3 require a 3–5 line plain-language alignment before coding and L3 least-privilege credential isolation.

## [1.0.0] - 2026-12-05
### Added
- `core/gatekeeper.py`: Python AST + heuristic `L1 / L2 / L3` risk classifier (ignores comment noise, detects destructive AST calls and high-risk keywords), three-piece SHA-256 ledger lock (`verify/ledger.json`), auditable emergency bypass (`verify/bypass_log.jsonl`), and cross-platform runner generation (`run_<job>.bat` + `run_<job>.sh`).
- `core/ui_launcher.py`: Zero-dependency Tkinter GUI launcher with `shlex.split` argument handling, Dry-Run / Apply modes, and live log streaming.
- `core/schedule_helper.py`: Windows Task Scheduler registration (`schtasks`) and macOS/Linux `crontab` generator.
- `templates/`: Reusable `task_template.py` and independent read-only `verify_template.py`.
- `examples/demo_project/`: End-to-end UTF-8 runnable example.
- `skills/rawu-py-pyramid/SKILL.md`: Portable AI coding agent skill.
- `docs/SOP_ZH_TW.md` & `docs/poster_zh_tw.png`: Complete Traditional Chinese SOP and architecture poster.
- `tests/test_pyramid.py` & `.github/workflows/ci.yml`: Automated cross-platform CI test suite.
