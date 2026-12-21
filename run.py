"""Local launcher shared by start.sh and start.bat."""

from pathlib import Path
import json
import subprocess, sys, os, shutil, threading, webbrowser, time, urllib.request, socket

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
venv = ROOT / ".venv"
python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*cmd, cwd=ROOT):
    subprocess.run([str(arg) for arg in cmd], cwd=cwd, check=True)


def setup():
    uv = shutil.which("uv")
    if not python.exists():
        if uv:
            run(uv, "venv", "--python", "3.12", venv)
        elif sys.version_info >= (3, 11):
            run(sys.executable, "-m", "venv", venv)
        else:
            raise SystemExit("Please install Python 3.12 or uv.")
    req = ROOT / "backend/requirements.txt"
    stamp = venv / ".deps"
    if not stamp.exists() or stamp.read_bytes() != req.read_bytes():
        if uv:
            run(uv, "pip", "install", "--python", python, "-r", req)
        else:
            run(python, "-m", "pip", "install", "-r", req)
        stamp.write_bytes(req.read_bytes())
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("Please install Node.js 22.12+ with npm.")
    front = ROOT / "frontend"
    lock = front / "package-lock.json"
    stamp = front / "node_modules/.installed-lock"
    if not stamp.exists() or stamp.read_bytes() != lock.read_bytes():
        run(npm, "ci", "--no-fund", "--no-audit", cwd=front)
        stamp.write_bytes(lock.read_bytes())
    index = front / "dist/index.html"
    sources = [*front.glob("*.*"), *list((front / "src").rglob("*"))]
    if not index.exists() or any(
        p.stat().st_mtime > index.stat().st_mtime for p in sources
    ):
        run(npm, "run", "build", cwd=front)
    probe = "from backend.documents import browser_path;from playwright.sync_api import sync_playwright;from pathlib import Path\nwith sync_playwright() as p: exit(0 if browser_path() or Path(p.chromium.executable_path).exists() else 1)"
    if subprocess.call([str(python), "-c", probe]):
        run(python, "-m", "playwright", "install", "chromium")


def open_when_ready(url):
    for _ in range(80):
        try:
            with urllib.request.urlopen(url, timeout=1) as res:
                if res.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.25)


def open_existing(url):
    """A second double-click should reopen the running workbench."""
    try:
        with urllib.request.urlopen(url + "openapi.json", timeout=3) as res:
            info = json.load(res)
        if isinstance(info, dict) and info.get("info", {}).get("title") == "拾光教研":
            return webbrowser.open(url)
    except (OSError, ValueError, AttributeError):
        pass
    return False


if __name__ == "__main__":
    port = int(os.getenv("SHIGUANG_PORT", "8765"))
    url = f"http://127.0.0.1:{port}/"
    with socket.socket() as s:
        if os.name != "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:
            if "--no-open" not in sys.argv and open_existing(url):
                raise SystemExit(0)
            raise SystemExit("Port busy. Set SHIGUANG_PORT to another port.")
    setup()
    if "--no-open" not in sys.argv:
        threading.Thread(
            target=open_when_ready, args=(url,), daemon=True
        ).start()
    try:
        run(
            python,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            port,
        )
    except KeyboardInterrupt:
        pass
