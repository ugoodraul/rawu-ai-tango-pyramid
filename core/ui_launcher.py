# -*- coding: utf-8 -*-
"""RaWu Py Pyramid — Zero-Dependency Tkinter GUI Launcher (v1.0.0)

Copyright (c) 2026 RaWu (https://ugoodraul.com)
License: MIT

Launched automatically when double-clicking `run_<job>.bat` (Windows) or `./run_<job>.sh` (Unix).
Uses `shlex.split` for safe argument parsing (handles paths containing spaces).
"""
import argparse
import json
import os
import platform
import shlex
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext

CORE_DIR = Path(__file__).resolve().parent
GATEKEEPER = CORE_DIR / "gatekeeper.py"


def parse_extra_args(raw: str) -> list[str]:
    if not raw.strip():
        return []
    is_win = platform.system() == "Windows"
    tokens = shlex.split(raw.strip(), posix=not is_win)
    if is_win:
        tokens = [
            t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in ('"', "'") else t
            for t in tokens
        ]
    return tokens


class PyramidRunnerGUI:
    def __init__(self, root: tk.Tk, meta: dict):
        self.root = root
        self.meta = meta
        self.proc = None

        root.title(f"RaWu Py Pyramid | {meta['job']} ({meta['level']})")
        root.geometry("780x560")
        root.configure(bg="#1a1714")

        top = tk.Frame(root, bg="#211d19", pady=12, padx=16)
        top.pack(fill="x")
        lvl_col = {"L1": "#7d786e", "L2": "#a8825a", "L3": "#d98448"}.get(meta["level"], "#a8825a")
        tk.Label(top, text=f" {meta['level']} ", bg=lvl_col, fg="#1a1714", font=("Segoe UI", 11, "bold")).pack(side="left")
        tk.Label(top, text=f"  {meta['job']}  |  {meta['script']}", bg="#211d19", fg="#faf9f6",
                 font=("Segoe UI", 12, "bold")).pack(side="left")

        src = tk.LabelFrame(root, text=" Step 1: Select Input Source (File / Folder / Auto-Pick) ",
                            bg="#1a1714", fg="#d9c39a", font=("Segoe UI", 10, "bold"), padx=12, pady=10)
        src.pack(fill="x", padx=16, pady=(14, 8))

        self.input_var = tk.StringVar()
        row1 = tk.Frame(src, bg="#1a1714")
        row1.pack(fill="x")
        tk.Entry(row1, textvariable=self.input_var, bg="#2c2721", fg="#faf9f6", insertbackground="#faf9f6",
                 font=("Consolas", 10), relief="flat").pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(row1, text="File...", command=self.pick_file, bg="#363029", fg="#faf9f6",
                  relief="flat", padx=10, pady=4, cursor="hand2").pack(side="left", padx=(8, 4))
        tk.Button(row1, text="Folder...", command=self.pick_dir, bg="#363029", fg="#faf9f6",
                  relief="flat", padx=10, pady=4, cursor="hand2").pack(side="left")

        row2 = tk.Frame(src, bg="#1a1714")
        row2.pack(fill="x", pady=(8, 0))
        self.auto_pick_var = tk.BooleanVar(value=False)
        tk.Checkbutton(row2, text="Auto-pick source (--auto-pick)",
                       variable=self.auto_pick_var, bg="#1a1714", fg="#e8e2d6",
                       selectcolor="#2c2721", activebackground="#1a1714", activeforeground="#faf9f6",
                       font=("Segoe UI", 9)).pack(side="left")

        tk.Label(row2, text="   Extra args:", bg="#1a1714", fg="#a8825a", font=("Segoe UI", 9)).pack(side="left")
        self.extra_var = tk.StringVar(value="")
        tk.Entry(row2, textvariable=self.extra_var, width=26, bg="#2c2721", fg="#faf9f6",
                 insertbackground="#faf9f6", font=("Consolas", 9), relief="flat").pack(side="left", ipady=3, padx=(6, 0))

        btns = tk.Frame(root, bg="#1a1714", pady=6)
        btns.pack(fill="x", padx=16)
        self.btn_dry = tk.Button(btns, text="Dry-Run (Preview Only)", command=lambda: self.start_run(False),
                                 bg="#363029", fg="#d9c39a", font=("Segoe UI", 10, "bold"),
                                 relief="flat", padx=16, pady=8, cursor="hand2")
        self.btn_dry.pack(side="left", padx=(0, 10))

        self.btn_apply = tk.Button(btns, text="Verify Gate & Apply", command=lambda: self.start_run(True),
                                   bg="#a8825a", fg="#1a1714", font=("Segoe UI", 10, "bold"),
                                   relief="flat", padx=16, pady=8, cursor="hand2")
        self.btn_apply.pack(side="left")

        self.status_lbl = tk.Label(btns, text="Idle (0 AI Token)", bg="#1a1714", fg="#7d786e", font=("Segoe UI", 9))
        self.status_lbl.pack(side="right")

        log_frame = tk.LabelFrame(root, text=" Live Output ", bg="#1a1714", fg="#d9c39a",
                                  font=("Segoe UI", 10, "bold"), padx=8, pady=6)
        log_frame.pack(fill="both", expand=True, padx=16, pady=(6, 14))
        self.log = scrolledtext.ScrolledText(log_frame, bg="#14110f", fg="#e8e2d6", font=("Consolas", 10),
                                             relief="flat", state="disabled")
        self.log.pack(fill="both", expand=True)

        self.append(f"Project: {meta['project']}\nScript : {meta['script']} ({meta['level']})\nReady.\n")

    def pick_file(self):
        p = filedialog.askopenfilename(initialdir=self.meta["project"])
        if p:
            self.input_var.set(p)
            self.auto_pick_var.set(False)

    def pick_dir(self):
        p = filedialog.askdirectory(initialdir=self.meta["project"])
        if p:
            self.input_var.set(p)
            self.auto_pick_var.set(False)

    def append(self, text: str):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_run(self, apply_mode: bool):
        if self.proc is not None:
            messagebox.showinfo("Busy", "A task is currently running.")
            return
        self.btn_dry.configure(state="disabled")
        self.btn_apply.configure(state="disabled")
        self.status_lbl.configure(text="Running...", fg="#d98448")
        threading.Thread(target=self._worker, args=(apply_mode,), daemon=True).start()

    def _run_cmd(self, cmd: list[str]) -> int:
        env = dict(os.environ, PYTHONUTF8="1")
        self.root.after(0, self.append, f"\n$ {' '.join(cmd)}\n")
        self.proc = subprocess.Popen(
            cmd, cwd=self.meta["project"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        for line in self.proc.stdout:
            self.root.after(0, self.append, line)
        rc = self.proc.wait()
        self.proc = None
        return rc

    def _worker(self, apply_mode: bool):
        try:
            if apply_mode:
                chk_cmd = [
                    sys.executable, str(GATEKEEPER), "check",
                    "--project", self.meta["project"],
                    "--name", self.meta["job"],
                    "--level", self.meta["level"],
                    "--files", *self.meta["lock_files"],
                ]
                if self._run_cmd(chk_cmd) != 0:
                    self.root.after(0, self.status_lbl.configure, {"text": "BLOCKED by Gatekeeper", "fg": "#e05a47"})
                    return

            cmd = [sys.executable, self.meta["script"]]
            if self.auto_pick_var.get():
                cmd.append("--auto-pick")
            elif self.input_var.get().strip():
                cmd.extend(["--input", self.input_var.get().strip()])
            try:
                cmd.extend(parse_extra_args(self.extra_var.get()))
            except ValueError as e:
                self.root.after(0, self.append, f"ERROR parsing extra args: {e}\n")
                return
            if apply_mode:
                cmd.append("--apply")

            rc = self._run_cmd(cmd)
            if rc == 0:
                self.root.after(0, self.status_lbl.configure, {"text": "Completed (PASS)", "fg": "#4a9e6c"})
            else:
                self.root.after(0, self.status_lbl.configure, {"text": f"Failed (exit {rc})", "fg": "#e05a47"})
        finally:
            self.root.after(0, self.btn_dry.configure, {"state": "normal"})
            self.root.after(0, self.btn_apply.configure, {"state": "normal"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True, help="Path to verify/<job>_runner.json")
    a = ap.parse_args()
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8"))
    root = tk.Tk()
    PyramidRunnerGUI(root, meta)
    root.mainloop()


if __name__ == "__main__":
    main()
