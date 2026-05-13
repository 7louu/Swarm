$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    docker compose -f deploy/docker/compose.test.yml up -d --wait
}
finally {
    Pop-Location
}
