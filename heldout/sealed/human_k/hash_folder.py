"""Deterministic SHA-256 of the sealed folder, and its per-file manifest.

    python hash_folder.py [FOLDER]            # prints the tar SHA-256 of FOLDER (default: here)
    python hash_folder.py --manifest          # rewrites MANIFEST.sha256 (all files but itself)

The tar is built in memory with Python's tarfile (USTAR format):
- members are the folder's files, named "<folder name>/<relative path>", in
  sorted order;
- every member has mtime 0, mode 0644, uid/gid 0 and empty user/group names;
- __pycache__ and .pytest_cache are skipped.

The same file contents always give the same hash, wherever the folder lives.
"""
import hashlib
import io
import sys
import tarfile
from pathlib import Path

SKIP = {"__pycache__", ".pytest_cache"}


def files(root: Path) -> list:
    return sorted((p for p in root.rglob("*") if p.is_file() and not SKIP & set(p.parts)),
                  key=lambda p: p.relative_to(root).as_posix())


def tar_sha256(root: Path) -> str:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for p in files(root):
            data = p.read_bytes()
            info = tarfile.TarInfo(name=f"{root.name}/{p.relative_to(root).as_posix()}")
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    return hashlib.sha256(buf.getvalue()).hexdigest()


def write_manifest(root: Path) -> None:
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}"
             for p in files(root) if p.name != "MANIFEST.sha256"]
    (root / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parent
    if "--manifest" in sys.argv:
        write_manifest(root)
    print(tar_sha256(root))
