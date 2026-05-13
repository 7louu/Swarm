param(
    [switch]$Headed,
    [switch]$Debug,
    [string]$Grep
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    # 1. Docker test stack — only start if not already up. `docker compose ps -q`
    #    prints container IDs; empty output means nothing is running.
    Write-Host "[1/4] Checking docker test stack..." -ForegroundColor Cyan
    $running = docker compose -f deploy/docker/compose.test.yml ps -q 2>$null
    if (-not $running) {
        Write-Host "      stack not running; bringing it up..." -ForegroundColor Yellow
        & .\scripts\test-up.ps1
    } else {
        Write-Host "      stack already running." -ForegroundColor Green
    }

    # 2. Webapp dependencies — pnpm reads node_modules/.modules.yaml to detect
    #    if the lockfile has changed; this is fast (~1s) when already in sync.
    Write-Host "[2/4] Ensuring webapp dependencies..." -ForegroundColor Cyan
    Push-Location webapp
    try {
        if (-not (Test-Path "node_modules")) {
            Write-Host "      node_modules missing; installing..." -ForegroundColor Yellow
            pnpm install --frozen-lockfile
        } else {
            Write-Host "      node_modules present; skipping install." -ForegroundColor Green
        }

        # 3. Chromium browser — Playwright caches in %USERPROFILE%\AppData\Local\ms-playwright.
        #    We only invoke `playwright install` when the cache is missing because
        #    even the no-op call takes ~5s.
        Write-Host "[3/4] Ensuring Playwright chromium..." -ForegroundColor Cyan
        $browserCache = Join-Path $env:LOCALAPPDATA "ms-playwright"
        $hasChromium = (Test-Path $browserCache) -and (Get-ChildItem $browserCache -Filter "chromium-*" -ErrorAction SilentlyContinue)
        if (-not $hasChromium) {
            Write-Host "      installing chromium with deps..." -ForegroundColor Yellow
            pnpm exec playwright install chromium --with-deps
        } else {
            Write-Host "      chromium cached; skipping install." -ForegroundColor Green
        }
    }
    finally {
        Pop-Location
    }

    # 4. Run the suite. The test API is booted by Playwright's globalSetup if
    #    PLAYWRIGHT_API_PORT (8100) isn't already listening; otherwise it reuses
    #    whatever you have running in another terminal.
    Write-Host "[4/4] Running Playwright..." -ForegroundColor Cyan
    Push-Location webapp
    try {
        $args = @("exec", "playwright", "test")
        if ($Headed) { $args += "--headed" }
        if ($Debug) { $args += "--debug" }
        if ($Grep) { $args += "--grep"; $args += $Grep }
        & pnpm @args
    }
    finally {
        Pop-Location
    }
}
finally {
    Pop-Location
}
