param(
    [ValidateSet("cloudflared", "ngrok")]
    [string]$Provider = "cloudflared",
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"

if ($Provider -eq "cloudflared") {
    if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
        Write-Error "cloudflared not found in PATH."
    }
    Write-Host "Starting Cloudflare Quick Tunnels..."
    $backLog = Join-Path $env:TEMP "cf_backend.log"
    $frontLog = Join-Path $env:TEMP "cf_frontend.log"

    $backProc = Start-Process -FilePath "cloudflared" -ArgumentList "tunnel", "--url", "http://127.0.0.1:$BackendPort" -RedirectStandardError $backLog -PassThru -NoNewWindow
    $frontProc = Start-Process -FilePath "cloudflared" -ArgumentList "tunnel", "--url", "http://127.0.0.1:$FrontendPort" -RedirectStandardError $frontLog -PassThru -NoNewWindow

    Start-Sleep -Seconds 4
    Write-Host "Backend URL:"
    Select-String -Path $backLog -Pattern "https://[a-zA-Z0-9.-]+\.trycloudflare\.com" | ForEach-Object { $_.Matches.Value } | Select-Object -First 1
    Write-Host "Frontend URL:"
    Select-String -Path $frontLog -Pattern "https://[a-zA-Z0-9.-]+\.trycloudflare\.com" | ForEach-Object { $_.Matches.Value } | Select-Object -First 1

    Write-Host "`nPress Enter to tear down both tunnels..."
    [void][System.Console]::ReadLine()
    Stop-Process -Id $backProc.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontProc.Id -Force -ErrorAction SilentlyContinue
} else {
    if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
        Write-Error "ngrok not found in PATH."
    }
    Write-Host "Starting ngrok tunnel on frontend port $FrontendPort (proxies /api -> $BackendPort)..."
    ngrok http $FrontendPort
}
