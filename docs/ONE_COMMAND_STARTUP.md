# AI SMART BUS – One-command startup

Start the whole local stack (FastAPI backend and Vite frontend) with one PowerShell command, then stop it with one command. The scripts are plain PowerShell (Windows PowerShell 5.1 or PowerShell 7). No npm package was added and nothing else in the project changed.

## Commands

From the repository root:

```powershell
.\start.ps1               # check, start backend + frontend, open the browser, stream logs; Ctrl+C stops both
.\start.ps1 -Detach       # same, but return to the prompt and keep running in the background
.\start.ps1 -NoBrowser    # do not open the browser
.\stop.ps1                # stop what start.ps1 started (works for both modes)
```

If PowerShell refuses to run local scripts, either run `powershell -ExecutionPolicy Bypass -File .\start.ps1` for one run, or allow local scripts for your user with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. The scripts do not change the policy themselves.

Then open http://127.0.0.1:3000. API docs are at http://127.0.0.1:8000/api/v1/docs.

## Prerequisites (one-time; the script checks them but never installs anything)
| Item | Expected | If missing |
|---|---|---|
| Node.js + npm | in `PATH` | Install Node.js LTS |
| Backend virtual environment | `backend\.venv\Scripts\python.exe` with fastapi, uvicorn, sqlalchemy, alembic | `cd backend; python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt` |
| Frontend dependencies | `frontend\node_modules\vite` | `cd frontend; npm ci` |
| Backend configuration | `backend\.env` (valid `SECRET_KEY` of 32+ characters, PostgreSQL settings) | Copy `backend\.env.example` and fill it in |
| PostgreSQL | running and reachable with the `.env` settings | Start the PostgreSQL Windows service |
| Database schema | at the latest Alembic revision | `cd backend; .\.venv\Scripts\alembic upgrade head` (run it yourself when allowed; the script only warns) |

## What `start.ps1` does
1. **Duplicate guard.** If `logs\.devstack.json` lists processes that are still alive (same PID and same start time), it says the system is already running, opens the browser and exits. Nothing is started twice. If a previous run left a partly stopped stack, it stops only those recorded processes first.
2. **Tool checks.** Checks `node` and `npm`, the backend venv Python and its libraries, and `frontend\node_modules`.
3. **Configuration check.** Loads the backend settings with the venv Python. On error it prints only the field name and the reason, never the value. It warns if the terminal has environment variables that override `.env` (`DATABASE_URL`, `SECRET_KEY`, `AI_PROVIDER`, `AI_API_KEY`, `APP_ENV`).
4. **PostgreSQL check.** Runs `SELECT 1` with a 5-second timeout and prints host, port and database name, without user or password. It also compares the database revision with the Alembic head and only warns if they differ: **no migration is run.**
5. **Port check.** If port 8000 or 3000 is already taken by a process it did not start, it stops with the PID and name of that process and **does not kill it**.
6. **Backend.** `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend\` writes to `logs\backend.log`. The script waits, up to 60 s, until `GET /api/v1/health` returns `status: ok` **and** `database: connected`.
7. **Frontend.** `node node_modules\vite\bin\vite.js --strictPort` from `frontend\` (the same Vite config as `npm run dev`: 127.0.0.1:3000, proxy `/api` → 8000) writes to `logs\frontend.log`. The script waits, up to 90 s, for `GET /` = 200.
8. **Frontend → backend check.** `GET http://127.0.0.1:3000/api/v1/health` through the Vite proxy must return `status: ok`.
9. **Ready.** The script records all child processes in `logs\.devstack.json`, prints the URLs and opens the browser.
10. **Foreground mode.** It streams both logs with `[BE]` and `[FE]` prefixes. It stops when:
    - you press **Ctrl+C**, which stops both services;
    - one service exits, which prints the error and the end of its log, then stops the other;
    - `stop.ps1` is run from another terminal.

If any step fails, the script prints `LOI:` with the reason and what to do, stops anything it had already started, and exits with code 1. It never reports success after a failed step.

The scripts never run migrations, never create accounts, never seed or delete data, never edit `.env`, never install packages, and never change the CORS, API URL or database settings.

## Process structure
```
start.ps1 (PowerShell, your console)
├── cmd.exe  (hidden console; writes logs\backend.log)
│   └── backend\.venv\Scripts\python.exe   (venv launcher)
│       └── python.exe -m uvicorn app.main:app   :8000
└── cmd.exe  (hidden console; writes logs\frontend.log)
    └── node.exe vite.js --strictPort          :3000
        └── esbuild.exe
```

The services run in their own hidden consoles. So Ctrl+C reaches only `start.ps1`, which then stops them in order.

`logs\.devstack.json` stores, for each service, the root PID, the start time and the PIDs of its child processes. `stop.ps1` stops a process only when **both** its PID and its start time match, so a PID that Windows later reuses for another program is never touched. It stops children first, then the root, and it never stops by port number.

PostgreSQL is a Windows service and is never started or stopped by these scripts. When the backend stops, PostgreSQL ends that backend's own connection processes, as it does for any client that disconnects.

## Logs
- `logs\backend.log` and `logs\frontend.log` hold the current run. The previous run is kept as `*.prev.log`.
- `logs\` is in `.gitignore`; logs and the state file are never committed.
- The application logs contain no secrets: uvicorn access lines hold method, path and status only. Settings are validated before the backend starts, so a configuration error is reported by field name rather than as a traceback with values. Lines shown on the console are filtered once more: database URL passwords, `input_value=…`, `*_KEY` / `PASSWORD` / `TOKEN` values and `Bearer` tokens are masked.

## Test results (2026-12-22, Windows 11, Windows PowerShell 5.1, Node 26.13.0, Python 3.11.9, PostgreSQL 18 service)
| # | Test | Result |
|---|---|---|
| 1 | `start.ps1` while ports 8000/3000 were taken by other processes | Refused with PID and name; nothing killed; exit 1 |
| 2 | `start.ps1` on free ports | All checks OK. Backend ready (`database: connected`, dev DB `ai_smart_bus`); frontend ready; proxy OK |
| 3 | Frontend reaches backend | `GET :3000/api/v1/health` through the proxy → `ok` |
| 4 | Login page | `/login` and `/` rendered in headless Chrome at 1366 and 375 px; 0 console errors |
| 5 | `start.ps1` a second time while running | "He thong da chay san ... Khong khoi dong them", exit 0; still exactly one backend and one frontend |
| 6 | Real Ctrl+C (console control event) to the running `start.ps1` | All 8 recorded processes stopped; ports 8000 and 3000 free; state file removed |
| 7 | Start again after Ctrl+C (`-Detach`) | Ready again; health `connected`; `/login` HTTP 200 |
| 8 | `stop.ps1` | Backend (3 processes) and frontend (4 processes) stopped; ports free; no uvicorn/vite left; PostgreSQL service still Running, main process untouched |
| 9 | `stop.ps1` with nothing running | Says nothing is recorded; stops nothing |
| 10 | `stop.ps1` while a foreground `start.ps1` is open | Services stop; the foreground window ends with "He thong da duoc dung bang stop.ps1" (not an error) |
| 11 | PostgreSQL unreachable (`DATABASE_URL` overridden to port 5999 in that terminal only) | `LOI: Khong ket noi duoc PostgreSQL (host/port/db: 127.0.0.1 5999 nodb).`, with the driver message and no password; nothing started; exit 1 |
| 12 | Secret scan of all log files | 0 occurrences of the `.env` values of `SECRET_KEY`, `POSTGRES_PASSWORD`, `AI_API_KEY` |

**Login on the DEV database was not tested.** The DEV accounts' passwords are not known to the tester, and every login attempt writes an audit-log row to the DEV database (D-16), which was not to be modified. The login flow itself is covered by the browser suites on the test database.

## Known environment limits
- The backend runs against the database named in `backend\.env` (today the DEV database `ai_smart_bus`). An environment variable `DATABASE_URL` in your terminal overrides it; the script warns when that happens.
- `backend\.env` contains a real `AI_API_KEY`. Starting the stack makes no AI call, but using the AI screens in the started app will call the provider.
- Vite is started with `--strictPort`. If port 3000 is taken it fails clearly instead of moving to another port.
- Messages are written without Vietnamese diacritics, so they display correctly in every Windows console code page.
