param(
    [switch]$Pruebas,
    [switch]$Detener
)

$ErrorActionPreference = 'Stop'
$taskConfigPath = Join-Path $env:LOCALAPPDATA 'nuam-postgresql17/credentials.json'
if (-not (Test-Path -LiteralPath $taskConfigPath)) {
    throw 'No se encuentra la instalación local de PostgreSQL para nuam.'
}
$taskConfig = Get-Content -LiteralPath $taskConfigPath -Raw | ConvertFrom-Json
$taskPgCtl = Join-Path $taskConfig.install_dir 'pgsql/bin/pg_ctl.exe'

if ($Detener) {
    & $taskPgCtl -D $taskConfig.data_dir stop -m fast
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo detener PostgreSQL.' }
    return
}

& $taskPgCtl -D $taskConfig.data_dir status *> $null
if ($LASTEXITCODE -ne 0) {
    & $taskPgCtl -D $taskConfig.data_dir -l (Join-Path $taskConfig.root_dir 'postgresql.log') -o "-p $($taskConfig.port) -h 127.0.0.1" start -w
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo iniciar PostgreSQL.' }
}

$env:POSTGRES_DB = 'nuam'
$env:POSTGRES_HOST = '127.0.0.1'
$env:POSTGRES_PORT = [string]$taskConfig.port
$env:POSTGRES_SSLMODE = 'disable' # Solo loopback local; el despliegue usa TLS.
$env:DJANGO_SETTINGS_MODULE = 'config.settings'
$env:DJANGO_SECRET_KEY = $taskConfig.django_secret_key
if ($Pruebas) {
    $env:POSTGRES_USER = 'nuam_owner'
    $env:POSTGRES_PASSWORD = $taskConfig.owner_password
    $env:NUAM_PG_RUNTIME_PASSWORD = $taskConfig.app_password
} else {
    $env:POSTGRES_USER = 'nuam_app'
    $env:POSTGRES_PASSWORD = $taskConfig.app_password
}
Write-Host "PostgreSQL local configurado en 127.0.0.1:$($taskConfig.port), usuario $env:POSTGRES_USER."
