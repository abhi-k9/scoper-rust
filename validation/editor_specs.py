"""Run both complete standalone spec suites against the independently installed runtime."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from portable import windows_short_path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
for name in ("runtime", "reference", "plenary", "cli", "library"):
    parser.add_argument(name, type=lambda p: Path(p).resolve())
args = parser.parse_args()
failures = []
for mode in ("legacy", "rust"):
    with TemporaryDirectory(prefix="scoper specs ") as temp:
        stage = Path(temp).resolve()
        shutil.copytree(args.runtime, stage / "plugin")
        plugin = stage / "plugin"
        shutil.copytree(args.reference / "scoper.nvim/tests", plugin / "tests")
        if mode == "rust":
            patch = HERE / "native-specs.patch"
            subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn", patch],
                           cwd=plugin, check=True,
                           env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(stage)))
        for spec in sorted((plugin / "tests").glob("*_spec.lua")):
            profile = stage / spec.stem
            env = dict(os.environ, SCOPER_STATE_DIR=str(profile / "portable"))
            if os.name == "nt" and mode == "rust" and spec.stem == "short_paths_spec":
                root = profile / "long directory unicode é"
                (root / "src").mkdir(parents=True)
                short = windows_short_path(root)
                assert short.name != root.name and short.samefile(root), (root, short)
                env.update(SCOPER_TEST_LONG=str(root), SCOPER_TEST_SHORT=str(short))
            for key in ("data", "cache", "state", "config"):
                env["XDG_" + key.upper() + "_HOME"] = str(profile / key)
            run = subprocess.run(["nvim", "--headless", "--noplugin", "-u", "NONE", "-i", "NONE",
                                  "-l", HERE / "editor_spec.lua", plugin, args.plenary, mode,
                                  args.cli, args.library, spec], cwd=plugin, env=env, timeout=90)
            if run.returncode:
                failures.append((mode, spec.name, run.returncode))
if failures:
    raise SystemExit(f"Failed editor suites: {failures}")
