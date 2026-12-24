#!/usr/bin/env bash
# Start the FX Weekly Streak Scanner server.
cd "$(dirname "$0")" || exit 1
exec python3 app/server.py
