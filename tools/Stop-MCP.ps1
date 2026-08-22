$ErrorActionPreference = "Stop"

$ToolsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ToolsDir
$ServerScript = Join-Path $ProjectDir "mcp_server.py"

Write-Host "=== TCI Agents MCP Server ===" -ForegroundColor Cyan
Write-Host ""

$proc = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -like "*$ServerScript*" }

if ($proc) {
    $proc | ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force
        Write-Host "Stopped MCP server (PID $($_.ProcessId))." -ForegroundColor Green
    }
} else {
    Write-Host "MCP server was not running." -ForegroundColor Yellow
}

Write-Host ""
Read-Host "Press Enter to close"
