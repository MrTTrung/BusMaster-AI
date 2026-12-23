# Shared helpers for db-backup.ps1 and db-restore.ps1 (TASK 27). Dot-source only.
#
# Connection settings come from the standard libpq variables (PGHOST, PGPORT,
# PGUSER, PGPASSWORD or a pgpass file), optionally filled from a backend .env
# file. The password is never accepted as a parameter, never passed on a command
# line and never printed. Every client tool runs with -w (never prompt).
# Works in Windows PowerShell 5.1 and PowerShell 7.

Set-StrictMode -Version 2.0

$script:PgVarNames = @('PGHOST', 'PGPORT', 'PGUSER', 'PGPASSWORD', 'PGDATABASE', 'PGCLIENTENCODING', 'PGCONNECT_TIMEOUT', 'PGAPPNAME')
$script:SavedPgEnv = @{}

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "    OK  $Text" -ForegroundColor Green }
function Write-Note([string]$Text) { Write-Host "    $Text" }
function Write-Caution([string]$Text) { Write-Host "    !!  $Text" -ForegroundColor Yellow }
# The scripts catch this, print the message (masked) and exit non-zero.
function Stop-Db([string]$Text) { throw (New-Object System.InvalidOperationException($Text)) }

# Hide anything that looks like a secret before text reaches the console.
function Protect-Text([string]$Text) {
    if (-not $Text) { return $Text }
    $Text = $Text -replace '(postgres(?:ql)?(?:\+\w+)?://[^:/@\s]+:)[^@\s]+@', '$1***@'
    $Text = $Text -replace '(?i)(password\s*[=:]\s*)\S+', '$1***'
    return $Text
}

function Save-PgEnvironment {
    foreach ($name in $script:PgVarNames) {
        $script:SavedPgEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
}

# Put the caller's PG* variables back, so a dot-sourced or in-process run
# leaves no password behind in the PowerShell session.
function Restore-PgEnvironment {
    foreach ($name in $script:PgVarNames) {
        [Environment]::SetEnvironmentVariable($name, $script:SavedPgEnv[$name], 'Process')
    }
}

function Read-EnvFile([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { Stop-Db "Env file not found: $Path" }
    $values = @{}
    foreach ($line in Get-Content -LiteralPath $Path -Encoding UTF8) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
            $values[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'")
        }
    }
    return $values
}

# Returns @{ Host; Port; User; Password; Database } from a SQLAlchemy/libpq URL.
function Split-DatabaseUrl([string]$Url) {
    $m = [regex]::Match($Url, '^[A-Za-z][A-Za-z0-9+.\-]*://(?:([^:@/]*)(?::([^@/]*))?@)?([^:/?]*)(?::(\d+))?/([^?]*)')
    if (-not $m.Success) { Stop-Db 'DATABASE_URL in the env file is not a valid database URL' }
    return @{
        User     = [Uri]::UnescapeDataString($m.Groups[1].Value)
        Password = [Uri]::UnescapeDataString($m.Groups[2].Value)
        Host     = $m.Groups[3].Value
        Port     = $m.Groups[4].Value
        Database = [Uri]::UnescapeDataString($m.Groups[5].Value)
    }
}

# Fills the libpq variables for this process. Precedence: explicit parameters,
# then the env file, then variables already set, then libpq defaults.
# Returns the non-secret part of the settings plus the database the env file
# configures for the application (used to protect it from restores).
function Initialize-PgConnection {
    param([string]$EnvFile, [string]$DbHost, [int]$Port, [string]$User)

    $appDatabase = $null
    if ($EnvFile) {
        $v = Read-EnvFile $EnvFile
        if ($v.ContainsKey('DATABASE_URL') -and $v['DATABASE_URL']) {
            $u = Split-DatabaseUrl $v['DATABASE_URL']
            $conn = @{ Host = $u.Host; Port = $u.Port; User = $u.User; Password = $u.Password; Database = $u.Database }
        } else {
            $conn = @{
                Host     = $v['POSTGRES_SERVER']; Port = $v['POSTGRES_PORT']; User = $v['POSTGRES_USER']
                Password = $v['POSTGRES_PASSWORD']; Database = $v['POSTGRES_DB']
            }
        }
        if ($conn.Host) { $env:PGHOST = $conn.Host }
        if ($conn.Port) { $env:PGPORT = $conn.Port }
        if ($conn.User) { $env:PGUSER = $conn.User }
        if ($conn.Password) { $env:PGPASSWORD = $conn.Password }
        $appDatabase = $conn.Database
    }
    if ($DbHost) { $env:PGHOST = $DbHost }
    if ($Port -gt 0) { $env:PGPORT = [string]$Port }
    if ($User) { $env:PGUSER = $User }
    if (-not $env:PGHOST) { $env:PGHOST = 'localhost' }
    if (-not $env:PGPORT) { $env:PGPORT = '5432' }
    $env:PGCLIENTENCODING = 'UTF8'
    if (-not $env:PGCONNECT_TIMEOUT) { $env:PGCONNECT_TIMEOUT = '10' }
    $env:PGAPPNAME = 'ai-smart-bus-db-tools'

    $hasPgpass = $false
    if ($env:PGPASSFILE) { $hasPgpass = Test-Path -LiteralPath $env:PGPASSFILE }
    elseif ($env:APPDATA) { $hasPgpass = Test-Path -LiteralPath (Join-Path $env:APPDATA 'postgresql\pgpass.conf') }
    elseif ($env:HOME) { $hasPgpass = Test-Path -LiteralPath (Join-Path $env:HOME '.pgpass') }
    if (-not $env:PGPASSWORD -and -not $hasPgpass) {
        Write-Caution 'No PGPASSWORD and no pgpass file: the server must accept this user without a password.'
    }
    return [pscustomobject]@{ Host = $env:PGHOST; Port = $env:PGPORT; AppDatabase = $appDatabase }
}

function Get-ExeSuffix { if ($env:OS -eq 'Windows_NT') { return '.exe' } return '' }

# Directory holding pg_dump/pg_restore/psql/pg_isready/createdb.
function Find-PgBin([string]$PgBin) {
    $suffix = Get-ExeSuffix
    $candidates = New-Object System.Collections.Generic.List[string]
    if ($PgBin) { $candidates.Add($PgBin) }
    if ($env:PG_BIN) { $candidates.Add($env:PG_BIN) }
    $cmd = Get-Command "pg_dump$suffix" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { $candidates.Add((Split-Path -Parent $cmd.Source)) }
    if ($env:ProgramFiles) {
        $root = Join-Path $env:ProgramFiles 'PostgreSQL'
        if (Test-Path -LiteralPath $root) {
            Get-ChildItem -LiteralPath $root -Directory |
                Where-Object { $_.Name -match '^\d+$' } |
                Sort-Object { [int]$_.Name } -Descending |
                ForEach-Object { $candidates.Add((Join-Path $_.FullName 'bin')) }
        }
    }
    foreach ($dir in $candidates) {
        $ok = $true
        foreach ($tool in @('pg_dump', 'pg_restore', 'psql', 'pg_isready', 'createdb')) {
            if (-not (Test-Path -LiteralPath (Join-Path $dir "$tool$suffix"))) { $ok = $false }
        }
        if ($ok) { return (Resolve-Path -LiteralPath $dir).Path }
    }
    if ($PgBin) { Stop-Db "PostgreSQL client tools not found in -PgBin '$PgBin'" }
    Stop-Db 'PostgreSQL client tools (pg_dump, pg_restore, psql, pg_isready, createdb) not found. Pass -PgBin or set PG_BIN.'
}

function Get-PgTool([string]$Bin, [string]$Name) { return Join-Path $Bin ($Name + (Get-ExeSuffix)) }

# Windows command-line quoting for ProcessStartInfo.Arguments.
function ConvertTo-ArgString([string]$Arg) {
    if ($Arg -eq '') { return '""' }
    if ($Arg -notmatch '[\s"]') { return $Arg }
    $escaped = $Arg -replace '(\\*)"', '$1$1\"'
    $escaped = $escaped -replace '(\\+)$', '$1$1'
    return '"' + $escaped + '"'
}

function New-PgProcess([string]$Exe, [string[]]$Arguments) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    $psi.Arguments = (($Arguments | ForEach-Object { ConvertTo-ArgString $_ }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $psi.StandardErrorEncoding = New-Object System.Text.UTF8Encoding($false)
    $psi.CreateNoWindow = $true
    return [System.Diagnostics.Process]::Start($psi)
}

# Runs a client tool; returns exit code, stdout lines and (secret-masked) stderr.
function Invoke-PgTool([string]$Exe, [string[]]$Arguments) {
    $p = New-PgProcess $Exe $Arguments
    $errTask = $p.StandardError.ReadToEndAsync()
    $lines = New-Object System.Collections.Generic.List[string]
    while ($null -ne ($line = $p.StandardOutput.ReadLine())) { $lines.Add($line) }
    $p.WaitForExit()
    return [pscustomobject]@{ ExitCode = $p.ExitCode; Out = $lines; Err = (Protect-Text $errTask.Result).Trim() }
}

# One SQL statement, unaligned tuples-only output. Throws on error.
function Invoke-PgSql([string]$Bin, [string]$Database, [string]$Sql) {
    $r = Invoke-PgTool (Get-PgTool $Bin 'psql') @('-X', '-w', '-q', '-A', '-t', '-v', 'ON_ERROR_STOP=1', '-d', $Database, '-c', $Sql)
    if ($r.ExitCode -ne 0) { Stop-Db "Query on '$Database' failed: $($r.Err)" }
    # Always an array (also when empty), so callers can use .Count under strict mode.
    return , @($r.Out | Where-Object { $_ -ne '' })
}

function Test-PgReady([string]$Bin, [string]$Database) {
    $r = Invoke-PgTool (Get-PgTool $Bin 'pg_isready') @('-d', $Database)
    if ($r.ExitCode -ne 0) {
        Stop-Db "PostgreSQL at $($env:PGHOST):$($env:PGPORT) is not accepting connections ($(($r.Out -join ' ').Trim()))"
    }
}

function Get-ToolMajor([string]$Exe) {
    $r = Invoke-PgTool $Exe @('--version')
    $text = ($r.Out -join ' ')
    $m = [regex]::Match($text, '(\d+)(?:\.(\d+))?')
    if ($r.ExitCode -ne 0 -or -not $m.Success) { Stop-Db "Cannot read the version of $Exe" }
    return [pscustomobject]@{ Major = [int]$m.Groups[1].Value; Text = $text.Trim() }
}

# Database names this tooling creates or targets: plain identifiers only, so
# they never need quoting and cannot inject SQL.
function Assert-SafeDbName([string]$Name) {
    if ($Name -notmatch '^[A-Za-z_][A-Za-z0-9_]{0,62}$') {
        Stop-Db "Database name '$Name' is not allowed (letters, digits and _ only, max 63, not starting with a digit)"
    }
}

function Test-CustomDumpHeader([string]$File) {
    $fs = [System.IO.File]::OpenRead($File)
    try {
        $buf = New-Object byte[] 5
        $n = $fs.Read($buf, 0, 5)
        return ($n -eq 5 -and [System.Text.Encoding]::ASCII.GetString($buf) -eq 'PGDMP')
    } finally { $fs.Dispose() }
}

function Get-FileSha256([string]$File) {
    return (Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash.ToLowerInvariant()
}

function ConvertFrom-QuotedName([string]$Name) { return $Name.Replace('"', '') }

# Tables listed in the archive's table of contents, as schema.table.
function Get-DumpTables([string]$Bin, [string]$File) {
    $r = Invoke-PgTool (Get-PgTool $Bin 'pg_restore') @('--list', $File)
    if ($r.ExitCode -ne 0) { Stop-Db "pg_restore cannot read the archive: $($r.Err)" }
    $tables = New-Object System.Collections.Generic.List[string]
    foreach ($line in $r.Out) {
        $m = [regex]::Match($line, '^\s*\d+;\s+\d+\s+\d+\s+TABLE\s+(\S+)\s+(\S+)\s')
        if ($m.Success -and $m.Groups[1].Value -ne 'DATA') {
            $tables.Add("$($m.Groups[1].Value).$($m.Groups[2].Value)")
        }
    }
    return , $tables
}

# Row count of every table, read from the archive's data section. Streams the
# whole archive, so it also proves every data block can be decompressed.
function Get-DumpRowCounts([string]$Bin, [string]$File) {
    $p = New-PgProcess (Get-PgTool $Bin 'pg_restore') @('--data-only', '-f', '-', $File)
    $errTask = $p.StandardError.ReadToEndAsync()
    $counts = [ordered]@{}
    $current = $null
    $n = 0
    while ($null -ne ($line = $p.StandardOutput.ReadLine())) {
        if ($null -ne $current) {
            if ($line -eq '\.') { $counts[$current] = $n; $current = $null } else { $n++ }
        } elseif ($line.StartsWith('COPY ')) {
            $m = [regex]::Match($line, '^COPY (\S+) (?:\(.*\) )?FROM stdin;$')
            if ($m.Success) { $current = ConvertFrom-QuotedName $m.Groups[1].Value; $n = 0 }
        }
    }
    $p.WaitForExit()
    if ($p.ExitCode -ne 0 -or $null -ne $current) {
        Stop-Db "The archive's data section could not be read completely: $((Protect-Text $errTask.Result).Trim())"
    }
    return $counts
}

# Row counts of the given tables in a live database, as schema.table -> count.
function Get-DbRowCounts([string]$Bin, [string]$Database, [string[]]$Tables) {
    $counts = [ordered]@{}
    if (-not $Tables -or $Tables.Count -eq 0) { return $counts }
    $parts = foreach ($t in $Tables) {
        $schema, $name = $t.Split('.', 2)
        "SELECT '$t' AS t, count(*) AS n FROM `"$schema`".`"$name`""
    }
    $rows = Invoke-PgSql $Bin $Database (($parts -join ' UNION ALL ') + ' ORDER BY 1')
    foreach ($row in $rows) {
        $t, $n = $row.Split('|', 2)
        $counts[$t] = [long]$n
    }
    return $counts
}

function Get-UserTables([string]$Bin, [string]$Database) {
    $tables = Invoke-PgSql $Bin $Database ("SELECT schemaname || '.' || tablename FROM pg_tables " +
        "WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1")
    return , $tables
}

function Get-AlembicRevision([string]$Bin, [string]$Database) {
    $exists = Invoke-PgSql $Bin $Database "SELECT to_regclass('public.alembic_version') IS NOT NULL"
    if ($exists[0] -ne 't') { return $null }
    $rev = Invoke-PgSql $Bin $Database 'SELECT version_num FROM public.alembic_version ORDER BY 1'
    return ($rev -join ',')
}

function Format-Bytes([long]$Bytes) {
    if ($Bytes -ge 1MB) { return '{0:N2} MB' -f ($Bytes / 1MB) }
    if ($Bytes -ge 1KB) { return '{0:N1} KB' -f ($Bytes / 1KB) }
    return "$Bytes B"
}
