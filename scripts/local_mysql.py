"""Start an isolated, socket-only MySQL 8 instance for local development."""

import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
base = root / "storage" / "mysql"
base.mkdir(mode=0o700, parents=True, exist_ok=True)
data = base / "data"
socket = base / "mysql.sock"
pid = base / "mysql.pid"
portable = base / "runtime/usr/sbin/mysqld"
args = [
    str(portable) if portable.exists() else "mysqld",
    "--no-defaults",
    f"--datadir={data}",
    f"--socket={socket}",
    f"--pid-file={pid}",
    "--skip-networking",
    "--mysqlx=OFF",
    "--secure-file-priv=NULL",
    f"--log-error={base}/server.log",
    "--innodb-buffer-pool-size=64M",
    "--performance-schema=OFF",
]
if sys.argv[1:] == ["stop"]:
    if pid.exists():
        import signal

        proc = int(pid.read_text())
        if f"--datadir={data}".encode() not in Path(
            f"/proc/{proc}/cmdline"
        ).read_bytes().split(b"\0"):
            raise SystemExit("Unexpected process for this database.")
        os.kill(proc, signal.SIGTERM)
    sys.exit()
if pid.exists() and socket.exists():
    print("Project MySQL is already running.")
    sys.exit()
env = root / ".env"
init = base / "setup.sql"
if not data.exists():
    lines = env.read_text().splitlines()
    if (
        "MYSQL_PASSWORD=" not in lines
        or "MYSQL_USER=codelens" not in lines
        or "MYSQL_DATABASE=codelens" not in lines
    ):
        raise SystemExit(
            "Use the blank MySQL defaults from .env.example for this optional setup."
        )
    password = secrets.token_hex(24)
    init.write_text(f"""ALTER USER 'root'@'localhost' IDENTIFIED BY '{secrets.token_hex(32)}';
CREATE DATABASE codelens CHARACTER SET utf8mb4;
CREATE USER 'codelens'@'localhost' IDENTIFIED BY '{password}';
GRANT ALL ON codelens.* TO 'codelens'@'localhost';
""")
    subprocess.run([*args, "--initialize-insecure"], check=True)
    lines[lines.index("MYSQL_PASSWORD=")] += password
    env.chmod(0o600)
    env.write_text("\n".join(lines) + f"\nMYSQL_SOCKET={socket}\n")
if init.exists():
    args.append(f"--init-file={init}")
subprocess.run([*args, "--daemonize"], check=True)
for _ in range(100):
    if socket.exists():
        init.unlink(missing_ok=True)
        print("Project MySQL started on its private socket.")
        break
    time.sleep(0.1)
else:
    raise SystemExit("See storage/mysql/server.log")
