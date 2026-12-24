$ErrorActionPreference = "SilentlyContinue"
Write-Host "=== Stopping CIPHER Local Services ==="

# Stop n8n processes gracefully
Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object {
    $_.CommandLine -match "n8n\\bin\\nn" -or $_.CommandLine -match "n8n" -or $_.CommandLine -match "next"
} | ForEach-Object {
    Write-Host "Stopping node PID $($_.ProcessId)..."
    Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
}

Start-Sleep -Seconds 2
Write-Host "CIPHER local n8n and Web Portal processes stopped."
