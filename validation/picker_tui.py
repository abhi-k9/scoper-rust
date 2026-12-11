"""Measure first eligible terminal rows and exercise real Telescope retyping/cancellation on Unix."""
import argparse
import codecs
import fcntl
import json
import math
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
from tempfile import TemporaryDirectory
import termios
import time

import pyte


def sample(root, profile, mode, paths):
    env = dict(os.environ, TERM="xterm-256color", NVIM_APPNAME="nvim", SCOPER_TUI_MODE=mode)
    env.update({"SCOPER_TUI_" + key.upper(): str(value) for key, value in paths.items()})
    env.update({"XDG_" + key.upper() + "_HOME": str(profile / key)
                for key in ("cache", "config", "state", "data")})
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    screen = pyte.Screen(120, 40)
    stream = pyte.Stream(screen)
    decode = codecs.getincrementaldecoder("utf-8")("replace")
    script = Path(__file__).with_suffix(".lua").resolve()
    with subprocess.Popen(["nvim", "--noplugin", "-i", "NONE", "-u", script],
                          stdin=slave, stdout=slave, stderr=slave, env=env, cwd=root) as editor:
        os.close(slave)
        def frame():
            if select.select([master], [], [], 0.02)[0]:
                data = os.read(master, 65536)
                if not data:
                    raise EOFError("terminal closed")
                stream.feed(decode.decode(data))
            return "\n".join(screen.display)

        def until(condition, description):
            start = time.perf_counter()
            while time.perf_counter() - start < 8:
                displayed = frame()
                assert "forbidden-unit-" not in displayed, displayed
                if condition(displayed):
                    return (time.perf_counter() - start) * 1000
            raise TimeoutError(description + "\n" + displayed)

        def visible(name):
            return lambda text: name in text

        try:
            ready = "Scoper terminal fixture ready"
            until(visible(ready), "startup")
            os.write(master, b"F")
            find = until(visible("-unit-"), "find row")
            os.write(master, b"\x03")
            until(lambda text: "-unit-" not in text and ready in text, "cancel find")
            os.write(master, b"G")
            grep = until(visible("alpha-unit-"), "grep row")
            os.write(master, b"\x15SecondNeedle")
            until(lambda text: "beta-unit-" in text and "alpha-unit-" not in text, "retyped grep")
            # Cancel during another query and immediately open an independent picker.
            os.write(master, b"\x15FirstNeedle\x03")
            until(lambda text: "-unit-" not in text and ready in text, "cancel retyped grep")
            os.write(master, b"G")
            until(lambda text: "alpha-unit-" in text and "beta-unit-" not in text, "reopen grep")
            until_time = time.perf_counter() + 0.15
            while time.perf_counter() < until_time:
                text = frame()
                assert "beta-unit-" not in text and "forbidden-unit-" not in text, text
            return {"find_first_row_ms": find, "grep_first_row_ms": grep}
        finally:
            editor.terminate()
            try:
                editor.wait(timeout=2)
            except subprocess.TimeoutExpired:
                editor.kill()
            os.close(master)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("runtime", "plenary", "telescope", "cli", "library"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument("--pairs", type=int, default=25)
    args = vars(parser.parse_args())
    pairs = args.pop("pairs")
    if pairs < 1:
        parser.error("expected at least one pair")
    with TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        root = base / "project"
        (root / "src/excluded").mkdir(parents=True)
        for i in range(1024):
            label, token = ("alpha", "FirstNeedle") if i % 2 else ("beta", "SecondNeedle")
            parent = root / "src"
            if i % 4 >= 2:
                parent = parent / "excluded"
                label = "forbidden"
            (parent / f"{label}-unit-{i}.c").write_text(token)
        samples = {"legacy": [], "rust": []}
        for i in range(pairs):
            for mode in (("rust", "legacy") if i % 2 else ("legacy", "rust")):
                samples[mode].append(sample(root, base / f"{mode}-{i}", mode, args))
        p95 = {mode: {key: sorted(r[key] for r in rows)[math.ceil(0.95 * pairs) - 1]
                      for key in rows[0]} for mode, rows in samples.items()}
        print(json.dumps({"pairs": pairs, "p95_ms": p95, "samples": samples}, indent=2))
