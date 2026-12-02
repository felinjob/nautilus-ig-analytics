<#
.SYNOPSIS
    Inicializa simultaneamente a API FastAPI (porta 8000) e o Dashboard Next.js 16 (porta 3000) no Windows.
#>

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EtlDir = Join-Path $RepoRoot "packages\etl"
$DashboardDir = Join-Path $RepoRoot "apps\dashboard"

function Stop-ProcessTree {
    param([System.Diagnostics.Process]$Process)
    if ($null -eq $Process) { return }
    try {
        if (-not $Process.HasExited) {
            & taskkill /PID $Process.Id /T /F 2>$null | Out-Null
        }
    } catch {
        # Processo já encerrado
    }
}

Write-Host "=== Pesca ICRJ Analytics - Inicializando Stack Local ===" -ForegroundColor Cyan
Write-Host "API FastAPI (read_only) : http://localhost:8000" -ForegroundColor Yellow
Write-Host "Dashboard Next.js 16    : http://localhost:3000" -ForegroundColor Green
Write-Host "Pressione Ctrl+C nesta janela para encerrar ambos os processos." -ForegroundColor DarkGray

$apiProc = $null
$webProc = $null

try {
    $apiProc = Start-Process -FilePath "uv" `
        -ArgumentList "run", "uvicorn", "src.api.server:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $EtlDir `
        -PassThru `
        -NoNewWindow

    $webProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "pnpm dev" `
        -WorkingDirectory $DashboardDir `
        -PassThru `
        -NoNewWindow

    while (-not $apiProc.HasExited -and -not $webProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }

    if ($apiProc.HasExited) {
        Write-Host "`n[AVISO] API FastAPI encerrou inesperadamente (exit code $($apiProc.ExitCode))." -ForegroundColor Red
    }
    if ($webProc.HasExited) {
        Write-Host "`n[AVISO] Dashboard Next.js encerrou inesperadamente (exit code $($webProc.ExitCode))." -ForegroundColor Red
    }
} finally {
    Write-Host "`nEncerrando servidores locais e processos filhos..." -ForegroundColor Yellow
    Stop-ProcessTree -Process $apiProc
    Stop-ProcessTree -Process $webProc
    Write-Host "Servidores encerrados." -ForegroundColor Green
}
