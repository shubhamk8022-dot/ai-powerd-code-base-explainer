"""Run from the repository root with .venv/bin/python scripts/dev.py."""

import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
config = dotenv_values(".env")
if not config:
    sys.exit("Create .env from .env.example first.")
if config.get("MYSQL_SOCKET") == str(ROOT / "storage/mysql/mysql.sock"):
    subprocess.run([sys.executable, "scripts/local_mysql.py"], check=True)
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
processes = []
try:
    processes.append(
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "BACKEND.app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8097",
            ]
        )
    )
    processes.append(
        subprocess.Popen(
            ["npm", "run", "dev"], cwd=ROOT / "FRONTEND", start_new_session=True
        )
    )
    while all(p.poll() is None for p in processes):
        time.sleep(0.4)
    sys.exit("One of the services stopped. Check the log above.")
except KeyboardInterrupt:
    pass
finally:
    import signal

    for index, p in enumerate(processes):
        if p.poll() is None:
            if index == 1:
                os.killpg(p.pid, signal.SIGTERM)
            else:
                p.terminate()
    for p in processes:
        p.wait()
