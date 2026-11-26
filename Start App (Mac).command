#!/bin/bash
# Winterfall launcher for macOS (also works on Linux).
# Creates a virtual environment on first run, installs the dependencies and
# starts the simulation. Extra arguments are passed to main.py.
#
# If macOS refuses to run it, make it executable once in Terminal:
#     chmod +x "Start App (Mac).command"

cd "$(dirname "$0")" || exit 1

pause_exit() {
    echo
    read -n 1 -s -r -p "Press any key to close..."
    echo
    exit 1
}

if [ ! -x ".venv/bin/python" ]; then
    PY=""
    for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
        if command -v "$candidate" >/dev/null 2>&1 && \
           "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            PY="$candidate"
            break
        fi
    done
    if [ -z "$PY" ]; then
        echo "Python 3.11 or newer is required but was not found."
        echo "Install it from https://www.python.org/downloads/ (or: brew install python)"
        pause_exit
    fi
    echo "Creating virtual environment in .venv ..."
    "$PY" -m venv .venv || { echo "Could not create the virtual environment."; pause_exit; }
fi

echo "Checking dependencies ..."
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt || {
    echo "Installing the dependencies failed. See README.md > Troubleshooting."
    pause_exit
}

echo "Starting Winterfall ..."
exec .venv/bin/python main.py "$@"
