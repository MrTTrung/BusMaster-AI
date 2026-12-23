<#
.SYNOPSIS
  Backs up one PostgreSQL database to a timestamped custom-format archive (pg_dump -Fc).

.DESCRIPTION
  1. Finds the PostgreSQL client tools and checks that pg_dump is at least as new
     as the server (an older pg_dump refuses or produces an incomplete dump).
  2. Checks the connection (pg_isready, then SELECT 1).
  3. Dumps to <db>_<UTC timestamp>.dump.partial, checks the exit code, then
     verifies the archive: PGDMP header, readable table of contents, and every
     table's data block read back to count its rows.
  4. Renames the file to .dump (never over an existing file), and writes
     <file>.sha256 and <file>.manifest.json (tables, row counts, Alembic revision,
     tool and server versions; no host, user or password).

  The password is never a parameter: use PGPASSWORD, a pgpass file, or -EnvFile
  pointing at backend/.env (read in memory, nothing printed). The script reads
  the database only; it never deletes or overwrites a backup.

.EXAMPLE
  .\scripts\db-backup.ps1 -EnvFile backend\.env -OutputDir D:\bus-backups
.EXAMPLE
  $env:PGHOST='db.internal'; $env:PGUSER='bus'; .\scripts\db-backup.ps1 -Database ai_smart_bus -OutputDir D:\bus-backups
#>
[CmdletBinding()]
param(
    # Database to back up. Default: the one named in -EnvFile, else PGDATABASE.
    [string]$Database,
    # Folder for the backup files. Default: DB_BACKUP_DIR. Keep it outside the
    # repository and outside synced folders (OneDrive): a dump holds customer data.
    [string]$OutputDir,
    # backend/.env (or any file with DATABASE_URL or POSTGRES_*) to read the connection from.
    [string]$EnvFile,
    [string]$DbHost,
    [int]$Port = 0,
    [string]$User,
    # Folder with pg_dump/pg_restore/psql. Default: PG_BIN, PATH, then Program Files\PostgreSQL\<newest>\bin.
    [string]$PgBin
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'db-common.ps1')

$exitCode = 0
$partial = $null
Save-PgEnvironment
try {
    Write-Step 'Connection settings'
    $conn = Initialize-PgConnection -EnvFile $EnvFile -DbHost $DbHost -Port $Port -User $User
    if (-not $Database) { $Database = $conn.AppDatabase }
    if (-not $Database) { $Database = $env:PGDATABASE }
    if (-not $Database) { Stop-Db 'No database given: pass -Database, or -EnvFile with POSTGRES_DB / DATABASE_URL' }
    Assert-SafeDbName $Database
    if (-not $OutputDir) { $OutputDir = $env:DB_BACKUP_DIR }
    if (-not $OutputDir) { Stop-Db 'No output folder: pass -OutputDir or set DB_BACKUP_DIR' }
    Write-Ok "server $($conn.Host):$($conn.Port), database '$Database'"

    Write-Step 'PostgreSQL client tools'
    $bin = Find-PgBin $PgBin
    $pgDump = Get-PgTool $bin 'pg_dump'
    $dumpVer = Get-ToolMajor $pgDump
    Write-Ok "$($dumpVer.Text) ($bin)"

    Write-Step 'Connection check'
    Test-PgReady $bin $Database
    $serverNum = [int](Invoke-PgSql $bin $Database 'SHOW server_version_num')[0]
    $serverVersion = (Invoke-PgSql $bin $Database 'SHOW server_version')[0]
    $serverMajor = [int][math]::Floor($serverNum / 10000)
    if ($dumpVer.Major -lt $serverMajor) {
        Stop-Db "pg_dump $($dumpVer.Major) is older than the server ($serverMajor). Use pg_dump $serverMajor or newer (-PgBin)."
    }
    $alembic = Get-AlembicRevision $bin $Database
    $liveTables = Get-UserTables $bin $Database
    Write-Ok "connected; server $serverVersion; $($liveTables.Count) tables; Alembic revision: $(if ($alembic) { $alembic } else { 'none' })"

    Write-Step 'Output folder'
    if (-not (Test-Path -LiteralPath $OutputDir)) { New-Item -ItemType Directory -Path $OutputDir | Out-Null }
    $OutputDir = (Resolve-Path -LiteralPath $OutputDir).Path
    if ($OutputDir -match '(?i)\\OneDrive|/OneDrive|Dropbox|Google Drive') {
        Write-Caution 'The output folder looks like a cloud-synced folder; the dump holds customer data.'
    }
    $probe = $OutputDir
    while ($probe) {
        if (Test-Path -LiteralPath (Join-Path $probe '.git')) {
            Write-Caution "The output folder is inside a Git working tree ($probe). Never commit a dump."
            break
        }
        $parent = Split-Path -Parent $probe
        if ($parent -eq $probe) { break }
        $probe = $parent
    }
    $stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmss') + 'Z'
    $final = Join-Path $OutputDir "${Database}_$stamp.dump"
    $partial = "$final.partial"
    foreach ($f in @($final, $partial, "$final.sha256", "$final.manifest.json")) {
        if (Test-Path -LiteralPath $f) { $partial = $null; Stop-Db "Refusing to overwrite an existing file: $f" }
    }
    Write-Ok $final

    Write-Step 'pg_dump (custom format)'
    $started = Get-Date
    $r = Invoke-PgTool $pgDump @('-w', '--format=custom', '--file', $partial, '-d', $Database)
    if ($r.ExitCode -ne 0) { Stop-Db "pg_dump failed (exit $($r.ExitCode)): $($r.Err)" }
    if ($r.Err) { Write-Caution "pg_dump: $($r.Err)" }
    $seconds = [math]::Round(((Get-Date) - $started).TotalSeconds, 1)
    Write-Ok "exit 0 in $seconds s"

    Write-Step 'Verify the archive'
    $size = (Get-Item -LiteralPath $partial).Length
    if ($size -le 0) { Stop-Db 'The backup file is empty' }
    if (-not (Test-CustomDumpHeader $partial)) { Stop-Db 'The backup file has no PGDMP header (not a custom-format archive)' }
    $tocTables = Get-DumpTables $bin $partial
    $rowCounts = Get-DumpRowCounts $bin $partial
    $missing = @($liveTables | Where-Object { $tocTables -notcontains $_ })
    if ($missing.Count -gt 0) { Stop-Db "Tables missing from the archive: $($missing -join ', ')" }
    $noData = @($tocTables | Where-Object { -not $rowCounts.Contains($_) })
    if ($noData.Count -gt 0) { Stop-Db "Tables without a data block in the archive: $($noData -join ', ')" }
    $totalRows = 0; foreach ($k in $rowCounts.Keys) { $totalRows += $rowCounts[$k] }
    Write-Ok "$(Format-Bytes $size); $($tocTables.Count) tables; $totalRows rows readable"

    Move-Item -LiteralPath $partial -Destination $final
    $partial = $null
    $sha = Get-FileSha256 $final
    $leaf = Split-Path -Leaf $final
    [System.IO.File]::WriteAllText("$final.sha256", "$sha  $leaf`n", (New-Object System.Text.UTF8Encoding($false)))
    $manifest = [ordered]@{
        format            = 'ai-smart-bus-db-backup/1'
        database          = $Database
        file              = $leaf
        created_utc       = (Get-Date).ToUniversalTime().ToString('o')
        size_bytes        = $size
        sha256            = $sha
        server_version    = $serverVersion
        pg_dump_version   = $dumpVer.Text
        alembic_revision  = $alembic
        table_count       = $tocTables.Count
        total_rows        = $totalRows
        row_counts        = $rowCounts
    }
    [System.IO.File]::WriteAllText("$final.manifest.json", ($manifest | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))

    Write-Host ''
    Write-Host 'BACKUP OK' -ForegroundColor Green
    Write-Note "file     $final"
    Write-Note "sha256   $sha"
    Write-Note "manifest $final.manifest.json"
    Write-Note 'Next: copy the three files off this machine, then test a restore into a scratch database (db-restore.ps1).'
} catch {
    $exitCode = 1
    Write-Host ''
    Write-Host "BACKUP FAILED: $(Protect-Text $_.Exception.Message)" -ForegroundColor Red
    # Only the incomplete file this run created is removed; nothing else is touched.
    if ($partial -and (Test-Path -LiteralPath $partial)) {
        Remove-Item -LiteralPath $partial -Force
        Write-Note 'The incomplete .partial file from this run was removed.'
    }
} finally {
    Restore-PgEnvironment
}
exit $exitCode
