"""FAKE deterministic-tar hasher (test fixture).

python hash_folder.py [FOLDER] prints the SHA-256 of a tar of FOLDER (default: this file's folder):
members sorted by path, named <folder name>/<path>, with fixed metadata; __pycache__ is skipped."""
import hashlib
import io
import sys
import tarfile
from pathlib import Path


def folder_tar_sha256(folder) -> str:
    folder = Path(folder).resolve()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for p in sorted(folder.rglob("*")):
            relp = p.relative_to(folder)
            if not p.is_file() or "__pycache__" in relp.parts or p.suffix == ".pyc":
                continue
            data = p.read_bytes()
            ti = tarfile.TarInfo(f"{folder.name}/{relp.as_posix()}")
            ti.size, ti.mtime, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = len(data), 0, 0o644, 0, 0, "", ""
            tar.addfile(ti, io.BytesIO(data))
    return hashlib.sha256(buf.getvalue()).hexdigest()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent
    print(f"tar sha256 {folder_tar_sha256(target)}")
