# Локальный запуск без Docker: встроенный PostgreSQL + FastAPI.
# Использование: .\run_local.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    throw "Не найден .venv. Создай окружение: python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt"
}

$PgHome = Join-Path $env:LOCALAPPDATA "docflow-pg"
$PgData = Join-Path $env:LOCALAPPDATA "docflow-pgdata"
$PgBin = Join-Path $PgHome "bin"

if (-not (Test-Path (Join-Path $PgBin "initdb.exe"))) {
    $src = Join-Path $Root ".venv\Lib\site-packages\pgserver\pginstall"
    if (-not (Test-Path $src)) {
        throw "Не найден pgserver. Установи: $Python -m pip install pgserver"
    }
    Write-Host "Копирую PostgreSQL в ASCII-путь: $PgHome"
    Copy-Item -Recurse -Path $src -Destination $PgHome
}

if (-not (Test-Path (Join-Path $PgData "PG_VERSION"))) {
    Write-Host "Инициализирую PostgreSQL: $PgData"
    & (Join-Path $PgBin "initdb.exe") -D $PgData --auth=trust --auth-local=trust --encoding=UTF8 -U postgres --locale=C
}

& (Join-Path $PgBin "pg_isready.exe") -h 127.0.0.1 -p 5434 -U postgres | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Запускаю PostgreSQL на 127.0.0.1:5434"
    & (Join-Path $PgBin "pg_ctl.exe") -D $PgData -o "-p 5434 -c listen_addresses=127.0.0.1" -l (Join-Path $PgData "server.log") start
}

$dbExists = & (Join-Path $PgBin "psql.exe") -h 127.0.0.1 -p 5434 -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='docflow_fts'"
if ("$dbExists".Trim() -ne "1") {
    & (Join-Path $PgBin "createdb.exe") -h 127.0.0.1 -p 5434 -U postgres docflow_fts
}

$env:DATABASE_URL = "postgresql+asyncpg://postgres@127.0.0.1:5434/docflow_fts"
$env:AUTO_CREATE_TABLES = "false"
$env:PRAVO_BLOCKS = "region39"
$env:GOVRU_ENABLED = "false"
$env:OCR_ENABLED = "true"
$env:OCR_MAX_PAGES = "0"
$env:ANALYSIS_MAX_TEXT_CHARS = "120000"
$env:DRAFT_STORAGE_DIR = Join-Path $Root "data\generated"
$env:API_TOKEN = "dev-token"
$env:PYTHONPATH = Join-Path $Root "src"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "Применяю миграции..."
& $Python -m alembic upgrade head

Write-Host "Запускаю API: http://127.0.0.1:8000/docs (токен: dev-token)"
& $Python -m main
