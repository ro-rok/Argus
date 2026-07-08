#!/usr/bin/env bash
# ARGUS M8.2 testbed: single shutdown command.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
docker compose down
