#!/bin/bash
# Start the isolated calculator and open the member page. Closing this window keeps the service running.
cd "$(dirname "$0")" || exit 1
exec python3 -B calculator/isolated_runtime.py start --open
