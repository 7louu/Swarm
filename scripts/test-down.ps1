$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    docker compose -f deploy/docker/compose.test.yml down -v
}
finally {
    Pop-Location
}
