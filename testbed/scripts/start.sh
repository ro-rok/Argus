#!/usr/bin/env bash
# ARGUS M8.2 testbed: single startup command.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
docker compose up -d --build
