"""Run the Thelawala Next.js platform and FastAPI search service together.

Usage:
    python run_platform.py
    python run_platform.py --no-semantic
    python run_platform.py --prod --no-browser
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"


def port_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def wait_for_port(port: int, timeout: float = 75.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def require_free_port(port: int, role: str, flag: str) -> None:
    if port_in_use(port):
        raise SystemExit(
            f"Port {port} is already in use ({role}). "
            f"Stop the existing process or choose another port with {flag} <port>."
        )


def npm_command() -> str:
    for name in ("npm.cmd", "npm"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("npm was not found. Install Node.js 20+ and retry.")


def stop_process(process: subprocess.Popen[bytes] | None) -> None:
    if process is None or process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=3000)
    parser.add_argument("--no-semantic", action="store_true", help="Skip E5 loading for a faster start.")
    parser.add_argument("--prod", action="store_true", help="Use a production Next.js build.")
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="With --prod, reuse the existing .next build instead of rebuilding.",
    )
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if not FRONTEND.exists():
        raise SystemExit(f"Frontend directory not found: {FRONTEND}")

    require_free_port(args.backend_port, "FastAPI search service", "--backend-port")
    require_free_port(args.frontend_port, "Next.js storefront", "--frontend-port")

    npm = npm_command()
    if not (FRONTEND / "node_modules").exists():
        print("Installing frontend dependencies...")
        result = subprocess.run([npm, "install"], cwd=FRONTEND, check=False)
        if result.returncode != 0:
            raise SystemExit("npm install failed.")

    frontend_env = os.environ.copy()
    frontend_env["BACKEND_URL"] = f"http://127.0.0.1:{args.backend_port}"

    if args.prod and not args.no_build:
        print("Building the frontend...")
        # Next.js bakes rewrites into the production build, so the backend URL
        # must be set here as well as when `next start` runs.
        result = subprocess.run(
            [npm, "run", "build"], cwd=FRONTEND, env=frontend_env, check=False
        )
        if result.returncode != 0:
            raise SystemExit("Frontend build failed.")

    backend_cmd = [
        sys.executable,
        str(ROOT / "portal.py"),
        "--port",
        str(args.backend_port),
    ]
    if args.no_semantic:
        backend_cmd.append("--no-semantic")

    if args.prod:
        frontend_cmd = [npm, "run", "start", "--", "-p", str(args.frontend_port)]
    else:
        frontend_cmd = [npm, "run", "dev", "--", "-p", str(args.frontend_port)]

    print("Starting FastAPI search service...")
    backend = subprocess.Popen(backend_cmd, cwd=ROOT)
    frontend: subprocess.Popen[bytes] | None = None
    try:
        print("Starting Next.js storefront...")
        frontend = subprocess.Popen(frontend_cmd, cwd=FRONTEND, env=frontend_env)

        print("Waiting for the FastAPI search service to warm up...")
        if not wait_for_port(args.backend_port, timeout=180.0):
            print("The FastAPI search service did not open its port in time. Check the output above.")
            return 1

        if wait_for_port(args.frontend_port):
            url = f"http://127.0.0.1:{args.frontend_port}"
            print(f"\nThelawala platform: {url}")
            print(f"Search API:         http://127.0.0.1:{args.backend_port}/docs")
            print("Press Ctrl+C to stop both processes.\n")
            if not args.no_browser:
                webbrowser.open(url)
        else:
            print("The frontend did not open its port in time. Check the output above.")
            return 1

        while True:
            if backend.poll() is not None:
                print("The FastAPI process exited.")
                return backend.returncode or 1
            if frontend.poll() is not None:
                print("The Next.js process exited.")
                return frontend.returncode or 1
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping Thelawala...")
        return 0
    finally:
        stop_process(frontend)
        stop_process(backend)


if __name__ == "__main__":
    raise SystemExit(main())
