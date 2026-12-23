<#
.SYNOPSIS
  Runs one UI E2E suite (headless Chrome over the DevTools protocol) with the accounts written by
  "run-backend.ps1 -Action seed". Needs the E2E backend on :8001 and Vite on :3001 (see README.md).

.EXAMPLE
  .\tests\e2e\run-ui.ps1 -Suite t20
#>
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('t20', 't23', 't24', 't25')]
    [string]$Suite
)
$ErrorActionPreference = 'Stop'

$out = if ($env:E2E_OUT) { $env:E2E_OUT } else { Join-Path $PSScriptRoot 'out' }
$accountsFile = Join-Path $out 'accounts.json'
if (-not (Test-Path $accountsFile)) { throw "No $accountsFile - run '.\tests\e2e\run-backend.ps1 -Action seed' first." }
$a = Get-Content $accountsFile -Raw -Encoding utf8 | ConvertFrom-Json

switch ($Suite) {
    't20' { $script = 't20_drive.mjs'; $argv = @($a.admin, $a.customer, $a.password) }
    't23' { $script = 't23_drive.mjs'; $argv = @($a.admin, $a.customer, $a.password) }
    't24' { $script = 't24_drive.mjs'; $argv = @($a.admin, $a.customer, $a.driver, $a.password, $a.plate) }
    't25' { $script = 't25_ui.mjs';    $argv = @($a.admin, $a.customer, $a.staff, $a.password, $a.plate) }
}
& node (Join-Path $PSScriptRoot "ui\$script") @argv
exit $LASTEXITCODE
