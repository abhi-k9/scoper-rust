"""Measure first eligible terminal rows and exercise real Telescope retyping/cancellation."""
import argparse
import codecs
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
from tempfile import TemporaryDirectory
import sys
import time

import pyte


@contextmanager
def terminal(argv, cwd, env):
    if os.name == "nt":
        from winpty import Backend, PtyProcess
        editor = PtyProcess.spawn(argv, cwd=str(cwd), env=env, dimensions=(40, 120),
                                  backend=str(Backend.ConPTY))
        try:
            yield editor.fileobj, editor.read, editor.write
        finally:
            editor.close(force=True)
        return

    import fcntl
    import pty
    import struct
    import termios
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
        editor = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave, env=env, cwd=cwd)
    finally:
        os.close(slave)
    decoder = codecs.getincrementaldecoder("utf-8")("replace")

    def read(size):
        data = os.read(master, size)
        if not data:
            raise EOFError("terminal closed")
        return decoder.decode(data)

    try:
        yield master, read, lambda keys: os.write(master, keys.encode("ascii"))
    finally:
        editor.terminate()
        try:
            editor.wait(timeout=2)
        except subprocess.TimeoutExpired:
            editor.kill()
            editor.wait()
        os.close(master)


def sample(root, profile, mode, paths):
    env = dict(os.environ, TERM="xterm-256color", NVIM_APPNAME="nvim", SCOPER_TUI_MODE=mode,
               SCOPER_STATE_DIR=str(profile / "portable"),
               SCOPER_TUI_PENDING=str(profile / "pending"), SCOPER_TUI_RELEASE=str(profile / "release"))
    for key in ("SCOPER_LEGACY_DIR", "RIPGREP_CONFIG_PATH", "NVIM"):
        env.pop(key, None)
    env.update({"SCOPER_TUI_" + key.upper(): str(value) for key, value in paths.items()})
    env.update({"XDG_" + key.upper() + "_HOME": str(profile / key)
                for key in ("cache", "config", "state", "data")})
    argv = ["nvim", "--noplugin", "-i", "NONE", "-u", str(Path(__file__).with_suffix(".lua").resolve())]
    screen = pyte.Screen(120, 40)
    stream = pyte.Stream(screen)
    with terminal(argv, root, env) as (descriptor, read, send):
        # Neovim hides the cursor while painting. A PTY read can end halfway
        # through a filename or contain several redraws. Inspect each complete
        # screen, never digits assembled from two different rows.
        def redraws():
            while True:
                if not select.select([descriptor], [], [], 0.02)[0]:
                    yield None
                    continue
                for part in re.split(r"(?<=\x1b\[\?25h)", read(65536)):
                    if part:
                        stream.feed(part)
                        if not screen.cursor.hidden:
                            yield "\n".join(screen.display)

        updates = redraws()
        visible = ""

        def frame():
            nonlocal visible
            update = next(updates)
            if update is not None:
                visible = update
            return visible

        observations = {}

        def until(condition, description, reject=(), key=None):
            start = time.perf_counter()
            if key is not None:
                send(key)
            while time.perf_counter() - start < 8:
                displayed = frame()
                if "Press ENTER or type command" in displayed:
                    raise RuntimeError(f"{description}: {displayed.rstrip()}")
                assert not any(row in displayed for row in ("forbidden-unit-", *reject)), displayed
                try:
                    matched = condition(displayed)
                except AssertionError as error:
                    raise AssertionError(f"{description}: {error}\n{displayed}") from error
                if matched:
                    return (time.perf_counter() - start) * 1000
            raise TimeoutError(description + "\n" + displayed)

        try:
            ready = "Scoper terminal fixture ready"
            until(lambda text: ready in text, "startup")
            def closed(text):
                return " Results " not in text and "-unit-" not in text and ready in text

            def eligible(text, labels):
                for label, number in re.findall(r"(alpha|beta)-unit-(\d+)\.c", text):
                    assert 0 <= int(number) < 1024, f"out-of-range {label} row {number}"
                    assert int(number) % 4 == (1 if label == "alpha" else 0), f"invalid {label} row {number}"
                    if label in labels:
                        return True
                return False

            def cancel(description):
                # Telescope's normal-mode Escape closes the picker. Let the
                # first Escape finish leaving insert mode before the second.
                send("\x1b")
                until(lambda text: "-- INSERT --" not in text, description + " normal mode")
                send("\x1b")
                until(closed, description)

            observations["find_first_row_ms"] = until(
                lambda text: eligible(text, ("alpha", "beta")), "find row", key="F")
            cancel("cancel find")
            observations["grep_first_row_ms"] = until(
                lambda text: eligible(text, ("alpha",)), "grep row", ("beta-unit-",), key="G")
            # One word deletion followed by a rapid burst (5 ms per key).
            send("\x17")
            for key in "SecondNeedle":
                send(key)
                time.sleep(0.005)
            until(lambda text: "> SecondNeedle" in text and eligible(text, ("beta",))
                  and "alpha-unit-" not in text, "retyped grep")
            cancel("cancel retyped grep")
            # Cancel with a real, eligible rg row waiting at the output boundary.
            send("C")
            until(lambda text: (profile / "pending").exists(), "pending rg")
            cancel("cancel pending grep")
            send("G")
            title = "Live Grep" if mode == "telescope" else "Grep [default]"
            until(lambda text: title in text and "> FirstNeedle" in text,
                  "reopen prompt", ("beta-unit-",))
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


if __name__ == "__main__" and sys.argv[1:2] == ["--delayed-rg"]:
    with subprocess.Popen([shutil.which("rg"), *sys.argv[2:]], stdout=subprocess.PIPE) as rg:
        with rg.stdout as output:
            buffered = []
            for line in output:
                buffered.append(line)
                if b"beta-unit-" in line:
                    break
            else:
                raise SystemExit("expected an eligible result for the pending query")
            Path(os.environ["SCOPER_TUI_PENDING"]).touch()
            deadline = time.monotonic() + 10
            while not Path(os.environ["SCOPER_TUI_RELEASE"]).exists():
                if time.monotonic() >= deadline:
                    raise SystemExit("release marker timed out")
                time.sleep(0.01)
            sys.stdout.buffer.writelines(buffered)
            shutil.copyfileobj(output, sys.stdout.buffer)
        raise SystemExit(rg.wait())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("runtime", "plenary", "telescope", "cli", "library"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument("--pairs", type=int, default=25)
    parser.add_argument("--telescope-only", action="store_true",
                        help="replay the same inputs using Telescope directly, without loading Scoper")
    args = vars(parser.parse_args())
    telescope_only = args.pop("telescope_only")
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
        args["python"] = sys.executable
        args["delayed_rg"] = Path(__file__).resolve()
        modes = ["telescope"] if telescope_only else ["legacy", "rust"]
        samples = {mode: [] for mode in modes}
        failures = []
        for i in range(pairs):
            for mode in (reversed(modes) if i % 2 else modes):
                timings, error = sample(root, base / f"{mode}-{i}", mode, args)
                samples[mode].append(timings)
                if error is not None:
                    message = "\n".join(line.rstrip() for line in error.splitlines())
                    failures.append(dict(pair=i + 1, mode=mode, error=message))
        p95 = {mode: {key: sorted(r[key] for r in rows)[math.ceil(0.95 * pairs) - 1]
                      for key in ("find_first_row_ms", "grep_first_row_ms") if all(key in r for r in rows)}
               for mode, rows in samples.items()}
        print(json.dumps({"pairs": pairs, "p95_ms": p95, "samples": samples, "failures": failures}, indent=2))
        raise SystemExit(bool(failures))
