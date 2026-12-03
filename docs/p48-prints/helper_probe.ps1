param([string]$Out)
"start $(Get-Date -Format o)" | Out-File $Out -Append
Start-Sleep -Seconds 4
"alive-after-parent-exit $(Get-Date -Format o)" | Out-File $Out -Append
