<#
.SYNOPSIS
  E2E backend (TASK 20/23/24/25): the real FastAPI app with a deterministic fake LLM, on a test database only.

.DESCRIPTION
  Reads the database credentials from backend\.env without printing them and replaces ONLY the
  database name with -TestDatabase (default ai_smart_bus_test). The Python tools verify again
  (tests/e2e/backend/e2e_env.py) that the name ends with _test, is not protected, and that the
  server's current_database() matches, before anything is imported or written.
  No real LLM is called: AI_PROVIDER=disabled and the fake LLM is installed by the tools.

.EXAMPLE
  .\tests\e2e\run-backend.ps1 -Action seed      # cleanup + seed E2E accounts, writes tests\e2e\out\accounts.json
  .\tests\e2e\run-backend.ps1 -Action serve     # backend on http://127.0.0.1:8001 (Ctrl+C to stop)
  .\tests\e2e\run-backend.ps1 -Action probe     # security probe (backend must be running and freshly started)
  .\tests\e2e\run-backend.ps1 -Action cleanup   # remove every E2E row created by the tools
#>
param(
    [ValidateSet('seed', 'serve', 'cleanup', 'probe', 'restart_prepare', 'restart_check')]
    [string]$Action = 'serve',
    [string]$TestDatabase = 'ai_smart_bus_test'
)
$ErrorActionPreference = 'Stop'

if ($TestDatabase -notmatch '^[a-z][a-z0-9_]*_test$' -or $TestDatabase -eq 'ai_smart_bus') {
    throw "Refusing: '$TestDatabase' is not a dedicated *_test database."
}

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$backend = Join-Path $repo 'backend'
$python = Join-Path $backend '.venv\Scripts\python.exe'
$envFile = Join-Path $backend '.env'
if (-not (Test-Path $python)) { throw "Backend virtual environment not found: $python" }
if (-not (Test-Path $envFile)) { throw "backend\.env not found (copy backend\.env.example and fill in the local database credentials)." }

$vals = @{}
foreach ($line in Get-Content $envFile -Encoding utf8) {
    if ($line -match '^\s*([A-Z_]+)\s*=\s*(.*)$') { $vals[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'") }
}
if ($vals['DATABASE_URL']) {
    $url = $vals['DATABASE_URL'] -replace '/([^/?]+)(\?.*)?$', "/$TestDatabase`$2"
} else {
    $port = if ($vals['POSTGRES_PORT']) { $vals['POSTGRES_PORT'] } else { '5432' }
    $url = "postgresql+psycopg://$($vals['POSTGRES_USER']):$($vals['POSTGRES_PASSWORD'])@$($vals['POSTGRES_SERVER']):$port/$TestDatabase"
}

$saved = @{}
$set = @{
    DATABASE_URL         = $url
    BACKEND_CORS_ORIGINS = '["http://127.0.0.1:3001","http://localhost:3001"]'
    PYTHONPATH           = $backend
    PYTHONIOENCODING     = 'utf-8'              # Vietnamese output also when redirected to a file
    AI_PROVIDER          = 'disabled'           # the fake LLM override is the only AI path
    AI_API_KEY           = 'disabled-no-calls'  # never the real key from backend\.env
}
foreach ($k in $set.Keys) {
    $saved[$k] = [Environment]::GetEnvironmentVariable($k, 'Process')
    [Environment]::SetEnvironmentVariable($k, $set[$k], 'Process')
}
Write-Host "E2E backend: action=$Action database=$TestDatabase (credentials from backend\.env, not printed)"
Push-Location $backend
try {
    & $python (Join-Path $PSScriptRoot 'backend\t25_app.py') $Action
    $code = $LASTEXITCODE
} finally {
    Pop-Location
    foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], 'Process') }
}
exit $code
