"""Install the Scoper Neovim runtime in a new directory, without editing the host."""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

UPSTREAM = "https://github.com/abhi-k9/nvim-config.git"
REVISION = "ee283d9090c510f309c640e8ca31c083aad461d7"


def install(destination, source=None):
    destination = destination.absolute()
    if source and destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("choose an installation directory outside the source repository")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"choose a new directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".scoper-install-") as temp:
        staging = Path(temp)
        if source is None:
            source = staging / "source.git"
            subprocess.run(["git", "init", "--quiet", "--bare", source], check=True)
            subprocess.run(["git", "-C", source, "fetch", "--quiet", "--depth=1",
                            UPSTREAM, REVISION], check=True)
        archive = staging / "runtime.zip"
        subprocess.run(["git", "-C", source, "archive", "--format=zip", "-o", archive,
                        f"{REVISION}:scoper.nvim", "README.md", "lua", "plugin"], check=True)
        runtime = staging / "scoper.nvim"
        with ZipFile(archive) as files:
            files.extractall(runtime)
        # The temporary plugin is independent even when installed inside another checkout.
        subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn",
                        Path(__file__).resolve().with_name("runtime.patch")],
                       cwd=runtime, env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(staging)),
                       check=True)
        runtime.rename(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--source", type=Path, help="offline Git checkout containing the pinned commit")
    args = parser.parse_args()
    print(install(args.destination, args.source))
