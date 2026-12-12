"""Seed, acknowledge, and independently verify Scoper writes on a caller-selected volume."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("cli", type=Path)
parser.add_argument("volume", type=Path)
parser.add_argument("case", choices=["state", "recovery", "database"])
parser.add_argument("phase", choices=["seed", "ack", "verify"])
parser.add_argument("receipt", type=Path, help="JSON kept outside the tested volume")
args = parser.parse_args()
base = args.volume.resolve() / args.case
project = base / "- project $ ü"
env = dict(os.environ, SCOPER_STATE_DIR=str(base / "state"), SCOPER_CACHE_DIR=str(base / "cache"))
env.pop("SCOPER_LEGACY_DIR", None)
cli = args.cli.resolve()
broken = b"[null, false]\n"
source = project / "build with spaces" / "compile_commands.json"
rows = [dict(directory=str(project), file=file, arguments=["cc", "-c", file])
        for file in ("keep/first ü.c", "omit.c", "keep/first ü.c")]


def request(op, data=None, version=None, *, allow_conflict=False):
    req = dict(protocol=1, op=op, project_root=str(project), input=data or {})
    if version is not None:
        req["if_version"] = version
    proc = subprocess.run([cli, "api", "--protocol", "1"], env=env, input=json.dumps(req),
                          capture_output=True, text=True, timeout=150 if op == "database.prepare" else 30)
    reply = json.loads(proc.stdout)
    if allow_conflict and proc.returncode == 3 and reply["error"]["code"] in ("state_conflict", "state_busy"):
        return None
    assert proc.returncode == 0 and reply["ok"], (req["op"], reply, proc.stderr)
    return reply["result"]


if args.phase == "seed":
    project.mkdir(parents=True)
    result = request("scope.create", {"name": "before"})
    # Exercise shared lock exclusion with independent processes using one version.
    with ThreadPoolExecutor(max_workers=6) as pool:
        replies = list(pool.map(lambda n: request("scope.create", {"name": f"writer-{n}"},
                            result["version"], allow_conflict=True), range(6)))
    winners = [r for r in replies if r is not None]
    assert len(winners) == 1 and request("state.read")["version"] == winners[0]["version"], replies
    if args.case == "recovery":
        Path(request("state.read")["path"]).write_bytes(broken)
    elif args.case == "database":
        source.parent.mkdir()
        source.write_bytes(json.dumps(rows).encode())
        request("database.select", {"path": str(source)})
elif args.phase == "ack":
    if args.case == "state":
        receipt = request("scope.create", {"name": "acknowledged"})
        assert receipt["persisted"] and receipt["state"]["active"] == "acknowledged"
    elif args.case == "recovery":
        receipt = request("state.recover", version=request("state.recovery-plan")["version"])
        assert receipt["exists"] and receipt["backup"]
    else:
        receipt = request("database.prepare", {"mode": "filtered", "snapshot": {"enabled": True,
                          "definition": {"include": ["keep"], "exclude": []}}})
        assert receipt["kind"] == "filtered" and (receipt["total"], receipt["kept"]) == (3, 2)
    args.receipt.write_text(json.dumps(receipt))
else:
    receipt = json.loads(args.receipt.read_text())
    if args.case in ("state", "recovery"):
        result = request("state.read")
        assert result["exists"] and result["state"] == receipt["state"] and result["version"] == receipt["version"], result
        if args.case == "recovery":
            assert Path(receipt["backup"]).read_bytes() == broken
        assert request("scope.create", {"name": "after-reopen"}, receipt["version"])["persisted"]
    else:
        assert source.read_bytes() == json.dumps(rows).encode()
        data = (Path(receipt["directory"]) / "compile_commands.json").read_bytes()
        assert hashlib.sha256(data).hexdigest() == receipt["digest"]
        assert json.loads(data) == [rows[0], rows[2]]
    print(f"{args.case}: acknowledged reply verified on {args.volume}")
