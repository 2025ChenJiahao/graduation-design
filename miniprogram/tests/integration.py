"""Run the JS client against a private, short-lived synthetic FastAPI instance."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))


def run():
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".check-") as folder:
        os.environ.pop("DATABASE_URL", None)
        os.environ.update(
            ARTERYLAB_RUNTIME=folder, ARTERYLAB_WEIGHTS=str(Path(folder) / "weights"),
            ARTERYLAB_DOCTOR_USERNAME="reader", ARTERYLAB_ADMIN_USERNAME="tester",
            ARTERYLAB_DOCTOR_PASSWORD=secrets.token_urlsafe(24),
            ARTERYLAB_ADMIN_PASSWORD=secrets.token_urlsafe(24),
            ARTERYLAB_SEED_DEMO="1", ARTERYLAB_TOKEN_HOURS="1",
        )
        from backend.main import create_app
        server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning", access_log=False))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            runner = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            runner.start()
            try:
                limit = time.monotonic() + 60
                while not server.started:
                    if time.monotonic() > limit or not runner.is_alive():
                        raise RuntimeError("Isolated backend failed to start")
                    time.sleep(.1)
                subprocess.run(["node", "tests/integration.js", str(port)], cwd=ROOT,
                               check=True, timeout=45)
            finally:
                server.should_exit = True
                runner.join(timeout=10)


if __name__ == "__main__":
    run()
