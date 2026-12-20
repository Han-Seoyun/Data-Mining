"""Prepare an isolated Python 3.12 runtime only for an explicit report run."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS = ROOT / "skill" / "references" / "requirements.txt"
OPT_OUT = "DATAMINING_NO_BOOTSTRAP"
PYTHON_OVERRIDE = "DATAMINING_PYTHON312"
MODULES = ("matplotlib", "numpy", "pandas", "PIL", "networkx", "scipy",
           "requests", "docx", "pymupdf") + (("win32com",) if os.name == "nt" else ())


def venv_python_name():
    return Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")


def _current_state():
    version = sys.version_info[:2] == (3, 12)
    modules = all(importlib.util.find_spec(name) is not None for name in MODULES)
    return version, modules


def interpreter(executable):
    """Return (is Python 3.12, has report dependencies)."""
    executable = Path(executable)
    try:
        if executable.absolute() == Path(sys.executable).absolute():
            return _current_state()
    except OSError:
        pass
    program = (
        "import importlib.util,json,sys;"
        f"names={MODULES!r};"
        "print(json.dumps([sys.version_info[:2]==(3,12),"
        "all(importlib.util.find_spec(n) is not None for n in names)]))"
    )
    try:
        result = subprocess.run([str(executable), "-B", "-c", program],
                                capture_output=True, text=True, encoding="utf8",
                                timeout=30, check=True)
        version, modules = json.loads(result.stdout.strip())
        return bool(version), bool(modules)
    except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return False, False


def candidates():
    """Find installed interpreters without changing global configuration."""
    found = [Path(sys.executable)]
    override = os.environ.get(PYTHON_OVERRIDE)
    if override:
        found.append(Path(override))
    for name in ("python3.12", "python3.12.exe"):
        if path := shutil.which(name):
            found.append(Path(path))
    launcher = shutil.which("py") or shutil.which("py.exe")
    if launcher:
        try:
            result = subprocess.run([launcher, "-3.12", "-c", "import sys;print(sys.executable)"],
                                    capture_output=True, text=True, encoding="utf8",
                                    timeout=30, check=True)
            if result.stdout.strip():
                found.append(Path(result.stdout.strip()))
        except (OSError, subprocess.SubprocessError):
            pass
    unique = []
    for path in found:
        if path not in unique:
            unique.append(path)
    return unique


def install(source, folder):
    """Create one external virtual environment and install frozen requirements."""
    folder = Path(folder)
    subprocess.run([str(source), "-B", "-m", "venv", str(folder)], check=True, timeout=180)
    target = folder / venv_python_name()
    clean = dict(os.environ, PIP_NO_CACHE_DIR="1")
    clean.pop("UPSTAGE_API_KEY", None)
    constraints = (["--only-binary=:all:", "-c", str(REQUIREMENTS.with_name("windows-py312.lock"))]
                   if os.name == "nt" else [])
    subprocess.run([str(target), "-B", "-m", "pip", "install",
                    "--disable-pip-version-check", "--no-cache-dir",
                    "-r", str(REQUIREMENTS), *constraints],
                   check=True, timeout=900, env=clean)


def transport_available():
    return bool(os.environ.get("UPSTAGE_API_KEY", "").strip() or
                shutil.which("opencode.cmd") or shutil.which("opencode"))


def environment_folder(workspace):
    parent = Path(tempfile.mkdtemp(prefix="report-python-", dir=workspace))
    return parent / "venv"


def ensure(workspace):
    """Return a ready interpreter, provisioning only inside the external workspace."""
    current = Path(sys.executable)
    if interpreter(current) == (True, True):
        return current
    if os.environ.get(OPT_OUT, "").strip().lower() in {"1", "true", "yes"}:
        raise RuntimeError(f"Python bootstrap disabled by {OPT_OUT}; provide Python 3.12 with report dependencies")
    python312 = None
    for path in candidates():
        correct_version, ready = interpreter(path)
        if correct_version and ready:
            return path
        if correct_version and python312 is None:
            python312 = path
    if python312 is None:
        raise RuntimeError(f"Python 3.12 was not found; set {PYTHON_OVERRIDE} to its executable")
    if not transport_available():
        raise RuntimeError("Upstage authentication or authenticated OpenCode is required before dependency installation")
    import scratch
    workspace = scratch.configure(min_free=2 * 1024**3)
    folder = environment_folder(workspace)
    install(python312, folder)
    target = folder / venv_python_name()
    if interpreter(target) != (True, True):
        raise RuntimeError("The isolated Python 3.12 environment is incomplete")
    return target
