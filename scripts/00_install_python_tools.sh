#!/usr/bin/env bash
# Installs the Python evaluation tools (evo, rosbags) for the current user.
# No root needed. Ubuntu 22.04's python3 ships without pip in a minimal WSL
# image, so pip is bootstrapped into ~/.local first.
set -euo pipefail

if ! python3 -m pip --version >/dev/null 2>&1; then
  curl -sSL -o /tmp/get-pip.py https://bootstrap.pypa.io/get-pip.py
  python3 /tmp/get-pip.py --user
fi

python3 -m pip install --user "evo==1.31.0" "rosbags==0.10.9" "matplotlib>=3.5" "numpy==1.24.4"
export PATH="$HOME/.local/bin:$PATH"
evo_ape --help >/dev/null && echo "evo OK"
python3 -c "import rosbags; print('rosbags OK')"
