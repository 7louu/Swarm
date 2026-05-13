param(
    [int]$Port = 8100
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
    if (-not (Test-Path ".venv\Scripts\Activate.ps1")) {
        throw "Python venv not found. Create one and install the project with: pip install -e ."
    }
    & .\.venv\Scripts\Activate.ps1

    $env:SWARM_DATABASE_URL = "postgresql+asyncpg://test:test@localhost:55432/swarm_test"
    $env:SWARM_REDIS_HOST = "localhost"
    $env:SWARM_REDIS_PORT = "56379"
    $env:SWARM_REDIS_PASSWORD = "testpassword"
    $env:SWARM_QDRANT_HOST = "localhost"
    $env:SWARM_QDRANT_PORT = "56333"
    $env:SWARM_SMTP_HOST = ""
    $env:SWARM_LOCAL_LLM_BACKEND = "fake"
    $env:SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION = "false"
    $env:SWARM_CORS_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3100,http://127.0.0.1:3100"
    $env:SWARM_AUTH_COOKIE_NAME = "swarm_session"
    $env:SWARM_AUTH_REFRESH_COOKIE_NAME = "swarm_refresh"
    $env:SWARM_AUTH_COOKIE_SECURE = "false"
    $env:SWARM_AUTH_COOKIE_SAMESITE = "lax"
    $env:SWARM_AUTH_COOKIE_DOMAIN = ""

    python -m alembic upgrade head
    python -m uvicorn swarm.api.routes.main:app --host 127.0.0.1 --port $Port --reload
}
finally {
    Pop-Location
}
