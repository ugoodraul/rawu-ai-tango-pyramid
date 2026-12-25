# -*- coding: utf-8 -*-
"""Comprehensive unit & end-to-end tests for RaWu Py Pyramid (cross-platform CI ready)."""
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from core import gatekeeper, ui_launcher  # noqa: E402


class TestRaWuPyPyramid(unittest.TestCase):
    def test_ast_classifier_ignores_comments_and_catches_rmtree(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            # Comment mentioning password/payuni must NOT trigger L3!
            s_clean = p / "clean_read.py"
            s_clean.write_text("# Note: do not put password or payuni here\nprint('hello')\n", encoding="utf-8")
            lvl, _ = gatekeeper.auto_classify(p, s_clean)
            self.assertEqual(lvl, "L1")

            # Real destructive AST call shutil.rmtree MUST trigger L3!
            s_del = p / "cleanup.py"
            s_del.write_text("import shutil\nshutil.rmtree('/tmp/foo')\n", encoding="utf-8")
            lvl, reasons = gatekeeper.auto_classify(p, s_del)
            self.assertEqual(lvl, "L3")
            self.assertTrue(any("rmtree" in r for r in reasons))

            # Batch --apply script MUST trigger L2!
            s_l2 = p / "batch.py"
            s_l2.write_text("import argparse\nap = argparse.ArgumentParser()\nap.add_argument('--apply')\n", encoding="utf-8")
            lvl, _ = gatekeeper.auto_classify(p, s_l2)
            self.assertEqual(lvl, "L2")

    def test_shlex_extra_args_with_spaces(self):
        args = ui_launcher.parse_extra_args('--limit 5 --tag "hello world"')
        self.assertEqual(args, ["--limit", "5", "--tag", "hello world"])

    def test_dual_source_guard_blocks_same_model_and_missing_mark(self):
        """雙源檢查：同源必擋、無標記必擋、異源必放行。"""
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            steps = proj / "scripts" / "steps"
            steps.mkdir(parents=True)
            exec_py = steps / "job.py"
            exec_py.write_text("# GENERATED-BY: deepseek\nprint('x')\n", encoding="utf-8")
            verify_py = steps / "verify_job.py"

            # 1) 同源（deepseek 驗 deepseek）→ 必須擋
            verify_py.write_text("# GENERATED-BY: deepseek\nprint('x')\n", encoding="utf-8")
            ok, msg = gatekeeper.check_dual_source(proj, exec_py, verify_py, exec_source="deepseek")
            self.assertFalse(ok, msg)
            self.assertIn("同源", msg)

            # 2) 缺少來源標記 → 必須擋
            verify_py.write_text("print('x')\n", encoding="utf-8")
            ok, msg = gatekeeper.check_dual_source(proj, exec_py, verify_py, exec_source="deepseek")
            self.assertFalse(ok, msg)
            self.assertIn("GENERATED-BY", msg)

            # 3) 異源（gemini 驗 deepseek）→ 必須放行
            verify_py.write_text("# GENERATED-BY: gemini-api\nprint('x')\n", encoding="utf-8")
            ok, msg = gatekeeper.check_dual_source(proj, exec_py, verify_py, exec_source="deepseek")
            self.assertTrue(ok, msg)

    def test_full_end_to_end_lifecycle_seal_run_tamper_and_bypass(self):
        gk = REPO_ROOT / "core" / "gatekeeper.py"
        demo_src = REPO_ROOT / "examples" / "demo_project"

        with tempfile.TemporaryDirectory() as td:
            proj = Path(td) / "demo_project"
            shutil.copytree(demo_src, proj)

            task_py = proj / "scripts" / "steps" / "demo_process.py"
            verify_py = proj / "scripts" / "steps" / "verify_demo_process.py"
            sample = proj / "data" / "sample_utf8_測試.txt"

            # 1. Before-Fail: verifier MUST catch missing output
            r_bf = subprocess.run(
                [sys.executable, str(verify_py), "--job", "demo_process", "--target", str(proj / "nope.json")],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_bf.returncode, 0)

            # 2. Sealing with FAIL receipt MUST be blocked
            r_bad_seal = subprocess.run(
                [sys.executable, str(gk), "auto-seal", "--project", str(proj), "--script", "scripts/steps/demo_process.py"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_bad_seal.returncode, 0)

            # 3. Apply on UTF-8 sample -> After-Pass
            r_app = subprocess.run(
                [sys.executable, str(task_py), "--input", str(sample), "--apply"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_app.returncode, 0, r_app.stderr)
            out_files = list((proj / "artifacts" / "demo_process").rglob("*_output.json"))
            self.assertEqual(len(out_files), 1)

            r_af = subprocess.run(
                [sys.executable, str(verify_py), "--job", "demo_process", "--target", str(out_files[0])],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_af.returncode, 0, r_af.stderr)

            # 3.5 產生黃金驗收單（auto-seal 的必要輸入）
            golden = proj / "verify" / "golden" / "demo_process_verify.json"
            golden.parent.mkdir(parents=True, exist_ok=True)
            golden.write_text(
                json.dumps(
                    {
                        "job": "demo_process",
                        "pass": True,
                        "checks": [{"name": "after_apply_pass", "pass": True, "detail": "UTF-8 樣本套用後驗證通過"}],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            # 4. auto-seal -> generates both .bat and .sh runners + ledger.json
            r_seal = subprocess.run(
                [sys.executable, str(gk), "auto-seal", "--project", str(proj), "--script", "scripts/steps/demo_process.py"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_seal.returncode, 0, r_seal.stdout + r_seal.stderr)
            self.assertTrue((proj / "run_demo_process.bat").is_file())
            self.assertTrue((proj / "run_demo_process.sh").is_file())
            self.assertTrue((proj / "verify" / "ledger.json").is_file())

            # 5. Execute generated OS runner in CLI mode
            if platform.system() == "Windows":
                r_run = subprocess.run(
                    ["cmd", "/c", str(proj / "run_demo_process.bat"), "--input", str(sample), "--apply"],
                    cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
            else:
                r_run = subprocess.run(
                    ["bash", str(proj / "run_demo_process.sh"), "--input", str(sample), "--apply"],
                    cwd=proj, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
            self.assertEqual(r_run.returncode, 0, r_run.stdout + r_run.stderr)

            # 6. Tamper 1 byte -> check MUST BLOCK
            task_py.write_text(task_py.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
            r_tamp = subprocess.run(
                [sys.executable, str(gk), "check", "--project", str(proj), "--name", "demo_process",
                 "--level", "L2", "--files", "scripts/steps/demo_process.py"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_tamp.returncode, 0)
            self.assertIn("Hash 已變動", r_tamp.stdout + r_tamp.stderr)

            # 7. L3 escalation without review evidence MUST BLOCK
            r_l3 = subprocess.run(
                [sys.executable, str(gk), "auto-seal", "--project", str(proj),
                 "--script", "scripts/steps/demo_process.py", "--min-level", "L3"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertNotEqual(r_l3.returncode, 0)

            # 8. Bypass logs audit trail
            r_bp = subprocess.run(
                [sys.executable, str(gk), "bypass", "--project", str(proj),
                 "--name", "demo_process", "--reason", "Emergency hotfix test"],
                cwd=proj, capture_output=True, text=True, encoding="utf-8",
            )
            self.assertEqual(r_bp.returncode, 0)
            log_lines = (proj / "verify" / "bypass_log.jsonl").read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(log_lines), 1)
            self.assertEqual(json.loads(log_lines[0])["name"], "demo_process")


if __name__ == "__main__":
    unittest.main()
