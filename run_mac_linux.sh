#!/bin/sh
# TailingsGuard analysis - macOS / Linux. Reproduces the simulations and graphs in results/ and docs/.
# This does not run TailingsGuard: the product runs only in EcoStruxure Automation Expert on Windows (see SETUP.md).
# In a terminal:   sh run_mac_linux.sh            (everything)
#                  sh run_mac_linux.sh --life
# First run creates a local Python environment (.venv) and installs the packages (needs internet once).
set -e
cd "$(dirname "$0")"
echo "TailingsGuard analysis: reproduces results/ and docs/. The product itself runs only in EAE on Windows (SETUP.md)."

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
    PY="$c"; break
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.9 or newer was not found."
  echo "macOS: install it from https://www.python.org/downloads/ (or: brew install python)."
  echo "Linux: install python3 and python3-venv with your package manager."
  exit 1
fi

vpy() { if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo .venv/Scripts/python.exe; fi; }
if [ ! -x "$(vpy)" ]; then
  echo "Creating a local Python environment in .venv ..."
  "$PY" -m venv .venv || { echo "Could not create .venv. On Debian/Ubuntu: sudo apt install python3-venv"; exit 1; }
fi
VPY="$(vpy)"
echo "Installing / checking packages ..."
"$VPY" -m pip install --disable-pip-version-check -q -r requirements.txt

if [ $# -eq 0 ]; then
  "$VPY" run_demo.py --selftest
  "$VPY" run_demo.py
  "$VPY" run_demo.py --life
  "$VPY" run_demo.py --incidents
else
  "$VPY" run_demo.py "$@"
fi
