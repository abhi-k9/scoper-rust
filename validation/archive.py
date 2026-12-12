"""Verify the archive, unpack it and run the CLI contract from that installation."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

folder = Path(sys.argv[1])
[checksum] = folder.glob("*.sha256")
expected, name = checksum.read_text().split()
archive = folder/name
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
with TemporaryDirectory(prefix="scoper offline install ") as temp:
    shutil.unpack_archive(archive,temp)
    [install] = Path(temp).iterdir()
    assert len(list((install/"completions").iterdir())) == 4
    assert (install/"third-party/packages.json").is_file()
    binary = install/("scoper.exe" if os.name=="nt" else "scoper")
    if len(sys.argv) == 3:
        host = Path(sys.argv[2]).resolve()
        manifest = json.loads((install / "native.json").read_text())
        library = install / manifest["library"]
        assert manifest["cli"] == binary.name
        for artifact in (binary, library):
            assert hashlib.sha256(artifact.read_bytes()).hexdigest() == manifest["sha256"][artifact.name]
        assert (install / "neovim.md").is_file()
        project = Path(temp) / "editor install"
        project.mkdir()
        plugin = project / "scoper.nvim"
        subprocess.run([sys.executable, install / "editor/install.py", plugin,
                        "--source", host], check=True)
        fixture = host / "scoper.nvim/tests/fixtures/portable_backend.lua"
        for mode in ("legacy", "rust", "missing-cli", "missing-library", "incompatible", "incompatible-abi"):
            # Neovim 0.13 starts its autoread logger before the fixture can
            # redirect stdpath("state"). Keep that startup write disposable.
            env = dict(os.environ, XDG_STATE_HOME=str(project / "state" / mode))
            subprocess.run(["nvim", "--headless", "--clean", "-i", "NONE", "-l",
                            fixture, mode, binary, library],
                           cwd=project, env=env, check=True, timeout=60)
    subprocess.run([sys.executable,Path(__file__).with_name("cli.py"),binary],check=True)
