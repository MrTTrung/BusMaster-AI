"""STAGING proxy/HTTPS/security smoke test (integration & staging validation).

Adapted from the TASK 28 Docker runtime smoke test. Every request goes through the real
Nginx proxy container of the staging Compose project on 127.0.0.1 with SNI and Host
"bus-staging.localhost" and the staging certificate. Only test data is written
(example.com e-mail). Also checks that no staging secret appears in any container log.

Usage: python -I tests/e2e/staging/staging_smoke.py <staging dir with certs/> <staging env file> [tag]
"""

import http.client
import json
import secrets
import socket
import ssl
import subprocess
import sys
import time

T = sys.argv[1]
ENV_FILE = sys.argv[2]
TAG = sys.argv[3] if len(sys.argv) > 3 else "run"
HOST = "bus-staging.localhost"
HTTP_PORT, HTTPS_PORT = 28080, 28443
DOCKER = "docker"
PROJECT = "ai-smart-bus-staging"
OUT = __import__("pathlib").Path(__file__).resolve().parents[1] / "out"
OUT.mkdir(exist_ok=True)
ACCOUNT_FILE = OUT / "staging_smoke_account.json"  # test account, reused across restarts

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


def ctx(min_v=None, max_v=None):
    c = ssl.create_default_context(cafile=f"{T}/certs/fullchain.pem")
    if min_v:
        c.minimum_version = min_v
    if max_v:
        c.maximum_version = max_v
    return c


class Conn(http.client.HTTPSConnection):
    """HTTPS to 127.0.0.1 while presenting SNI/Host HOST."""

    def __init__(self, sni=HOST, context=None):
        super().__init__(sni, HTTPS_PORT, context=context or ctx(), timeout=30)
        self._sni = sni

    def connect(self):
        sock = socket.create_connection(("127.0.0.1", HTTPS_PORT), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self._sni)


def req(method, path, body=None, headers=None, raw=None):
    c = Conn()
    h = {"Host": HOST, **(headers or {})}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if body is not None:
        h["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    payload = r.read()
    c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, payload


def http_plain(path, host):
    c = http.client.HTTPConnection("127.0.0.1", HTTP_PORT, timeout=10)
    try:
        c.request("GET", path, headers={"Host": host})
        r = c.getresponse()
        r.read()
        return r.status, r.getheader("Location")
    except (http.client.RemoteDisconnected, ConnectionResetError):
        return "closed", None
    finally:
        c.close()


def docker_logs(service, since=None):
    cmd = [DOCKER, "logs", f"{PROJECT}-{service}-1"]
    if since:
        cmd += ["--since", since]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout + p.stderr


def tls_handshake(sni, min_v=None, max_v=None):
    try:
        with socket.create_connection(("127.0.0.1", HTTPS_PORT), 10) as s:
            with ctx(min_v, max_v).wrap_socket(s, server_hostname=sni) as t:
                return t.version()
    except (ssl.SSLError, ConnectionResetError, OSError) as e:
        return f"refused:{type(e).__name__}"


start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 2))

# ---------------------------------------------------------------- HTTP edge
st, loc = http_plain("/", "unknown.example")
check("HTTP unknown Host is closed without response (444)", st == "closed", st)
st, loc = http_plain("/bookings?x=1", HOST)
check("HTTP known Host -> 301 to https://DOMAIN (not client Host)", st == 301 and loc == f"https://{HOST}/bookings?x=1", f"{st} {loc}")
st, loc = http_plain("/.well-known/acme-challenge/stg-token", HOST)
check("ACME challenge file served over HTTP", st == 200, st)

# ---------------------------------------------------------------- TLS
check("TLS unknown SNI rejected (ssl_reject_handshake)", tls_handshake("unknown.example").startswith("refused"), tls_handshake("unknown.example"))
v12 = tls_handshake(HOST, ssl.TLSVersion.TLSv1_2, ssl.TLSVersion.TLSv1_2)
v13 = tls_handshake(HOST, ssl.TLSVersion.TLSv1_3, ssl.TLSVersion.TLSv1_3)
check("TLS 1.2 accepted", v12 == "TLSv1.2", v12)
check("TLS 1.3 accepted", v13 == "TLSv1.3", v13)
try:
    c11 = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    c11.load_verify_locations(f"{T}/certs/fullchain.pem")
    c11.minimum_version = ssl.TLSVersion.TLSv1
    c11.maximum_version = ssl.TLSVersion.TLSv1_1
    c11.set_ciphers("ALL:@SECLEVEL=0")
    with socket.create_connection(("127.0.0.1", HTTPS_PORT), 10) as s, c11.wrap_socket(s, server_hostname=HOST) as t:
        v11 = t.version()
except (ssl.SSLError, OSError) as e:
    v11 = f"refused:{type(e).__name__}"
check("TLS 1.1 refused", v11.startswith("refused"), v11)

# ---------------------------------------------------------------- frontend via proxy
st, h, body = req("GET", "/")
check("GET / -> 200 HTML app shell", st == 200 and b'<div id="root">' in body, st)
expect = {
    "content-security-policy": "default-src 'self'",
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "microphone=(self)",
    "cross-origin-opener-policy": "same-origin",
    "strict-transport-security": "max-age=300",
}
missing = [k for k, v in expect.items() if v not in h.get(k, "")]
check("security headers present on HTTPS (CSP, XFO, nosniff, RP, PP, COOP, HSTS=300)", not missing, missing)
check("Server header has no version", "server" not in h or h["server"].strip().lower() == "nginx", h.get("server"))
check("index.html Cache-Control no-cache", h.get("cache-control") == "no-cache", h.get("cache-control"))
asset = body.decode().split('src="/assets/')[1].split('"')[0]
st, h2, _ = req("GET", f"/assets/{asset}")
check("hashed JS asset 200, immutable cache, JS content-type", st == 200 and "immutable" in h2.get("cache-control", "") and "javascript" in h2.get("content-type", ""), f"{st} {h2.get('content-type')}")
missing2 = [k for k in ("content-security-policy", "strict-transport-security") if k not in h2]
check("security headers also on static assets", not missing2, missing2)
st, _, body = req("GET", "/bookings")
check("SPA route /bookings -> 200 index.html", st == 200 and b'<div id="root">' in body, st)
st, _, _ = req("GET", "/missing-file.js")
check("missing file with extension -> 404 (no SPA fallback)", st == 404, st)

# ---------------------------------------------------------------- API via proxy
st, h, body = req("GET", "/api/v1/health")
j = json.loads(body or b"{}")
check("GET /api/v1/health -> 200 status ok, database connected", st == 200 and j.get("status") == "ok" and j.get("database") == "connected", f"{st} {j}")
for p in ("/api/v1/docs", "/api/v1/redoc", "/api/v1/openapi.json", "/docs"):
    st, _, _ = req("GET", p)
    check(f"API docs hidden: {p} -> 404", st == 404, st)
st, _, _ = req("GET", "/api/v1/customers")
check("protected endpoint without token -> 401", st == 401, st)

# CORS (backend policy, through proxy)
st, h, _ = req("OPTIONS", "/api/v1/auth/login", headers={"Origin": f"https://{HOST}", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
check("CORS preflight from https://DOMAIN allowed", st == 200 and h.get("access-control-allow-origin") == f"https://{HOST}", f"{st} {h.get('access-control-allow-origin')}")
st, h, _ = req("OPTIONS", "/api/v1/auth/login", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
check("CORS preflight from foreign origin not allowed", h.get("access-control-allow-origin") is None, f"{st} {h.get('access-control-allow-origin')}")

# ---------------------------------------------------------------- auth flow (fake account)
try:
    acct = json.load(open(ACCOUNT_FILE, encoding="utf-8"))
    created_now = False
except FileNotFoundError:
    acct = {"email": f"stg.smoke.{secrets.token_hex(3)}@example.com", "password": "Stg-Smoke-" + secrets.token_urlsafe(12) + "-9a",
            "phone": "09990" + str(secrets.randbelow(10**5)).zfill(5), "full_name": "STAGING Smoke"}
    st, _, body = req("POST", "/api/v1/auth/register", body=acct)
    check("register fake customer -> 201", st == 201, f"{st} {body[:200]!r}")
    json.dump(acct, open(ACCOUNT_FILE, "w", encoding="utf-8"))
    created_now = True
st, _, body = req("POST", "/api/v1/auth/login", body={"email": acct["email"], "password": acct["password"]})
tok = json.loads(body).get("access_token") if st == 200 else None
check("login fake customer -> 200 with token" + ("" if created_now else " (account created before restart)"), st == 200 and tok, st)
st, _, body = req("GET", "/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
me = json.loads(body or b"{}")
check("GET /auth/me -> 200, role customer", st == 200 and str(me.get("role", "")).lower() == "customer", f"{st} {me.get('role')}")
st, _, _ = req("GET", "/api/v1/customers", headers={"Authorization": f"Bearer {tok}"})
check("customer on staff endpoint -> 403 (RBAC)", st == 403, st)
st, _, _ = req("POST", "/api/v1/auth/login", body={"email": acct["email"], "password": "wrong-password-STG"})
check("login wrong password -> 401", st == 401, st)
st, _, _ = req("POST", "/api/v1/auth/login", body={"email": acct["email"], "password": "x", "role": "admin"})
check("login with smuggled field -> 422", st == 422, st)
st, _, _ = req("GET", "/api/v1/ai/copilot/capabilities", headers={"Authorization": f"Bearer {tok}"})
check("no HTTP 500 on an AI endpoint with AI disabled (status < 500)", st < 500, st)

# body size limit (proxy)
st, _, _ = req("POST", "/api/v1/auth/login", raw=b"x" * (13 * 1024 * 1024), headers={"Content-Type": "application/json"})
check("13 MB body -> 413 at proxy (client_max_body_size 12m)", st == 413, st)

# ---------------------------------------------------------------- logs: query string, headers, XFF
sentinel_q = f"stg-query-sentinel-{secrets.token_hex(4)}"
sentinel_xff = "203.0.113.77"
st, _, _ = req("GET", f"/api/v1/customers?search={sentinel_q}&phone=0999{sentinel_q[-4:]}", headers={"Authorization": f"Bearer {tok}", "X-Forwarded-For": sentinel_xff, "Cookie": f"sid={sentinel_q}-cookie"})
time.sleep(1)
proxy_log, backend_log = docker_logs("proxy", start), docker_logs("backend", start)
check("query string not in proxy access log", sentinel_q not in proxy_log)
check("query string not in backend access log", sentinel_q not in backend_log)
check("bearer token not in any log", tok[-24:] not in proxy_log + backend_log)
check("client-supplied X-Forwarded-For not trusted (not in backend log)", sentinel_xff not in backend_log)
line = [l for l in backend_log.splitlines() if '"GET /api/v1/customers HTTP/1.1" 403' in l]
check("backend log still has method, path, status and a client address", bool(line), "no line")
if line:
    print("     backend line:", line[-1].strip()[:140])
pline = [l for l in proxy_log.splitlines() if "/api/v1/customers" in l and " 403 " in l]
if pline:
    print("     proxy line  :", pline[-1].strip()[:160])

secrets_ = [line.split("=", 1)[1].strip() for line in open(ENV_FILE, encoding="utf-8")
            if line.split("=", 1)[0] in ("POSTGRES_PASSWORD", "APP_DB_PASSWORD", "SECRET_KEY") and "=" in line]
all_logs = "".join(docker_logs(s) for s in ("db", "backend", "frontend", "proxy"))
check(f"no staging secret ({len(secrets_)}) in any container log", secrets_ and not any(v and v in all_logs for v in secrets_))

passed = sum(ok for _, ok in results)
print(f"\nSMOKE {TAG}: {passed}/{len(results)} PASS")
json.dump({"tag": TAG, "passed": passed, "total": len(results), "results": results}, open(OUT / f"staging_smoke_{TAG}.json", "w"), indent=1)
sys.exit(0 if passed == len(results) else 1)
