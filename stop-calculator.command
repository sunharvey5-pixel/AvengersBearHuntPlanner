#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 -B calculator/public_trial.py stop || exit 1
python3 -B calculator/isolated_runtime.py stop || exit 1
exec /opt/homebrew/bin/colima stop bear-trial
