"""Launch the standalone V2 headless simulation server on LAN for Raspberry Pi 4 testing."""

import argparse
from pathlib import Path
import socket
import sys

import uvicorn

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    ip = _lan_ip()
    print(f"V2 Headless Pi 4 Simulator listening on http://{args.host}:{args.port}/")
    print(f"Open from your PC browser: http://{ip}:{args.port}/")
    uvicorn.run("src.tang_4_giao_dien.app:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
