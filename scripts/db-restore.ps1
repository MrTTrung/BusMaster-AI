<#
.SYNOPSIS
  Restores a db-backup.ps1 archive into a NEW or EMPTY PostgreSQL database, then verifies it.

.DESCRIPTION
  Safety rules (by design, there is no switch to turn them off):
  - The target must not exist (use -CreateDatabase) or must be completely empty.
    The script never drops, cleans or overwrites a database that holds objects.
  - The target must not be a protected database: postgres, template0, template1,
    the database configured in -EnvFile (the application's own database),
    PGDATABASE, DB_RESTORE_PROTECTED (comma list) and -ProtectedDatabases.
    Production recovery therefore restores into a new database, verifies it,
    and only then is the application pointed at it (see
    docs/deployment/DATABASE_BACKUP_RESTORE.md).
  - Explicit confirmation: type the target name when asked, or pass
    -ConfirmTarget <same name> for automation. Without it nothing happens.
  - The archive is checked first: PGDMP header, SHA-256 against <file>.sha256
    (a mismatch stops the run), readable table of contents and data section.
  - pg_restore runs with --exit-on-error --single-transaction: either every
    object and row is restored, or nothing is committed.
  - Afterwards the tables and each table's row count are compared with the
    archive, and the Alembic revision is reported.

.EXAMPLE
  .\scripts\db-restore.ps1 -BackupFile D:\bus-backups\ai_smart_bus_20261223-101500Z.dump `
      -TargetDatabase ai_smart_bus_restore_check -CreateDatabase -EnvFile backend\.env
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$BackupFile,
    [Parameter(Mandatory = $true)][string]$TargetDatabase,
    # Create the target database (it must not exist yet).
    [switch]$CreateDatabase,
    # Non-interactive confirmation: must equal -TargetDatabase exactly.
    [string]$ConfirmTarget,
    [string]$EnvFile,
    [string]$DbHost,
    [int]$Port = 0,
    [string]$User,
    [string]$PgBin,
    [string[]]$ProtectedDatabases = @(),
    # Database used to check the server and create the target.
    [string]$MaintenanceDatabase = 'postgres',
    # Keep the archive's owners and GRANTs (needs the same roles on this server).
    [switch]$KeepOwnership
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'db-common.ps1')

$exitCode = 0
$created = $false
$restoreStarted = $false
Save-PgEnvironment
try {
    Write-Step 'Connection settings'
    $conn = Initialize-PgConnection -EnvFile $EnvFile -DbHost $DbHost -Port $Port -User $User
    Assert-SafeDbName $TargetDatabase
    Assert-SafeDbName $MaintenanceDatabase

    $protected = New-Object System.Collections.Generic.List[string]
    foreach ($name in @('postgres', 'template0', 'template1', $conn.AppDatabase, $env:PGDATABASE) + $ProtectedDatabases) {
        if ($name) { $protected.Add($name.Trim()) }
    }
    if ($env:DB_RESTORE_PROTECTED) {
        foreach ($name in $env:DB_RESTORE_PROTECTED.Split(',')) { if ($name.Trim()) { $protected.Add($name.Trim()) } }
    }
    foreach ($name in $protected) {
        if ($name -ieq $TargetDatabase) {
            Stop-Db "'$TargetDatabase' is a protected database. Restore into a new database and switch the application to it after verification."
        }
    }
    Write-Ok "server $($conn.Host):$($conn.Port), target '$TargetDatabase'"

    Write-Step 'PostgreSQL client tools'
    $bin = Find-PgBin $PgBin
    $restoreVer = Get-ToolMajor (Get-PgTool $bin 'pg_restore')
    Write-Ok "$($restoreVer.Text) ($bin)"

    Write-Step 'Backup file'
    if (-not (Test-Path -LiteralPath $BackupFile -PathType Leaf)) { Stop-Db "Backup file not found: $BackupFile" }
    $BackupFile = (Resolve-Path -LiteralPath $BackupFile).Path
    $size = (Get-Item -LiteralPath $BackupFile).Length
    if ($size -le 0) { Stop-Db 'The backup file is empty' }
    if (-not (Test-CustomDumpHeader $BackupFile)) { Stop-Db 'Not a custom-format archive (no PGDMP header). Use a file made by db-backup.ps1 / pg_dump -Fc.' }
    $shaFile = "$BackupFile.sha256"
    if (Test-Path -LiteralPath $shaFile) {
        $expected = ((Get-Content -LiteralPath $shaFile -Raw).Trim() -split '\s+')[0].ToLowerInvariant()
        $actual = Get-FileSha256 $BackupFile
        if ($expected -ne $actual) { Stop-Db 'SHA-256 mismatch: the backup file is damaged or was changed. Nothing was restored.' }
        Write-Ok 'SHA-256 matches the .sha256 file'
    } else {
        Write-Caution 'No .sha256 file next to the backup: integrity is checked only by reading the archive.'
    }
    $manifest = $null
    $manifestFile = "$BackupFile.manifest.json"
    if (Test-Path -LiteralPath $manifestFile) { $manifest = Get-Content -LiteralPath $manifestFile -Raw -Encoding UTF8 | ConvertFrom-Json }
    $tocTables = Get-DumpTables $bin $BackupFile
    $dumpCounts = Get-DumpRowCounts $bin $BackupFile
    $totalRows = 0; foreach ($k in $dumpCounts.Keys) { $totalRows += $dumpCounts[$k] }
    Write-Ok "$(Format-Bytes $size); $($tocTables.Count) tables; $totalRows rows readable"
    if ($manifest) { Write-Note "made $($manifest.created_utc) from '$($manifest.database)', Alembic $($manifest.alembic_revision)" }

    Write-Step 'Target database'
    Test-PgReady $bin $MaintenanceDatabase
    $exists = (Invoke-PgSql $bin $MaintenanceDatabase "SELECT count(*) FROM pg_database WHERE datname = '$TargetDatabase'")[0] -ne '0'
    if ($exists) {
        if ($CreateDatabase) { Stop-Db "'$TargetDatabase' already exists; -CreateDatabase only creates a new database." }
        $objects = [long](Invoke-PgSql $bin $TargetDatabase (
            "SELECT (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace " +
            "WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname NOT LIKE 'pg_toast%' AND n.nspname NOT LIKE 'pg_temp%') + " +
            "(SELECT count(*) FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace " +
            "WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND t.typtype IN ('e','d','r','m'))"))[0]
        if ($objects -gt 0) {
            Stop-Db "'$TargetDatabase' is not empty ($objects objects). This script never overwrites data: restore into a new database."
        }
        Write-Ok 'exists and is empty'
    } else {
        if (-not $CreateDatabase) { Stop-Db "'$TargetDatabase' does not exist. Pass -CreateDatabase to create it." }
        Write-Ok 'does not exist yet; it will be created'
    }

    Write-Host ''
    Write-Host '  RESTORE PLAN' -ForegroundColor Yellow
    Write-Host "    server     $($conn.Host):$($conn.Port)"
    Write-Host "    target     $TargetDatabase $(if ($exists) { '(existing, empty)' } else { '(new)' })"
    Write-Host "    backup     $BackupFile"
    Write-Host "    contents   $($tocTables.Count) tables, $totalRows rows"
    Write-Host '    Restoring writes the whole backup into the target database.' -ForegroundColor Yellow
    Write-Host ''
    if ($ConfirmTarget) {
        if ($ConfirmTarget -cne $TargetDatabase) { Stop-Db '-ConfirmTarget does not match -TargetDatabase. Nothing was done.' }
    } else {
        try { $typed = Read-Host "Type the target database name ($TargetDatabase) to continue" }
        catch { Stop-Db 'No confirmation possible in this session. Pass -ConfirmTarget with the target name.' }
        if ($typed -cne $TargetDatabase) { Stop-Db 'Confirmation did not match. Nothing was done.' }
    }

    if (-not $exists) {
        Write-Step "Create database '$TargetDatabase'"
        $r = Invoke-PgTool (Get-PgTool $bin 'createdb') @('-w', '-T', 'template0', '-E', 'UTF8', '--maintenance-db', $MaintenanceDatabase, $TargetDatabase)
        if ($r.ExitCode -ne 0) { Stop-Db "createdb failed: $($r.Err)" }
        $created = $true
        Write-Ok 'created'
    }

    Write-Step 'pg_restore (single transaction, stop at first error)'
    $restoreArgs = @('-w', '--exit-on-error', '--single-transaction', '-d', $TargetDatabase)
    if (-not $KeepOwnership) { $restoreArgs += @('--no-owner', '--no-privileges') }
    $restoreArgs += $BackupFile
    $restoreStarted = $true
    $started = Get-Date
    $r = Invoke-PgTool (Get-PgTool $bin 'pg_restore') $restoreArgs
    if ($r.ExitCode -ne 0) { Stop-Db "pg_restore failed (exit $($r.ExitCode)); the transaction was rolled back: $($r.Err)" }
    if ($r.Err) { Write-Caution "pg_restore: $($r.Err)" }
    Write-Ok "exit 0 in $([math]::Round(((Get-Date) - $started).TotalSeconds, 1)) s"

    Write-Step 'Verify the restored database'
    $dbTables = Get-UserTables $bin $TargetDatabase
    $missing = @($tocTables | Where-Object { $dbTables -notcontains $_ })
    $extra = @($dbTables | Where-Object { $tocTables -notcontains $_ })
    $dbCounts = Get-DbRowCounts $bin $TargetDatabase @($tocTables)
    $diffs = New-Object System.Collections.Generic.List[string]
    foreach ($t in $tocTables) {
        $want = $dumpCounts[$t]; $got = $dbCounts[$t]
        if ($want -ne $got) { $diffs.Add("$t archive=$want restored=$got") }
    }
    $alembic = Get-AlembicRevision $bin $TargetDatabase
    Write-Note "tables: archive $($tocTables.Count), restored $($dbTables.Count)"
    Write-Note "rows:   archive $totalRows, per-table mismatches $($diffs.Count)"
    Write-Note "Alembic revision: $(if ($alembic) { $alembic } else { 'none' })"
    if ($missing.Count -gt 0) { $diffs.Add("missing tables: $($missing -join ', ')") }
    if ($extra.Count -gt 0) { $diffs.Add("unexpected tables: $($extra -join ', ')") }
    if ($manifest -and $manifest.alembic_revision -and $manifest.alembic_revision -ne $alembic) {
        $diffs.Add("Alembic revision $alembic differs from the manifest ($($manifest.alembic_revision))")
    }
    if ($diffs.Count -gt 0) {
        foreach ($d in $diffs) { Write-Caution $d }
        Stop-Db 'Verification failed: the restored database does not match the archive.'
    }

    Write-Host ''
    Write-Host 'RESTORE OK' -ForegroundColor Green
    Write-Note "'$TargetDatabase' holds every table and row of the archive."
    Write-Note 'Next: run "alembic current" and the application health check against it before any switch-over.'
} catch {
    $exitCode = 1
    Write-Host ''
    Write-Host "RESTORE FAILED: $(Protect-Text $_.Exception.Message)" -ForegroundColor Red
    if ($created) {
        # Never dropped automatically: an operator decides after looking at it.
        Write-Note "Database '$TargetDatabase' was created by this run and was left in place for inspection."
        Write-Note "When no longer needed: dropdb $TargetDatabase   (after checking it is the scratch database)"
    } elseif (-not $restoreStarted) {
        Write-Note 'Nothing was changed on the server.'
    }
} finally {
    Restore-PgEnvironment
}
exit $exitCode
