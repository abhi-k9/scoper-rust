"""Compare two installed Stage 5 backends with alternating, fresh headless editors."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from baseline import fixture

args = argparse.ArgumentParser()
args.add_argument("host", type=Path)
args.add_argument("cli", type=Path)
args.add_argument("library", type=Path)
args.add_argument("--pairs", default=25, type=int)
args.add_argument("--units", default=256, type=int)
args.add_argument("--picker-deps", nargs=2, type=Path, metavar=("PLENARY", "TELESCOPE"))
opts = args.parse_args()
if opts.units <= 0 or opts.units % 8 or opts.pairs < 1:
    args.error("expected a positive multiple of eight paths and at least one pair")
probe = Path(__file__).with_name("reference.lua").resolve()
results = {"legacy": [], "rust": []}
with TemporaryDirectory(prefix="scoper paired ") as tmp:
    root = Path(tmp).resolve()
    project = root / "C++ project"
    expected = fixture(project, opts.units)
    for i in range(opts.pairs):
        order = ("rust", "legacy") if i % 2 else ("legacy", "rust")
        for backend in order:
            profile = root / f"{backend}-{i}"
            env = dict(os.environ, SCOPER_STATE_DIR=str(profile / "portable"))
            for kind in ("cache", "data", "state", "config"):
                env[f"XDG_{kind.upper()}_HOME"] = str(profile / kind)
            proc = subprocess.run(["nvim", "--headless", "--noplugin", "-i", "NONE",
                                   "-u", "NONE", "-l", probe, opts.host.resolve() / "scoper.nvim",
                                   project, str(opts.units), "solo", backend, opts.cli.resolve(),
                                   opts.library.resolve()], cwd=profile.parent, env=env,
                                  capture_output=True, text=True, timeout=60)
            if proc.returncode:
                raise RuntimeError(proc.stderr)
            data = json.loads(proc.stdout)
            for key in ("output", "warm_output", "worker_output"):
                assert json.loads(Path(data[key]).read_bytes()) == expected
            metrics = data["metrics"]
            if opts.picker_deps:
                picker = subprocess.run(
                    ["nvim", "--headless", "--noplugin", "-i", "NONE", "-u", "NONE", "-l",
                     probe.with_name("picker.lua"), opts.host.resolve() / "scoper.nvim",
                     *(p.resolve() for p in opts.picker_deps), "installed", backend,
                     opts.cli.resolve(), opts.library.resolve(), root / "picker project"],
                    cwd=profile.parent, env=env, capture_output=True, text=True, timeout=60)
                if picker.returncode:
                    raise RuntimeError(picker.stderr)
                metrics.update(json.loads(picker.stdout))
            results[backend].append(metrics)
summary = {k: {m: sorted(row[m] for row in rows)[math.ceil(.95 * len(rows)) - 1]
               for m in rows[0]} for k, rows in results.items()}
print(json.dumps({"paths": opts.units, "pairs": opts.pairs, "p95_ms": summary, "samples": results}, indent=2))
