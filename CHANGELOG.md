# Changelog

All notable changes to **RaWu Py Pyramid** will be documented in this file.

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
