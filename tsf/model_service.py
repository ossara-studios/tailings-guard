"""The pond model and planner as a background program, so EAE can call it without a terminal.

`install(target)` copies what the model server needs to a folder that stays, and writes there:
  tailingsguard_model.pyw                     the program: keeps tsf.opcua_link.serve_forever running, no window
  Start / Stop TailingsGuard model.cmd        by hand, if it is ever needed
  autostart_on.ps1 / autostart_off.ps1 add / remove a shortcut in the user's Startup folder (no admin rights).
                                       Run them in a normal PowerShell window: the folder may be private to an app
                                       that runs them for you.
  model.log                            what the program did (1 MB, one older file kept)
`uninstall(target)` stops the program and removes the folder; run autostart_off.ps1 first.

The server listens on this PC only (127.0.0.1). EAE starts each run by calling a method on it.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 48410
MARK = "tailingsguard_model.pyw"                        # also how we recognise our own folder before deleting it
SHORTCUT = "TailingsGuard model.lnk"
COPY = [("tsf", "*.py"), ("data", "*.csv"), ("eae/fb", "*.st"), ("eae/glue", "*.st")]

PROGRAM = '''"""TailingsGuard pond model and planner for EAE (written by tsf/model_service.py; do not edit)."""
import ctypes
import logging
import logging.handlers
import os
import socket
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = {port}
os.chdir(HERE)
sys.path.insert(0, str(HERE))


def served():
    with socket.socket() as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def first():
    """False if another copy holds the name, even one that has not opened its port yet. Windows frees it on exit."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    first.handle = k.CreateMutexW(None, False, f"TailingsGuardModel{{PORT}}")
    return ctypes.get_last_error() != 183


class ToLog:
    """pythonw has no console: print() and tracebacks go to the log."""

    def __init__(self, level):
        self.level = level

    def write(self, text):
        if text.strip():
            logging.log(self.level, text.rstrip())
        return len(text)

    def flush(self):
        pass


if __name__ == "__main__":
    if not first() or served():
        sys.exit(0)                              # already running
    h = logging.handlers.RotatingFileHandler(HERE / "model.log", maxBytes=1_000_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[h], format="%(asctime)s %(message)s")
    logging.getLogger("asyncua").setLevel(logging.ERROR)
    sys.stdout, sys.stderr = ToLog(logging.INFO), ToLog(logging.ERROR)
    threading.excepthook = lambda a: logging.error("thread failed", exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    (HERE / "model.pid").write_text(str(os.getpid()))
    wait = 2
    while True:
        logging.info("model server starting on 127.0.0.1:%d", PORT)
        t0 = time.monotonic()
        try:
            from tsf.opcua_link import serve_forever
            serve_forever(PORT)
            logging.info("model server ended")
        except Exception:
            logging.exception("model server failed")
        if time.monotonic() - t0 > 60:
            wait = 2
        elif served():                           # another copy took the port at the same moment
            logging.info("port %d is served by another program, leaving", PORT)
            break
        time.sleep(wait)
        wait = min(2 * wait, 60)                 # a lasting fault: one try a minute, not a busy loop
'''

START = '''@echo off
start "" "{pythonw}" "%~dp0{mark}"
'''

# only the process that model.pid names, and only if it really is this program
STOP = '''$ErrorActionPreference = 'SilentlyContinue'
$folder = $PSScriptRoot
$id = [int](Get-Content (Join-Path $folder 'model.pid'))
$p = Get-CimInstance Win32_Process -Filter "ProcessId=$id"
if ($p -and $p.CommandLine -like "*$folder*{mark}*") {{
    Stop-Process -Id $id -Force
    Wait-Process -Id $id -Timeout 10
    'TailingsGuard model stopped.'
}} else {{ 'TailingsGuard model was not running.' }}
Remove-Item (Join-Path $folder 'model.pid')
exit 0
'''

STOP_CMD = '''@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1"
'''

AUTO_ON = '''$ErrorActionPreference = 'Stop'
$link = Join-Path ([Environment]::GetFolderPath('Startup')) '{shortcut}'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = '{pythonw}'
$s.Arguments = '"' + (Join-Path $PSScriptRoot '{mark}') + '"'
$s.WorkingDirectory = $PSScriptRoot
$s.Description = 'TailingsGuard pond model and planner for EcoStruxure Automation Expert (this PC only, port {port})'
$s.Save()
Start-Process -FilePath $s.TargetPath -ArgumentList $s.Arguments -WorkingDirectory $PSScriptRoot
"Starts with Windows from now on: $link"
'''

AUTO_OFF = '''$link = Join-Path ([Environment]::GetFolderPath('Startup')) '{shortcut}'
if (Test-Path $link) {{ Remove-Item $link; "Removed $link" }} else {{ 'No autostart entry.' }}
'''


def _pythonw():
    """The real interpreter, not a virtual environment's: a venv may be deleted with the project folder."""
    w = Path(sys.base_prefix) / "pythonw.exe"
    if not w.exists():
        raise FileNotFoundError(f"{w} not found; install Python from python.org")
    test = subprocess.run([str(w.with_name("python.exe")), "-c", "import asyncua"], capture_output=True)
    if test.returncode:
        raise RuntimeError(f"asyncua is missing: {w.with_name('python.exe')} -m pip install -r requirements.txt")
    return w


def install(target, port=PORT):
    """Writes or updates the program in `target`. Starts nothing. An update needs the running copy stopped first."""
    target = Path(target).resolve()
    if target == ROOT or ROOT in target.parents:
        raise ValueError("choose a folder outside the project")
    if target.exists() and any(target.iterdir()) and not (target / MARK).exists():
        raise ValueError(f"{target} has other files in it; choose a new folder")
    pythonw = _pythonw()
    if "'" in f"{pythonw}":
        raise ValueError("the path of Python has an apostrophe, which the scripts cannot carry")
    stop(target)
    for folder, pattern in COPY:
        dst = target / folder
        shutil.rmtree(dst, ignore_errors=True)
        dst.mkdir(parents=True)
        for f in (ROOT / folder).glob(pattern):
            shutil.copy2(f, dst / f.name)
    shutil.copy2(ROOT / "requirements.txt", target / "requirements.txt")
    v = dict(port=port, pythonw=pythonw, mark=MARK, shortcut=SHORTCUT)
    for name, text in ((MARK, PROGRAM), ("Start TailingsGuard model.cmd", START), ("stop.ps1", STOP),
                       ("Stop TailingsGuard model.cmd", STOP_CMD), ("autostart_on.ps1", AUTO_ON),
                       ("autostart_off.ps1", AUTO_OFF)):
        text = text.format(**v) if text is not STOP_CMD else text
        # BOM for .ps1: Windows PowerShell 5.1 otherwise reads a path with accents wrongly
        (target / name).write_text(text, encoding="utf-8-sig" if name.endswith(".ps1") else "utf-8", newline="\r\n")
    return target


def start(target):
    """For tests and updates; normally Windows starts it."""
    subprocess.Popen([str(_pythonw()), str(Path(target).resolve() / MARK)], close_fds=True,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)


def stop(target):
    f = Path(target).resolve() / "stop.ps1"
    if f.exists():
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)],
                           capture_output=True, text=True, timeout=60)
        return r.stdout.strip()
    return ""


def uninstall(target):
    """Stops the program and deletes its folder. Refuses any folder this module did not write."""
    target = Path(target).resolve()
    if not (target / MARK).exists():
        raise ValueError(f"{target} is not a TailingsGuard model folder")
    stop(target)
    shutil.rmtree(target)
