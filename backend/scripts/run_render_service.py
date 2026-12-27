"""The start command of the Render web service: the API on the port Render gives.

Investigations run inside this process (app/services/jobs.py), so there is
nothing else to start.
"""

from __future__ import annotations

import os
import sys


def uvicorn_command(port: str) -> list[str]:
    return [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", port]


def main() -> None:
    command = uvicorn_command(os.environ.get("PORT", "8000"))
    os.execv(command[0], command)


if __name__ == "__main__":
    main()
