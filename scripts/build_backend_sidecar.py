from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BINARIES_DIR = ROOT / "src-tauri" / "binaries"
ENTRYPOINT = ROOT / "scripts" / "invoicing_backend_entry.py"


def _python_has_pyinstaller(python_executable: Path | str) -> bool:
    result = subprocess.run(
        [str(python_executable), "-c", "import PyInstaller"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def _python_for_pyinstaller() -> str:
    candidates = [
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.exists() and _python_has_pyinstaller(candidate):
            return str(candidate)

    if _python_has_pyinstaller(sys.executable):
        return sys.executable

    raise RuntimeError(
        "PyInstaller is not installed for the active Python. "
        "Create the project venv and install it with: "
        "python -m venv .venv && .\\.venv\\Scripts\\python.exe -m pip install PyInstaller"
    )


def main() -> None:
    pyinstaller_python = _python_for_pyinstaller()
    target_triple = subprocess.check_output(
        ["rustc", "--print", "host-tuple"],
        text=True,
    ).strip()
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            pyinstaller_python,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--name",
            "invoicing-backend",
            "--distpath",
            str(BINARIES_DIR),
            "--workpath",
            str(ROOT / "build" / "pyinstaller"),
            "--specpath",
            str(ROOT / "build" / "pyinstaller"),
            "--add-data",
            f"{ROOT / 'migrations'};migrations",
            str(ENTRYPOINT),
        ],
        cwd=ROOT,
        check=True,
    )

    source = BINARIES_DIR / "invoicing-backend.exe"
    target = BINARIES_DIR / f"invoicing-backend-{target_triple}.exe"
    if target.exists():
        target.unlink()
    shutil.move(str(source), str(target))
    print(f"Built backend sidecar: {target}")


if __name__ == "__main__":
    main()
