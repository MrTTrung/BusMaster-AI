#!/usr/bin/env bash
# Bootstrap a STAGING stack for the end-to-end suite (integration & staging validation).
#
#   tests/e2e/staging/bootstrap.sh <staging env file>
#
# Creates, through the owner-only and runtime CLIs of the running images:
#   * organization "stgb" (second company, cross-company checks) and the demo
#     organization "demo-staging" (create_organization --demo: allowed on staging only);
#   * one ADMIN in "default", "stgb" and "stgdemo".
# Every other record is created later through the public REST API by staging_api_e2e.py.
# Test accounts use @example.com; the random password goes to tests/e2e/out/staging_accounts.json
# (git-ignored) and never to the terminal. Refuses to run unless the stack says
# DEPLOYMENT_ENVIRONMENT=staging.
set -euo pipefail
ENV_FILE=${1:?usage: bootstrap.sh <staging env file>}
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
OUT="$ROOT/tests/e2e/out"; mkdir -p "$OUT"
dcs() { (cd "$ROOT" && docker compose -f docker-compose.prod.yml -f docker-compose.staging.yml --env-file "$ENV_FILE" "$@"); }

env_now=$(dcs exec -T backend printenv DEPLOYMENT_ENVIRONMENT | tr -d '\r')
[ "$env_now" = "staging" ] || { echo "STOP: backend DEPLOYMENT_ENVIRONMENT=$env_now, not staging"; exit 1; }

umask 077
if [ -f "$OUT/staging_accounts.json" ]; then  # re-run: keep the password of accounts already made
  PW=$(sed -E 's/.*"password": "([^"]+)".*/\1/' "$OUT/staging_accounts.json")
else
  PW=$(dcs exec -T backend python -c "import secrets; print('Stg-' + secrets.token_urlsafe(18))" | tr -d '\r')
  printf '{"password": "%s", "base": "https://bus-staging.localhost:28443"}\n' "$PW" > "$OUT/staging_accounts.json"
fi

dcs run --rm -T migrate python -m app.cli.create_organization --code stgb --name "STAGING Công ty B (kiểm thử)" || true
dcs run --rm -T migrate python -m app.cli.create_organization --code demo-staging --name "STAGING Nhà xe Demo" --demo || true
for org in default stgb demo-staging; do
  printf '%s\n' "$PW" | dcs run --rm -T backend python -m app.cli.create_user --organization "$org" \
    --email "stg.admin.$org@example.com" --full-name "STAGING Admin $org" --role ADMIN --password-stdin || true
done
echo "bootstrap done (accounts: $OUT/staging_accounts.json)"
