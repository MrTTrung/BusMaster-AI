"""Social DEMO data on the STAGING stack (docs/enterprise/SOCIAL_DEMO.md).

    python -I scripts/seed_social_demo.py --env-file <staging env> seed    [--dry-run] [--report]
    python -I scripts/seed_social_demo.py --env-file <staging env> report
    python -I scripts/seed_social_demo.py --env-file <staging env> activity [--dry-run]   # advance trips, add new ones
    python -I scripts/seed_social_demo.py --env-file <staging env> history                # what has accumulated
    python -I scripts/seed_social_demo.py --env-file <staging env> reset   [--dry-run | --delete-history]

--company demo-busmaster (default) or partners (the six other demo companies);
activity and history always cover all seven.

"activity" deletes nothing and is the way to keep the demo fresh. "reset" deletes the
accumulated history and is refused without --delete-history.

Seed, report and reset run app.cli.seed_social_demo in the one-off "migrate" container
of docker-compose.staging.yml; activity and history run app.cli.demo_activity in the
"demo-activity" container (runtime database role). That file fixes the staging project, volume and
DEPLOYMENT_ENVIRONMENT, so this script cannot reach another database; the CLI
checks the environment, the database name and the demo organization again.

The shared demo password is generated once into tests/e2e/out/ (ignored by Git),
passed on stdin and never printed.
"""
from __future__ import annotations

import argparse
import re
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSWORD_FILE = ROOT / "tests" / "e2e" / "out" / "social-demo.password"


def env_value(path: Path, name: str) -> str:
    found = re.findall(rf"^{name}=(.*)$", path.read_text(encoding="utf-8-sig"), re.M)
    return found[-1].strip().strip("\"'") if found else ""


def password() -> str:
    if not PASSWORD_FILE.exists() or not PASSWORD_FILE.read_text(encoding="utf-8").strip():
        PASSWORD_FILE.parent.mkdir(parents=True, exist_ok=True)
        PASSWORD_FILE.write_text("Demo-" + secrets.token_urlsafe(18) + "\n", encoding="utf-8")
        print(f"Mật khẩu demo: xem tệp {PASSWORD_FILE.relative_to(ROOT)} (không in ra màn hình).")
    return PASSWORD_FILE.read_text(encoding="utf-8").strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Dữ liệu DEMO mạng xã hội trên staging")
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument("--company", choices=("demo-busmaster", "partners"), default="demo-busmaster")
    parser.add_argument("action", choices=("seed", "report", "activity", "history", "reset"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--delete-history", action="store_true", help="chỉ cho reset: xác nhận xóa lịch sử demo")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    if env_value(args.env_file, "DEPLOYMENT_ENVIRONMENT") != "staging":
        print("TỪ CHỐI: tệp env không ghi DEPLOYMENT_ENVIRONMENT=staging.", file=sys.stderr)
        return 2

    def cli(action: str, *extra: str) -> int:
        activity = action in ("activity", "history")
        service, module = ("demo-activity", "demo_activity") if activity else ("migrate", "seed_social_demo")
        scope = [{"activity": "run", "history": "report"}[action]] if activity else [action, "--company", args.company]
        command = ["docker", "compose", "-f", "docker-compose.prod.yml", "-f", "docker-compose.staging.yml",
                   "--env-file", str(args.env_file.resolve()), "run", "--rm", "-T", service,
                   "python", "-m", f"app.cli.{module}", *scope,
                   "--confirm-database", env_value(args.env_file, "POSTGRES_DB"), *extra]
        stdin = password() + "\n" if action == "seed" else ""
        return subprocess.run(command, cwd=ROOT, input=stdin.encode()).returncode

    dry = ["--dry-run"] if args.dry_run else []
    if args.action == "reset":
        return cli("reset", *dry, *(["--delete-history"] if args.delete_history else []))
    if args.action == "activity":
        return cli("activity", *dry)
    if args.action in ("report", "history"):
        return cli(args.action)
    return cli("seed", "--password-stdin", *dry, *(["--report"] if args.report else []))


if __name__ == "__main__":
    sys.exit(main())
