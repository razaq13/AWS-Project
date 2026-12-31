"""
Single-command local development launcher for CraveCloud.

Starts an in-memory Moto DynamoDB server, creates all 8 DynamoDB tables,
seeds sample demo data, and runs the Flask API on http://127.0.0.1:5000.

Usage (from project root):
  backend\\.venv\\Scripts\\python.exe dev_backend.py
"""

import os
import socket
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"


def _is_port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return sock.connect_ex((host, port)) != 0


def _pick_free_port(preferred_ports):
    for port in preferred_ports:
        if _is_port_free(port):
            return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def main():
    os.chdir(BACKEND_DIR)
    sys.path.insert(0, str(BACKEND_DIR))

    # Provide safe local-only defaults for Moto (in-memory DynamoDB).
    os.environ.setdefault("FLASK_ENV", "development")
    os.environ.setdefault("APP_ENV", "development")
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
    os.environ.setdefault("AWS_SECURITY_TOKEN", "testing")
    os.environ.setdefault("AWS_SESSION_TOKEN", "testing")
    os.environ.setdefault("AWS_REGION", "ap-south-1")
    os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
    os.environ["SNS_ENABLED"] = "false"

    moto_port = _pick_free_port([8000, 8001, 8002, 8005])
    os.environ["DYNAMODB_ENDPOINT_URL"] = f"http://127.0.0.1:{moto_port}"

    api_port = int(os.getenv("PORT", "5000"))
    if not _is_port_free(api_port):
        print(
            f"[backend] ERROR: Port {api_port} is already in use. "
            "Close the old backend terminal (Ctrl+C) and run `npm run dev` again.",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)

    from moto.server import ThreadedMotoServer

    moto_server = ThreadedMotoServer(ip_address="127.0.0.1", port=moto_port)
    moto_server.start()
    print(f"[backend] In-memory DynamoDB (Moto) started at http://127.0.0.1:{moto_port}", flush=True)

    try:
        from app import create_app
        from app.aws.dynamodb import get_dynamodb_client
        from app.aws.schema import ensure_tables_exist
        from app.aws.seed import seed_sample_data
        from app.repositories.user_repository import UserRepository
        from app.services.auth_service import AuthService

        app = create_app()
        with app.app_context():
            client = get_dynamodb_client()
            result = ensure_tables_exist(client, app.config)
            print(
                f"[backend] DynamoDB tables ready ({len(result['created'])} created, "
                f"{len(result['skipped'])} existing)",
                flush=True,
            )
            seed_sample_data()
            admin_email = os.getenv("DEV_ADMIN_EMAIL", "admin@cravecloud.local").strip().lower()
            admin_password = os.getenv("DEV_ADMIN_PASSWORD", "CraveAdmin@2026")
            if not UserRepository.get_by_email(admin_email):
                AuthService.provision_admin(
                    name="Platform Admin",
                    email=admin_email,
                    phone="+91 98000 11223",
                    password=admin_password,
                )
                print(f"[backend] Local Admin account ready: {admin_email}", flush=True)
            print("[backend] Seeded records and local Admin account ready.", flush=True)

        print(f"[backend] Starting Flask API at http://127.0.0.1:{api_port}", flush=True)
        app.run(host="127.0.0.1", port=api_port, debug=False, use_reloader=False, threaded=True)
    finally:
        moto_server.stop()
        print("[backend] In-memory DynamoDB stopped.", flush=True)


if __name__ == "__main__":
    main()
