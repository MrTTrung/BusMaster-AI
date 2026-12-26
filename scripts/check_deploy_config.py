r"""STATIC consistency checks of the production deployment files (TASK 27).

Reads docker-compose.prod.yml, both Dockerfiles, the .dockerignore files, the Nginx
configuration, .env.example and the deployment documents, and checks that they agree.
Nothing is built, started or contacted: a PASS here is NOT a Docker/Nginx runtime test.

Usage (PyYAML is installed in the backend virtual environment):
    backend\.venv\Scripts\python.exe scripts\check_deploy_config.py [repo-root]
Exit code 0 when every check passes, 1 otherwise.
"""
import ipaddress, os, re, sys
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nginx_log_policy as nlp  # noqa: E402 - TASK 28C, sits next to this script

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok_n = fail_n = 0
def check(name, cond, detail=""):
    global ok_n, fail_n
    ok_n += bool(cond); fail_n += (not cond)
    print(f"{'PASS' if cond else 'FAIL'} {name}{' - ' + str(detail) if detail and not cond else ''}")
def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh:
        return fh.read()

compose_src = read("docker-compose.prod.yml")
c = yaml.safe_load(compose_src)
svc = c["services"]
check("compose: services db/backend/frontend/proxy + migrate tool", set(svc) == {"db", "backend", "frontend", "proxy", "migrate"}, set(svc))
check("compose: migrate only on demand (profile tools), backplane only, hardened",
      svc["migrate"].get("profiles") == ["tools"] and svc["migrate"]["networks"] == ["backplane"]
      and svc["migrate"].get("read_only") is True and svc["migrate"]["cap_drop"] == ["ALL"])
benv = svc["backend"]["environment"]
check("compose: backend connects as the runtime role, not the owner (RLS)",
      benv["POSTGRES_USER"].startswith("${APP_DB_USER:?") and benv["POSTGRES_PASSWORD"].startswith("${APP_DB_PASSWORD:?")
      and "POSTGRES_PASSWORD" not in str(benv.values()) and "APP_DB" not in str(svc["db"]["environment"]))
check("compose: only migrate gets the owner credentials besides db",
      [n for n in svc if "${POSTGRES_PASSWORD" in str(svc[n].get("environment", {}))] == ["db", "migrate"])
check("compose: only proxy publishes ports", [s for s in svc if "ports" in svc[s]] == ["proxy"])
check("compose: db only on internal backplane", svc["db"]["networks"] == ["backplane"] and c["networks"]["backplane"].get("internal") is True)
check("compose: pgdata volume external ai_smart_bus_pgdata", c["volumes"]["pgdata"] == {"external": True, "name": "ai_smart_bus_pgdata"})
check("compose: backend APP_ENV=production, 1 worker", svc["backend"]["environment"]["APP_ENV"] == "production" and svc["backend"]["environment"]["WEB_CONCURRENCY"] == "1")
check("compose: DEPLOYMENT_ENVIRONMENT defaults to production (SM-K-Q3)", all(svc[n]["environment"].get("DEPLOYMENT_ENVIRONMENT") == "${DEPLOYMENT_ENVIRONMENT:-production}" for n in ("backend", "migrate")))
check("compose: backend read_only + no-new-privileges + cap_drop ALL",
      svc["backend"].get("read_only") is True and "no-new-privileges:true" in svc["backend"]["security_opt"] and svc["backend"]["cap_drop"] == ["ALL"])
check("compose: no service runs alembic/migrations on start", not re.search(r"alembic|upgrade head", yaml.safe_dump(svc)))
check("compose: frontend build arg VITE_API_BASE_URL empty", svc["frontend"]["build"]["args"]["VITE_API_BASE_URL"] == "")
check("compose: no secret passed as frontend build arg", not any(k in str(svc["frontend"]["build"]["args"]) for k in ("SECRET_KEY", "PASSWORD", "AI_API_KEY")))
dep = svc["proxy"]["depends_on"]
check("compose: proxy waits for healthy backend+frontend", dep["backend"]["condition"] == dep["frontend"]["condition"] == "service_healthy")
check("compose: backend waits for healthy db", svc["backend"]["depends_on"]["db"]["condition"] == "service_healthy")
sub = ipaddress.ip_network("172.30.0.0/24"); pip = ipaddress.ip_address("172.30.0.10")
check("compose: default PROXY_IP inside default subnet and trusted by backend",
      pip in sub and "${PROXY_IP:-172.30.0.10}" in compose_src and svc["backend"]["environment"]["FORWARDED_ALLOW_IPS"] == "${PROXY_IP:-172.30.0.10}")

# Staging override (integration & staging validation): same stack, isolated.
class _ComposeLoader(yaml.SafeLoader):
    pass


for _tag in ("!override", "!reset"):  # Compose merge tags: read the value as written
    _ComposeLoader.add_constructor(_tag, lambda loader, node: (
        loader.construct_mapping(node) if isinstance(node, yaml.MappingNode)
        else loader.construct_sequence(node) if isinstance(node, yaml.SequenceNode)
        else loader.construct_scalar(node)))
staging_src = read("docker-compose.staging.yml")
st = yaml.load(staging_src, Loader=_ComposeLoader)
ssvc = st.get("services", {})
check("staging: own Compose project name", st.get("name") == "ai-smart-bus-staging" != c.get("name"))
check("staging: own external volume, never the production one",
      st["volumes"]["pgdata"] == {"external": True, "name": "ai_smart_bus_staging_pgdata"})
check("staging: DEPLOYMENT_ENVIRONMENT fixed to staging (not read from the env file)",
      all(ssvc[n]["environment"].get("DEPLOYMENT_ENVIRONMENT") == "staging" for n in ("backend", "migrate")))
check("staging: keeps APP_ENV, runtime role and images of the base file",
      not any(k in ssvc[n].get("environment", {}) for n in ("backend", "migrate", "proxy") for k in ("APP_ENV", "POSTGRES_USER", "POSTGRES_PASSWORD"))
      and not any("image" in s or "build" in s for s in (ssvc["backend"], ssvc["migrate"], ssvc["proxy"])))
check("staging: proxy only on 127.0.0.1", ssvc["proxy"]["ports"] and all(p.startswith("127.0.0.1:") for p in ssvc["proxy"]["ports"]))
check("staging: only backend/migrate/proxy adjusted, demo-activity added", set(ssvc) == {"backend", "migrate", "proxy", "demo-activity"})
act = ssvc["demo-activity"]
check("staging: demo-activity on demand, off by default, staging only",
      act["profiles"] == ["demo-activity"] and act["environment"]["DEMO_ACTIVITY_ENABLED"] == "${DEMO_ACTIVITY_ENABLED:-false}"
      and act["environment"]["DEPLOYMENT_ENVIRONMENT"] == "staging" and "DEMO_ACTIVITY" not in compose_src)
check("staging: demo-activity uses the runtime role, no port, no AI key, internal network, hardened",
      act["environment"]["POSTGRES_USER"].startswith("${APP_DB_USER:?") and act["environment"]["POSTGRES_PASSWORD"].startswith("${APP_DB_PASSWORD:?")
      and "AI_API_KEY" not in act["environment"] and "ports" not in act and act["networks"] == ["backplane"]
      and act["read_only"] is True and act["cap_drop"] == ["ALL"] and "no-new-privileges:true" in act["security_opt"])
check("public company selectable on staging only (production always serves default)",
      ssvc["backend"]["environment"].get("PUBLIC_ORGANIZATION_CODE") == "${PUBLIC_ORGANIZATION_CODE:-default}"
      and not any("PUBLIC_ORGANIZATION_CODE" in svc[n].get("environment", {}) for n in svc))
check("demo network selectable on staging only",
      ssvc["backend"]["environment"].get("DEMO_NETWORK_ORGANIZATION_CODES") == "${DEMO_NETWORK_ORGANIZATION_CODES:-}"
      and not any("DEMO_NETWORK_ORGANIZATION_CODES" in svc[n].get("environment", {}) for n in svc))
s_sub = ipaddress.ip_network("172.31.0.0/24"); s_pip = ipaddress.ip_address("172.31.0.10")
check("staging: own subnet, proxy address inside it and trusted by backend",
      s_pip in s_sub and not s_sub.overlaps(sub)
      and st["networks"]["backplane"]["ipam"]["config"][0]["subnet"] == "${BACKPLANE_SUBNET:-172.31.0.0/24}"
      and ssvc["proxy"]["networks"]["backplane"]["ipv4_address"] == "${PROXY_IP:-172.31.0.10}"
      and ssvc["backend"]["environment"]["FORWARDED_ALLOW_IPS"] == "${PROXY_IP:-172.31.0.10}")

vars_used = set(re.findall(r"\$\{([A-Z_][A-Z0-9_]*)", compose_src + staging_src))
env_example = read(".env.example")
documented = set(re.findall(r"^([A-Z_][A-Z0-9_]*)=", env_example, re.M))
check(f"env: all {len(vars_used)} compose variables are in .env.example", vars_used <= documented, vars_used - documented)
required = set(re.findall(r"\$\{([A-Z_][A-Z0-9_]*):\?", compose_src))
check("env: required (:?) variables have empty placeholders in .env.example",
      all(re.search(rf"^{v}=(\s*$|ai_smart_bus$|bus_app$)", env_example, re.M) for v in required), required)
check("env: APP_DB_USER differs from POSTGRES_USER and the group role",
      re.search(r"^APP_DB_USER=(\S+)", env_example, re.M).group(1) not in
      (re.search(r"^POSTGRES_USER=(\S+)", env_example, re.M).group(1), "bus_app_runtime"))
check("env: no real-looking secret in .env.example", not re.search(r"^(SECRET_KEY|POSTGRES_PASSWORD|APP_DB_PASSWORD|AI_API_KEY)=\S", env_example, re.M))

bdf = read("backend/Dockerfile"); fdf = read("frontend/Dockerfile")
for src in re.findall(r"^COPY (?:--chown=\S+ )?(?!--from)(\S+)", bdf, re.M):
    check(f"backend Dockerfile COPY source exists: {src}", os.path.exists(os.path.join(ROOT, "backend", src)))
for src in re.findall(r"^COPY (?:--chown=\S+ )?(?!--from)(\S+)(?: (\S+))? ", fdf, re.M):
    for s in src:
        if s and s not in (".", "./"):
            check(f"frontend Dockerfile COPY source exists: {s}", os.path.exists(os.path.join(ROOT, "frontend", s)))
check("backend image: non-root user, 1 worker, proxy headers, no alembic in CMD",
      "USER app" in bdf and '"--workers", "1"' in bdf and "--proxy-headers" in bdf and "alembic" not in bdf.split("CMD", 1)[1])
check("backend image: EXPOSE 8000 matches nginx upstream", "EXPOSE 8000" in bdf)
check("frontend image: EXPOSE 8080 matches nginx upstream", "EXPOSE 8080" in fdf)
for di, must in (("backend/.dockerignore", [".env", ".venv", "tests"]), ("frontend/.dockerignore", [".env", "node_modules", "dist"])):
    lines = [l.strip() for l in read(di).splitlines()]
    check(f"{di} excludes {must}", all(any(l.startswith(m) or l == m + "*" or l.startswith(m + ".") or l == m for l in lines) for m in must))

tpl = read("deploy/nginx/templates/default.conf.template")
check("nginx: template only envsubst variables provided to proxy (DOMAIN, HSTS_MAX_AGE)",
      set(re.findall(r"\$\{([A-Z_]+)\}", tpl)) == {"DOMAIN", "HSTS_MAX_AGE"} and {"DOMAIN", "HSTS_MAX_AGE"} <= set(svc["proxy"]["environment"]))
check("nginx: upstreams match compose service names/ports", "http://backend:8000" in tpl and "http://frontend:8080" in tpl)
for inc in re.findall(r"include\s+/etc/nginx/snippets/(\S+);", tpl):
    check(f"nginx: included snippet exists: {inc}", os.path.exists(os.path.join(ROOT, "deploy/nginx/snippets", inc)))
check("nginx: listens 8080/8443 as published by compose", "listen 8080" in tpl and "listen 8443" in tpl and
      svc["proxy"]["ports"] == ["${HTTP_PORT:-80}:8080", "${HTTPS_PORT:-443}:8443"])
check("nginx: certificate paths match the compose mount", "/etc/nginx/certs/fullchain.pem" in tpl and "/etc/nginx/certs/privkey.pem" in tpl)
check("nginx: health endpoint used by compose healthcheck exists", "8081" in tpl and "/nginx-health" in tpl)
check("nginx: API docs blocked", re.search(r"docs\|redoc\|openapi", tpl) is not None)
check("nginx: X-Forwarded-For overwritten with $remote_addr", "proxy_set_header X-Forwarded-For $remote_addr" in tpl)
# TASK 28/28C: Nginx error messages quote the request line with its query string, and
# default access log formats write $request and $http_referer. Checked on the parsed
# configuration (scripts/nginx_log_policy.py): comments are not directives.
ngx = read("deploy/nginx/nginx.conf")
spa = read("frontend/docker/nginx-spa.conf")
try:
    ngx_t, tpl_t, spa_t = nlp.parse(ngx), nlp.parse(tpl), nlp.parse(spa)
    parsed = True
except nlp.ParseError as exc:
    parsed = False
    check("nginx: proxy and frontend configuration parse", False, exc)
if parsed:
    for label, tree, minimum in (("proxy site template", tpl_t, 8), ("frontend nginx-spa.conf", spa_t, 5)):
        n_loc, probs = nlp.location_error_log_problems(tree)
        check(f"nginx: every location in {label} has exactly one error_log at crit/alert/emerg ({n_loc} locations)",
              n_loc >= minimum and not probs, probs or f"only {n_loc} locations found")
    proxy_formats, p1 = nlp.log_format_problems(ngx_t + tpl_t)
    spa_formats, p2 = nlp.log_format_problems(spa_t)
    check("nginx: no log_format uses query, Referer, body, cookie or Authorization variables",
          proxy_formats and spa_formats and not p1 + p2, p1 + p2)
    check("nginx: every access_log uses a checked format (none falls back to 'combined')",
          not nlp.access_log_problems(ngx_t + tpl_t, proxy_formats) + nlp.access_log_problems(spa_t, spa_formats),
          nlp.access_log_problems(ngx_t + tpl_t, proxy_formats) + nlp.access_log_problems(spa_t, spa_formats))
    check("nginx: frontend server sets its own access_log (the image default 'main' writes $request)",
          not nlp.servers_without_access_log(spa_t), nlp.servers_without_access_log(spa_t))
    main_fmt = [a for d, _ in nlp.walk(ngx_t) if d.name == "access_log" for a in d.args[1:2]]
    check("nginx: proxy access log format records the upstream outcome ($upstream_status)",
          main_fmt and all("upstream_status" in proxy_formats.get(f, []) for f in main_fmt), main_fmt)
hc = read("backend/docker/healthcheck.py")
check("backend healthcheck requires database connected", "connected" in hc)

docs = {p: read(p) for p in ("docs/deployment/PRODUCTION_DEPLOYMENT.md", "docs/deployment/DATABASE_BACKUP_RESTORE.md",
                             "docs/deployment/HTTPS_TLS.md", "docs/deployment/PRODUCTION_CONFIGURATION.md")}
for p, text in docs.items():
    refs = set(re.findall(r"`((?:scripts|backend|frontend|deploy|docs)/[A-Za-z0-9_./-]+)`", text))
    missing = [r for r in refs if not os.path.exists(os.path.join(ROOT, r)) and r not in ("backend/.env", "frontend/.env")]  # local, git-ignored dev files
    check(f"docs: repo paths referenced in {os.path.basename(p)} exist ({len(refs)})", not missing, missing)
dd = docs["docs/deployment/PRODUCTION_DEPLOYMENT.md"]
check("docs: deployment marks Docker/HTTPS/rollback NOT TESTED", dd.count("NOT TESTED") >= 3)
check("docs: alembic downgrade not the default rollback", "Không dùng làm phương án mặc định" in dd or "không dùng làm phương án mặc định" in dd.lower())
print(f"\nSTATIC CHECKS: {ok_n} PASS, {fail_n} FAIL")
sys.exit(1 if fail_n else 0)
