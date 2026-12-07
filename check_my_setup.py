"""Setup check for the VoltageDroop_ACC project. Run from the project folder:  python check_my_setup.py"""
import importlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'OK' if ok else 'MISSING'}] {name}" + (f"  ({detail})" if detail else ""))


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=20).stdout.strip()
    except Exception:
        return ""


print(f"Project folder: {ROOT}\n")

# Python and environment
check("Python 3.10 or newer", sys.version_info >= (3, 10), sys.version.split()[0])
in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
check("Running inside a virtual environment (.venv)", in_venv, sys.prefix)

# Libraries
for lib in ["numpy", "scipy", "pandas", "matplotlib", "sklearn", "joblib", "notebook"]:
    try:
        mod = importlib.import_module(lib)
        check(f"Library {lib}", True, getattr(mod, "__version__", ""))
    except Exception:
        check(f"Library {lib}", False, "install with: pip install " + ("scikit-learn" if lib == "sklearn" else "jupyter" if lib == "notebook" else lib))

# Folders and files
for folder in ["data", "src", "models", "notebooks", "results/plots", "docs", "proof"]:
    check(f"Folder {folder}", (ROOT / folder).is_dir())
for f in ["requirements.txt", ".gitignore", "src/pdn.py", "src/step2_predict_acc.py"]:
    check(f"File {f}", (ROOT / f).is_file())

# Proof screenshots
shots = [p for p in (ROOT / "proof").glob("*.png")] if (ROOT / "proof").is_dir() else []
check("Proof screenshots (need 5)", len(shots) >= 5, f"{len(shots)} found")

# Tools
check("Git installed", shutil.which("git") is not None, run(["git", "--version"]))
check("VS Code command (code) available", shutil.which("code") is not None)
check("Git repository here", (ROOT / ".git").is_dir())
check("Git name set", bool(run(["git", "config", "user.name"])), run(["git", "config", "user.name"]))
check("Git email set", bool(run(["git", "config", "user.email"])), run(["git", "config", "user.email"]))
remote = run(["git", "remote", "get-url", "origin"])
check("GitHub remote linked", bool(remote), remote)

print(f"\n{sum(results)} of {len(results)} checks passed.")
if not all(results):
    print("Fix the MISSING items above, then run this check again.")