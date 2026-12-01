"""FAKE K data helper (test fixture; invented content, reads no data)."""
CELLS = tuple(f"{c}-{b}" for c in ("bike", "car", "electronics", "furniture", "housing", "phone") for b in ("lo", "hi"))


def fake_params(cell: str, partition: str, seed: int = 0) -> dict:
    """Invented parameters: a deterministic function of the cell, the partition and the seed."""
    x = sum(ord(ch) for ch in cell + partition) + seed % 97
    return {"psi": 0.6 + (x % 9) / 10, "accept_gap": 1 + x % 5, "jitter": x % 2}
