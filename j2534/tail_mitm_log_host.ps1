$Log = Join-Path $PSScriptRoot "vm_logs\j2534_mitm_log.txt"
Write-Host "Waiting for $Log"
while (-not (Test-Path $Log)) {
    Start-Sleep -Seconds 1
}
Get-Content -LiteralPath $Log -Wait
