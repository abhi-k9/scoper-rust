"""Measure first eligible terminal rows and exercise real Telescope retyping/cancellation on Unix."""
import argparse
import codecs
import fcntl
import json
import math
import os
from pathlib import Path
import pty
import re
import select
import struct
import subprocess
from tempfile import TemporaryDirectory
import termios
import time

import pyte


def sample(root, profile, mode, paths):
    env = dict(os.environ, TERM="xterm-256color", NVIM_APPNAME="nvim", SCOPER_TUI_MODE=mode,
               SCOPER_STATE_DIR=str(profile / "portable"),
               SCOPER_TUI_PENDING=str(profile / "pending"), SCOPER_TUI_RELEASE=str(profile / "release"))
    for key in ("SCOPER_LEGACY_DIR", "RIPGREP_CONFIG_PATH", "NVIM"):
        env.pop(key, None)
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

        observations = {}

        def until(condition, description, reject=()):
            start = time.perf_counter()
            while time.perf_counter() - start < 8:
                displayed = frame()
                if "Press ENTER or type command" in displayed:
                    raise RuntimeError(f"{description}: {displayed.rstrip()}")
                assert not any(row in displayed for row in ("forbidden-unit-", *reject)), displayed
                if condition(displayed):
                    return (time.perf_counter() - start) * 1000
            raise TimeoutError(description + "\n" + displayed)

        def visible(name):
            return lambda text: name in text

        try:
            ready = "Scoper terminal fixture ready"
            until(visible(ready), "startup")
            def closed(text):
                return " Results " not in text and "-unit-" not in text and ready in text

            def eligible(text, labels):
                for label, number in re.findall(r"(alpha|beta)-unit-(\d+)\.c", text):
                    assert 0 <= int(number) < 1024
                    assert int(number) % 4 == (1 if label == "alpha" else 0)
                    if label in labels:
                        return True
                return False

            os.write(master, b"F")
            observations["find_first_row_ms"] = until(lambda text: eligible(text, ("alpha", "beta")), "find row")
            os.write(master, b"\x03")
            until(closed, "cancel find")
            os.write(master, b"G")
            observations["grep_first_row_ms"] = until(lambda text: eligible(text, ("alpha",)), "grep row", ("beta-unit-",))
            # One word deletion followed by a rapid burst (5 ms per key).
            os.write(master, b"\x17")
            for key in b"SecondNeedle":
                os.write(master, bytes([key]))
                time.sleep(0.005)
            until(lambda text: eligible(text, ("beta",)) and "alpha-unit-" not in text, "retyped grep")
            os.write(master, b"\x03")
            until(closed, "cancel retyped grep")
            # Hold the second query's real rg process before it can emit anything.
            os.write(master, b"C")
            until(lambda text: (profile / "pending").exists(), "pending rg")
            os.write(master, b"\x03")
            until(closed, "cancel pending grep")
            os.write(master, b"G")
            (profile / "release").touch()
            until(lambda text: eligible(text, ("alpha",)), "reopen grep", ("beta-unit-",))
            until_time = time.perf_counter() + 0.15
            while time.perf_counter() < until_time:
                text = frame()
                assert "beta-unit-" not in text and "forbidden-unit-" not in text, text
            return observations, None
        except (AssertionError, TimeoutError, RuntimeError) as error:
            return observations, str(error)
        finally:
            if profile.exists():
                (profile / "release").touch()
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
        wrapper = base / "delayed-rg"
        wrapper.write_text('#!/bin/sh\n: > "$SCOPER_TUI_PENDING"\n'
                           'while [ ! -f "$SCOPER_TUI_RELEASE" ]; do sleep 0.01; done\nexec rg "$@"\n')
        wrapper.chmod(0o755)
        args["delayed_rg"] = wrapper
        samples = {"legacy": [], "rust": []}
        failures = []
        for i in range(pairs):
            for mode in (("rust", "legacy") if i % 2 else ("legacy", "rust")):
                timings, error = sample(root, base / f"{mode}-{i}", mode, args)
                samples[mode].append(timings)
                if error is not None:
                    failures.append(dict(pair=i + 1, mode=mode, error=error))
        p95 = {mode: {key: sorted(r[key] for r in rows)[math.ceil(0.95 * pairs) - 1]
                      for key in ("find_first_row_ms", "grep_first_row_ms") if all(key in r for r in rows)}
               for mode, rows in samples.items()}
        print(json.dumps({"pairs": pairs, "p95_ms": p95, "samples": samples, "failures": failures}, indent=2))
        raise SystemExit(bool(failures))
