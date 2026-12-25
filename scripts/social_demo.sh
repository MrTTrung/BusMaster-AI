#!/usr/bin/env bash
# Social DEMO data on the STAGING stack (docs/enterprise/SOCIAL_DEMO.md).
#
#   scripts/social_demo.sh <staging env file> seed [--dry-run] [--report]
#   scripts/social_demo.sh <staging env file> report
#   scripts/social_demo.sh <staging env file> reset [--dry-run]
#
# Always uses docker-compose.staging.yml, so it cannot reach the production database.
# The shared demo password is generated once into tests/e2e/out/ (ignored by Git), passed
# to the container on stdin, and never printed.
set -euo pipefail
cd "$(dirname "$0")/.."
env_file=${1:?env file}; action=${2:?seed, report or reset}; shift 2
case "$action" in seed | report | reset) ;; *) echo "seed, report or reset" >&2; exit 2 ;; esac
database=$(sed -n 's/^POSTGRES_DB=//p' "$env_file" | tr -d "\r\"'" | tail -1)
cli() {
  docker compose -f docker-compose.prod.yml -f docker-compose.staging.yml --env-file "$env_file" \
    run --rm -T migrate python -m app.cli.seed_social_demo "$action" --confirm-database "$database" "$@"
}
if [ "$action" != seed ]; then cli "$@" </dev/null; exit; fi
password_file=tests/e2e/out/social-demo.password
if [ ! -s "$password_file" ]; then
  mkdir -p "$(dirname "$password_file")"
  (umask 077; printf 'Demo-%s\n' "$(head -c 18 /dev/urandom | base64 | tr '+/' '-_')" >"$password_file")
  echo "Mật khẩu demo: xem tệp $password_file (không in ra màn hình)."
fi
cli --password-stdin "$@" <"$password_file"
