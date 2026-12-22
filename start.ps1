<#
.SYNOPSIS
  Starts the whole AI SMART BUS stack (FastAPI backend + Vite frontend) with one command.

.DESCRIPTION
  1. Checks Node.js/npm, the backend virtual environment, frontend dependencies
     and backend\.env (presence and validity, never printing values).
  2. Checks that PostgreSQL accepts a connection (SELECT 1). Warns, without
     acting, if the database is not at the latest Alembic revision.
  3. Starts the backend and waits for /api/v1/health (status ok, database connected).
  4. Starts Vite and waits for the page and for the /api proxy to reach the backend.
  5. Opens http://127.0.0.1:3000 and streams both logs until Ctrl+C,
     which stops the two services (and only them).

  It never runs migrations, never creates accounts, never seeds or deletes data,
  never installs packages and never edits .env files.

.EXAMPLE
  .\start.ps1             # start, open the browser, stream logs; Ctrl+C stops
  .\start.ps1 -Detach     # start and return; stop later with .\stop.ps1
  .\start.ps1 -NoBrowser  # do not open the browser
#>
[CmdletBinding()]
param(
    [switch]$Detach,
    [switch]$NoBrowser,
    [int]$BackendTimeoutSec = 60,
    [int]$FrontendTimeoutSec = 90
)

# Continue: under 'Stop', Windows PowerShell 5.1 turns any stderr line of a native
# program (python, node) into a terminating error. Cmdlets that must fail use -ErrorAction Stop.
$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'
$LogDir = Join-Path $Root 'logs'
$StateFile = Join-Path $LogDir '.devstack.json'
$BackendLog = Join-Path $LogDir 'backend.log'
$FrontendLog = Join-Path $LogDir 'frontend.log'
$VenvPython = Join-Path $Backend '.venv\Scripts\python.exe'
$ViteBin = Join-Path $Frontend 'node_modules\vite\bin\vite.js'
$BackendPort = 8000
$FrontendPort = 3000
$BackendHealth = "http://127.0.0.1:$BackendPort/api/v1/health"
$FrontendUrl = "http://127.0.0.1:$FrontendPort"

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "    !!  $Text" -ForegroundColor Yellow }
function Stop-WithError([string]$Text, [string[]]$Hints) {
    Write-Host ''
    Write-Host "LOI: $Text" -ForegroundColor Red
    foreach ($h in $Hints) { Write-Host "  - $h" -ForegroundColor Yellow }
    exit 1
}

# Hide anything that looks like a secret before printing log lines to the console.
function Hide-Secrets([string]$Line) {
    $Line = $Line -replace '(postgres(?:ql)?(?:\+\w+)?://[^:/@\s]+:)[^@\s]+@', '$1***@'
    $Line = $Line -replace "(input_value=)('[^']*'|\S+)", '$1***'
    $Line = $Line -replace '(?i)((?:SECRET_KEY|PASSWORD|API_KEY|TOKEN)\S*\s*[=:]\s*)\S+', '$1***'
    $Line = $Line -replace '(?i)(Bearer\s+)[A-Za-z0-9\-_\.]+', '$1***'
    return $Line
}

function Get-PortOwner([int]$Port) {
    $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $c) { return $null }
    $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
    $name = '?'; if ($p) { $name = $p.ProcessName }
    return [pscustomobject]@{ Pid = $c.OwningProcess; Name = $name }
}

function Get-StartTicks([int]$ProcessId) {
    try { return (Get-Process -Id $ProcessId -ErrorAction Stop).StartTime.ToUniversalTime().Ticks } catch { return $null }
}

function Test-Alive($Entry) {
    $t = Get-StartTicks $Entry.pid
    return ($null -ne $t) -and ([math]::Abs($t - [long]$Entry.startTicks) -lt 20000000)
}

function Get-DescendantEntries([int]$ParentId) {
    $all = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId)
    $found = @(); $queue = New-Object System.Collections.Generic.Queue[int]; $queue.Enqueue($ParentId)
    while ($queue.Count -gt 0) {
        $cur = $queue.Dequeue()
        foreach ($p in $all) {
            if ($p.ParentProcessId -eq $cur -and $p.ProcessId -ne $ParentId) {
                $ticks = Get-StartTicks $p.ProcessId
                if ($null -ne $ticks) { $found += [pscustomobject]@{ pid = [int]$p.ProcessId; startTicks = $ticks }; $queue.Enqueue([int]$p.ProcessId) }
            }
        }
    }
    return $found
}

function Save-State($Services) {
    $state = [pscustomobject]@{ startedAt = (Get-Date).ToString('o'); launcherPid = $PID; services = $Services }
    $state | ConvertTo-Json -Depth 5 | Set-Content -Path $StateFile -Encoding UTF8
}

function Show-LogTail([string]$Path, [int]$Lines = 25) {
    if (Test-Path $Path) {
        Write-Host "---- $([IO.Path]::GetFileName($Path)) (cuoi) ----" -ForegroundColor DarkGray
        Get-Content $Path -Tail $Lines | ForEach-Object { Write-Host (Hide-Secrets $_) }
        Write-Host '----' -ForegroundColor DarkGray
    }
}

function Start-DevProcess([string]$Name, [string]$WorkDir, [string]$CommandLine, [string]$LogPath, [int]$Port) {
    if (Test-Path $LogPath) { Move-Item $LogPath ($LogPath -replace '\.log$', '.prev.log') -Force }
    # cmd.exe writes stdout and stderr into one log file; hidden window so the
    # child is not attached to this console (Ctrl+C is handled here, not by it).
    $cmdArgs = '/d /s /c "' + $CommandLine + ' > "' + $LogPath + '" 2>&1"'
    $p = Start-Process -FilePath $env:ComSpec -ArgumentList $cmdArgs -WorkingDirectory $WorkDir -WindowStyle Hidden -PassThru
    return [pscustomobject]@{ name = $Name; pid = $p.Id; startTicks = $p.StartTime.ToUniversalTime().Ticks; port = $Port; log = $LogPath; children = @() }
}

function Invoke-Stop { & (Join-Path $Root 'stop.ps1') -Quiet }

# ---------------------------------------------------------------------------
Write-Host ''
Write-Host 'AI SMART BUS - khoi dong mot lenh' -ForegroundColor White
Write-Host ''

# 0. Already running? (no duplicate processes)
if (Test-Path $StateFile) {
    $old = Get-Content $StateFile -Raw | ConvertFrom-Json
    $alive = @(@($old.services) | Where-Object { Test-Alive $_ })
    if ($alive.Count -eq @($old.services).Count -and $alive.Count -gt 0) {
        Write-Ok "He thong da chay san (PID backend $($old.services[0].pid), frontend $($old.services[1].pid)). Khong khoi dong them."
        Write-Host "    Frontend: $FrontendUrl   Backend: http://127.0.0.1:$BackendPort"
        Write-Host '    Dung bang: .\stop.ps1'
        if (-not $NoBrowser) { Start-Process $FrontendUrl }
        exit 0
    }
    Write-Warn 'Phat hien lan chay truoc chua dung hoan toan; don dep cac tien trinh do start.ps1 tao.'
    Invoke-Stop
}

# 1. Tools
Write-Step 'Kiem tra Node.js va npm'
$node = Get-Command node -ErrorAction SilentlyContinue
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $node) { Stop-WithError 'Khong tim thay Node.js trong PATH.' @('Cai Node.js LTS roi mo lai terminal.') }
if (-not $npm) { Stop-WithError 'Khong tim thay npm trong PATH.' @('npm di kem Node.js; kiem tra lai cai dat Node.js.') }
Write-Ok ("node {0}, npm {1}" -f (& node --version), (& npm --version 2>$null))

Write-Step 'Kiem tra Python (moi truong ao cua backend)'
if (-not (Test-Path $VenvPython)) {
    Stop-WithError "Khong tim thay $VenvPython" @('cd backend', 'python -m venv .venv', '.\.venv\Scripts\pip install -r requirements.txt')
}
$pyVersion = & $VenvPython --version 2>&1
& $VenvPython -c "import fastapi, uvicorn, sqlalchemy, alembic" 2>$null
if ($LASTEXITCODE -ne 0) { Stop-WithError 'Moi truong ao thieu thu vien backend (fastapi/uvicorn/sqlalchemy/alembic).' @('cd backend', '.\.venv\Scripts\pip install -r requirements.txt') }
Write-Ok "$pyVersion, thu vien backend day du"

Write-Step 'Kiem tra thu vien frontend'
if (-not (Test-Path $ViteBin)) { Stop-WithError 'frontend\node_modules chua duoc cai (khong thay vite).' @('cd frontend', 'npm ci') }
Write-Ok 'frontend\node_modules co vite'

# 2. Configuration (names only, never values)
Write-Step 'Kiem tra cau hinh backend\.env'
$envFile = Join-Path $Backend '.env'
if (-not (Test-Path $envFile)) { Stop-WithError 'Thieu backend\.env' @('copy backend\.env.example backend\.env', 'Dien thong tin PostgreSQL va SECRET_KEY (>= 32 ky tu).') }
$overrides = @('DATABASE_URL', 'SECRET_KEY', 'AI_PROVIDER', 'AI_API_KEY', 'APP_ENV') | Where-Object { Test-Path "Env:$_" }
if ($overrides) { Write-Warn ("Bien moi truong cua terminal se ghi de .env: {0}" -f ($overrides -join ', ')) }

# Validates settings and connects to PostgreSQL. Prints field names, host,
# port and database name only; never a password, key or full URL.
$preflight = @'
import sys
try:
    from app.core.config import settings
except Exception as exc:
    errors = getattr(exc, "errors", None)
    if callable(errors):
        for err in exc.errors():
            print("CONFIG", ".".join(str(p) for p in err.get("loc", ())) or "?", "-", err.get("msg", ""))
    else:
        print("CONFIG", type(exc).__name__)
    sys.exit(2)
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
url = make_url(str(settings.DATABASE_URL))
print("ENV", settings.APP_ENV)
print("DB", url.host, url.port or 5432, url.database)
try:
    engine = create_engine(url, connect_args={"connect_timeout": 5})
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
        try:
            from alembic.config import Config
            from alembic.script import ScriptDirectory
            from alembic.runtime.migration import MigrationContext
            heads = set(ScriptDirectory.from_config(Config("alembic.ini")).get_heads())
            current = set(MigrationContext.configure(conn).get_current_heads())
            print("MIGRATION", "ok" if current == heads else "behind", ",".join(sorted(current)) or "none", ",".join(sorted(heads)))
        except Exception as exc:
            print("MIGRATION unknown", type(exc).__name__)
    print("DBOK")
except Exception as exc:
    orig = getattr(exc, "orig", exc)
    message = (str(orig).splitlines() or [""])[0]
    if url.password:
        message = message.replace(url.password, "***")
    print("DBFAIL", type(orig).__name__, message[:200])
    sys.exit(3)
'@
Push-Location $Backend
try { $pre = @($preflight | & $VenvPython - 2>&1 | ForEach-Object { Hide-Secrets "$_" }); $preCode = $LASTEXITCODE } finally { Pop-Location }
if ($preCode -eq 2) { Stop-WithError 'backend\.env khong hop le:' (@($pre | Where-Object { $_ -like 'CONFIG*' } | ForEach-Object { $_.Substring(7) }) + 'Sua backend\.env (xem backend\.env.example). Script khong tu sua .env.') }
$dbLine = $pre | Where-Object { $_ -like 'DB *' } | Select-Object -First 1
$envLine = $pre | Where-Object { $_ -like 'ENV *' } | Select-Object -First 1
Write-Ok ("cau hinh hop le (APP_ENV={0})" -f ($envLine -replace '^ENV ', ''))

Write-Step 'Kiem tra ket noi PostgreSQL'
if ($preCode -eq 3) {
    $fail = $pre | Where-Object { $_ -like 'DBFAIL*' } | Select-Object -First 1
    Stop-WithError ("Khong ket noi duoc PostgreSQL ({0})." -f ($dbLine -replace '^DB ', 'host/port/db: ')) @(($fail -replace '^DBFAIL ', ''), 'Kiem tra dich vu PostgreSQL dang chay (services.msc) va thong tin trong backend\.env.', 'Script khong khoi dong hay dung PostgreSQL.')
}
if ($preCode -ne 0) { Stop-WithError 'Kiem tra cau hinh/CSDL that bai.' ($pre | Select-Object -Last 5) }
Write-Ok ($dbLine -replace '^DB ', 'ket noi duoc: host ' -replace ' (\d+) ', ' port $1, db ')
$mig = $pre | Where-Object { $_ -like 'MIGRATION*' } | Select-Object -First 1
if ($mig -like 'MIGRATION behind*') {
    $parts = $mig.Split(' ')
    Write-Warn ("CSDL chua o migration moi nhat (hien tai {0}, moi nhat {1}). Script KHONG tu chay migration; hay chay 'alembic upgrade head' trong backend khi duoc phep." -f $parts[2], $parts[3])
} elseif ($mig -like 'MIGRATION ok*') { Write-Ok 'CSDL o migration moi nhat' }

# 3. Ports (never kill an unknown process)
Write-Step 'Kiem tra cong 8000 va 3000'
foreach ($port in $BackendPort, $FrontendPort) {
    $owner = Get-PortOwner $port
    if ($owner) {
        Stop-WithError ("Cong {0} dang bi PID {1} ({2}) chiem, khong phai do start.ps1 tao." -f $port, $owner.Pid, $owner.Name) @(
            'Script khong tu dung tien trinh khong ro nguon goc.',
            ("Neu do la backend/frontend ban tu mo truoc do, hay dong cua so do (hoac: Stop-Process -Id {0}) roi chay lai." -f $owner.Pid))
    }
}
Write-Ok 'ca hai cong dang trong'

# 4. Start services
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }
$services = @()
$ready = $false
try {
    Write-Step 'Khoi dong backend (FastAPI)'
    $beCmd = 'set "PYTHONUNBUFFERED=1" && "' + $VenvPython + '" -m uvicorn app.main:app --host 127.0.0.1 --port ' + $BackendPort
    $be = Start-DevProcess 'backend' $Backend $beCmd $BackendLog $BackendPort
    $services = @($be); Save-State $services

    $deadline = (Get-Date).AddSeconds($BackendTimeoutSec); $health = $null
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-Alive $be)) { break }
        try { $health = Invoke-RestMethod -Uri $BackendHealth -TimeoutSec 3 -UseBasicParsing; if ($health.status -eq 'ok') { break } } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $health -or $health.status -ne 'ok') {
        Show-LogTail $BackendLog
        if (-not (Test-Alive $be)) { Stop-WithError 'Backend da thoat ngay khi khoi dong.' @("Xem log: $BackendLog") }
        Stop-WithError "Backend khong phan hoi $BackendHealth sau $BackendTimeoutSec giay." @("Xem log: $BackendLog")
    }
    if ($health.database -ne 'connected') {
        Show-LogTail $BackendLog
        Stop-WithError ("Backend chay nhung khong ket noi duoc CSDL: {0}" -f $health.database) @('Kiem tra PostgreSQL va backend\.env.')
    }
    Write-Ok "backend san sang: $BackendHealth (database: connected)"

    Write-Step 'Khoi dong frontend (Vite)'
    $feCmd = 'set "NO_COLOR=1" && "' + $node.Source + '" "' + $ViteBin + '" --strictPort'
    $fe = Start-DevProcess 'frontend' $Frontend $feCmd $FrontendLog $FrontendPort
    $services = @($be, $fe); Save-State $services

    $deadline = (Get-Date).AddSeconds($FrontendTimeoutSec); $feOk = $false
    while ((Get-Date) -lt $deadline) {
        if (-not (Test-Alive $fe)) { break }
        try { $r = Invoke-WebRequest -Uri $FrontendUrl -TimeoutSec 3 -UseBasicParsing; if ($r.StatusCode -eq 200) { $feOk = $true; break } } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $feOk) {
        Show-LogTail $FrontendLog
        if (-not (Test-Alive $fe)) { Stop-WithError 'Frontend (Vite) da thoat ngay khi khoi dong.' @("Xem log: $FrontendLog") }
        Stop-WithError "Frontend khong phan hoi $FrontendUrl sau $FrontendTimeoutSec giay." @("Xem log: $FrontendLog")
    }
    Write-Ok "frontend san sang: $FrontendUrl"

    Write-Step 'Kiem tra frontend goi duoc backend (proxy /api)'
    try { $viaProxy = Invoke-RestMethod -Uri "$FrontendUrl/api/v1/health" -TimeoutSec 5 -UseBasicParsing } catch { $viaProxy = $null }
    if (-not $viaProxy -or $viaProxy.status -ne 'ok') {
        Show-LogTail $FrontendLog
        Stop-WithError 'Frontend khong goi duoc backend qua proxy /api.' @('Kiem tra frontend\vite.config.ts (proxy /api -> http://localhost:8000).', "Xem log: $FrontendLog")
    }
    Write-Ok 'proxy /api -> backend hoat dong'

    # Record children (python behind the venv launcher, esbuild behind node) so
    # stop.ps1 can still find them if a parent exits first.
    foreach ($s in $services) { $s.children = @(Get-DescendantEntries $s.pid) }
    Save-State $services
    $ready = $true

    Write-Host ''
    Write-Host 'AI SMART BUS DA SAN SANG' -ForegroundColor Green
    Write-Host "  Giao dien : $FrontendUrl"
    Write-Host "  API docs  : http://127.0.0.1:$BackendPort/api/v1/docs"
    Write-Host "  Log       : $BackendLog"
    Write-Host "              $FrontendLog"
    if (-not $NoBrowser) { Start-Process $FrontendUrl }

    if ($Detach) {
        Write-Host '  Dang chay nen. Dung bang: .\stop.ps1'
        return
    }

    Write-Host '  Nhan Ctrl+C de dung ca frontend va backend.' -ForegroundColor White
    Write-Host ''
    # Stream both logs with a prefix until Ctrl+C or a service exits.
    $readers = @{}
    foreach ($s in $services) {
        $fs = [IO.File]::Open($s.log, 'Open', 'Read', 'ReadWrite')
        [void]$fs.Seek(0, 'End')
        $readers[$s.name] = New-Object IO.StreamReader($fs)
    }
    while ($true) {
        # stop.ps1 removes the state file: that is a requested stop, not a crash.
        if (-not (Test-Path $StateFile)) {
            Write-Host ''
            Write-Host 'He thong da duoc dung bang stop.ps1.' -ForegroundColor Yellow
            return
        }
        foreach ($s in $services) {
            $color = 'DarkCyan'; $tag = '[BE]'
            if ($s.name -eq 'frontend') { $color = 'DarkMagenta'; $tag = '[FE]' }
            while ($null -ne ($line = $readers[$s.name].ReadLine())) { Write-Host "$tag $(Hide-Secrets $line)" -ForegroundColor $color }
            if (-not (Test-Alive $s)) {
                Write-Host ''
                Write-Host ("LOI: {0} da dung bat ngo. Dung dich vu con lai." -f $s.name) -ForegroundColor Red
                Show-LogTail $s.log
                return
            }
        }
        Start-Sleep -Milliseconds 400
    }
}
finally {
    if (-not ($ready -and $Detach)) {
        Write-Host ''
        Write-Host 'Dang dung cac tien trinh do start.ps1 tao...' -ForegroundColor Yellow
        if ($readers) { foreach ($r in $readers.Values) { $r.Dispose() } }
        if ($services.Count -gt 0) { Invoke-Stop }
        Write-Host 'Da dung.' -ForegroundColor Yellow
    }
}
