"""Choose a writable temporary volume for this process and its children only."""
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MIB = 1024 ** 2


def candidates():
    override = os.environ.get("SOLAR_WORK_ROOT")
    if override:
        yield Path(override).expanduser()
    try:
        yield Path(tempfile.gettempdir())
    except OSError:
        pass
    yield ROOT.parent
    yield Path.home()


def free_bytes(path):
    return shutil.disk_usage(path).free


def configure(min_free=None):
    if min_free is None:
        total = sum(p.stat().st_size for name in ("skill", "experiment", "data")
                    for p in (ROOT / name).rglob("*") if p.is_file())
        min_free = max(512 * MIB, 3 * total)
    tried = set()
    for base in candidates():
        try:
            base = base.resolve()
            if base in tried or base.is_relative_to(ROOT) or not base.is_dir():
                continue
            tried.add(base)
            if free_bytes(base) < min_free:
                continue
            with tempfile.NamedTemporaryFile(dir=base, prefix="solar-probe-") as probe:
                probe.write(b"ok")
                probe.flush()
        except OSError:
            continue
        tempfile.tempdir = str(base)
        for key in ("TEMP", "TMP", "TMPDIR"):
            os.environ[key] = str(base)
        return base
    raise OSError(f"Insufficient writable space outside the submission. Set SOLAR_WORK_ROOT "
                  f"to an existing folder with at least {min_free / MIB:.0f} MiB available.")
