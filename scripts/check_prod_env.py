#!/usr/bin/env python3
"""Check a production .env for docker-compose.prod.yml without printing any value (TASK 27).

Usage (on the server, next to docker-compose.prod.yml):
    python3 scripts/check_prod_env.py .env
    python3 scripts/check_prod_env.py .env --check-files   # also certificate files

Python standard library only. Reports variable NAMES and problems, never values.
Exit code 0 = no errors (warnings may remain), 1 = at least one error.

It cannot prove a secret is strong or unexposed: it checks presence, format,
length, well-known defaults and obvious mix-ups (a secret reused elsewhere or
placed in a public VITE_* variable).
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import stat
import sys

REQUIRED = [
    "DOMAIN", "TLS_CERT_DIR", "ACME_WEBROOT",
    "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
    "APP_DB_USER", "APP_DB_PASSWORD",
    "SECRET_KEY", "BACKEND_CORS_ORIGINS",
]
KNOWN = set(REQUIRED) | {
    "HTTP_PORT", "HTTPS_PORT", "HSTS_MAX_AGE", "APP_VERSION", "BACKPLANE_SUBNET", "PROXY_IP",
    "AI_PROVIDER", "AI_API_KEY", "AI_MODEL", "VITE_SUPPORT_PHONE", "VITE_SUPPORT_ZALO_URL",
    "DEPLOYMENT_ENVIRONMENT", "PUBLIC_ORGANIZATION_CODE",
    "DEMO_NETWORK_ORGANIZATION_CODES",
    "DEMO_ACTIVITY_ENABLED", "DEMO_ACTIVITY_INTERVAL_SECONDS", "DEMO_ACTIVITY_HORIZON_DAYS",
    "DEMO_ACTIVITY_TRIPS_PER_DAY", "DEMO_ACTIVITY_PARTNER_TRIPS_PER_DAY", "DEMO_ACTIVITY_MAX_NEW_TRIPS",
}
SECRETS = ["SECRET_KEY", "POSTGRES_PASSWORD", "APP_DB_PASSWORD", "AI_API_KEY"]
WEAK = {"", "postgres", "password", "changeme", "change-me", "admin", "root", "secret", "123456",
        "change-me-in-production", "secret-key", "insecure-secret-key"}


def parse(path: str) -> tuple[dict[str, str], list[str]]:
    values: dict[str, str] = {}
    problems: list[str] = []
    with open(path, encoding="utf-8") as handle:
        for number, raw in enumerate(handle, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
            if not match:
                problems.append(f"line {number}: not KEY=VALUE")
                continue
            key, value = match.group(1), match.group(2).strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if key in values:
                problems.append(f"{key}: defined more than once (Compose uses the last one)")
            values[key] = value
    return values, problems


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    path = argv[1]
    check_files = "--check-files" in argv
    errors: list[str] = []
    warnings: list[str] = []

    if not os.path.isfile(path):
        print(f"ERROR: {path} not found (copy .env.example to .env first)")
        return 1
    if os.name == "posix":
        mode = os.stat(path).st_mode
        if mode & (stat.S_IRWXG | stat.S_IRWXO):
            warnings.append(f"{path} is readable by group/others: run 'chmod 600 {path}'")

    v, parse_problems = parse(path)
    errors += parse_problems
    get = lambda k: v.get(k, "")

    for key in REQUIRED:
        if not get(key):
            errors.append(f"{key}: required but empty or missing")
    for key in sorted(set(v) - KNOWN):
        warnings.append(f"{key}: not used by docker-compose.prod.yml (typo?)")

    secret_key = get("SECRET_KEY")
    if secret_key and (len(secret_key) < 32 or secret_key.lower() in WEAK):
        errors.append("SECRET_KEY: shorter than 32 characters or a known placeholder")

    for key in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD"):
        db_password = get(key)
        if not db_password:
            continue
        if db_password.lower() in WEAK:
            errors.append(f"{key}: a well-known default")
        if len(db_password) < 24:
            errors.append(f"{key}: shorter than 24 characters")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", db_password):
            errors.append(f"{key}: use only letters, digits, '-' and '_' (it is placed in a URL unescaped)")
    present = [k for k in SECRETS if get(k)]
    for i, a in enumerate(present):
        for b in present[i + 1:]:
            if get(a) == get(b):
                errors.append(f"{a} and {b}: the same value is used for two secrets")
    for key in ("POSTGRES_USER", "POSTGRES_DB"):
        if get(key) and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", get(key)):
            errors.append(f"{key}: use letters, digits and '_' only")
    # Runtime role (row-level security): app.cli.db_roles accepts this form only.
    app_user = get("APP_DB_USER")
    if app_user:
        if not re.fullmatch(r"[a-z_][a-z0-9_]{2,62}", app_user):
            errors.append("APP_DB_USER: lower-case letters, digits and '_' only, 3-63 characters")
        if app_user in (get("POSTGRES_USER"), "bus_app_runtime"):
            errors.append("APP_DB_USER: must differ from POSTGRES_USER and from bus_app_runtime "
                          "(the backend must not connect as the owner role)")

    domain = get("DOMAIN")
    if domain:
        if not re.fullmatch(r"(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain):
            errors.append("DOMAIN: not a lower-case host name such as bus.example.vn (no scheme, port or path)")
        elif domain.endswith((".example", ".example.com", ".example.vn", ".invalid", ".test", ".local")) or domain.startswith("bus.example"):
            warnings.append("DOMAIN: looks like a documentation placeholder")

    origins_raw = get("BACKEND_CORS_ORIGINS")
    if origins_raw:
        try:
            origins = json.loads(origins_raw)
            if not isinstance(origins, list) or not all(isinstance(o, str) for o in origins):
                raise ValueError
        except ValueError:
            errors.append('BACKEND_CORS_ORIGINS: must be a JSON list such as ["https://bus.example.vn"]')
        else:
            if "*" in origins:
                errors.append("BACKEND_CORS_ORIGINS: '*' is refused in production")
            if any(not o.startswith("https://") for o in origins):
                errors.append("BACKEND_CORS_ORIGINS: every origin must start with https://")
            if domain and f"https://{domain}" not in [o.rstrip("/") for o in origins]:
                warnings.append("BACKEND_CORS_ORIGINS: does not contain https://<DOMAIN>")

    for key, low, high in (("HTTP_PORT", 1, 65535), ("HTTPS_PORT", 1, 65535), ("HSTS_MAX_AGE", 0, 63072000)):
        if get(key) and (not get(key).isdigit() or not low <= int(get(key)) <= high):
            errors.append(f"{key}: must be an integer between {low} and {high}")
    if get("HSTS_MAX_AGE").isdigit() and int(get("HSTS_MAX_AGE")) > 300:
        warnings.append("HSTS_MAX_AGE: above 300 - make sure HTTPS was confirmed first (docs/deployment/HTTPS_TLS.md)")

    # SM-K-Q3: compose runs APP_ENV=production, so only production or staging fit.
    deployment = get("DEPLOYMENT_ENVIRONMENT").strip().lower()
    if deployment and deployment not in ("production", "staging"):
        errors.append("DEPLOYMENT_ENVIRONMENT: must be production or staging")
    elif deployment == "staging":
        warnings.append("DEPLOYMENT_ENVIRONMENT=staging: demo organizations are allowed - never use it for the real business")
    public = get("PUBLIC_ORGANIZATION_CODE").strip()
    if public and public != "default" and deployment != "staging":
        errors.append("PUBLIC_ORGANIZATION_CODE: only staging may serve another company on the public pages")
    elif public.startswith("demo-"):
        warnings.append(f"PUBLIC_ORGANIZATION_CODE={public}: the public pages show a demo organization")
    network = [c.strip() for c in get("DEMO_NETWORK_ORGANIZATION_CODES").split(",") if c.strip()]
    if network and deployment != "staging":
        errors.append("DEMO_NETWORK_ORGANIZATION_CODES: only staging may show the demo network")
    elif any(not c.startswith("demo-") for c in network):
        errors.append("DEMO_NETWORK_ORGANIZATION_CODES: only demo-* organizations may be listed")
    if get("DEMO_ACTIVITY_ENABLED").strip().lower() in ("true", "1", "yes", "on", "t", "y") and deployment != "staging":
        errors.append("DEMO_ACTIVITY_ENABLED: only staging may create demo activity")

    # The image tag is what an application rollback goes back to: an empty or
    # generic tag makes every build overwrite the previous version's images.
    version = get("APP_VERSION")
    if not version or version.lower() in ("local", "latest"):
        warnings.append("APP_VERSION: empty or generic - each build overwrites the same image tag, so the previous "
                        "version cannot be rolled back to (docs/deployment/PRODUCTION_DEPLOYMENT.md)")
    elif not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", version):
        errors.append("APP_VERSION: not a valid image tag (letters, digits, '_', '.', '-'; at most 128 characters)")

    if get("BACKPLANE_SUBNET") or get("PROXY_IP"):
        try:
            net = ipaddress.ip_network(get("BACKPLANE_SUBNET") or "172.30.0.0/24")
            ip = ipaddress.ip_address(get("PROXY_IP") or "172.30.0.10")
            if ip not in net or ip in (net.network_address, net.broadcast_address):
                errors.append("PROXY_IP: must be a host address inside BACKPLANE_SUBNET")
        except ValueError:
            errors.append("BACKPLANE_SUBNET / PROXY_IP: not a valid network / address")

    provider = get("AI_PROVIDER").lower() or "gemini"
    if provider not in ("gemini", "disabled"):
        errors.append("AI_PROVIDER: only 'gemini' or 'disabled' are supported")
    if provider == "gemini" and not get("AI_API_KEY"):
        warnings.append("AI_API_KEY: empty - AI features will answer 503 (no cost)")

    for key in [k for k in v if k.startswith("VITE_")]:
        value = get(key)
        if not value:
            continue
        if any(get(s) and get(s) in value for s in SECRETS) or re.search(r"AIza[0-9A-Za-z_\-]{20,}|-----BEGIN", value):
            errors.append(f"{key}: contains a secret - VITE_* values are public (compiled into the browser bundle)")
    if get("VITE_SUPPORT_ZALO_URL") and not get("VITE_SUPPORT_ZALO_URL").startswith("https://"):
        warnings.append("VITE_SUPPORT_ZALO_URL: should be an https:// link")

    if check_files:
        for key, names in (("TLS_CERT_DIR", ("fullchain.pem", "privkey.pem")), ("ACME_WEBROOT", ())):
            folder = get(key)
            if folder and not os.path.isdir(folder):
                errors.append(f"{key}: folder does not exist on this machine")
            for name in names:
                if folder and os.path.isdir(folder) and not os.path.isfile(os.path.join(folder, name)):
                    errors.append(f"{key}: {name} missing")

    for line in errors:
        print(f"ERROR   {line}")
    for line in warnings:
        print(f"WARNING {line}")
    print(f"{'FAILED' if errors else 'OK'}: {len(errors)} error(s), {len(warnings)} warning(s); "
          f"{len(v)} variables read, no values printed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
