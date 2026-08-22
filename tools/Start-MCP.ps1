$ErrorActionPreference = "Stop"

$ToolsDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ToolsDir
$ServerScript = Join-Path $ProjectDir "mcp_server.py"
$LogFile = Join-Path $ToolsDir "mcp_server.log"
$McpHost = "127.0.0.1"
$McpPort = 8765

function Get-MCPProcess {
    Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -like "*$ServerScript*" }
}

function Test-MCPPort {
    $result = Test-NetConnection -ComputerName $McpHost -Port $McpPort -WarningAction SilentlyContinue
    return $result.TcpTestSucceeded
}

function Test-DbConnection($DbKey) {
    $checkScript = @"
import sys, os
sys.path.insert(0, r'$ProjectDir')
os.chdir(r'$ProjectDir')
import db
try:
    with db.get_connection('$DbKey') as conn:
        conn.cursor().execute('SELECT 1')
    print('OK')
except Exception as e:
    print('FAIL: ' + str(e))
"@
    $result = & python -c $checkScript 2>&1
    return $result
}

Write-Host "=== TCI Agents MCP Server ===" -ForegroundColor Cyan
Write-Host ""

$proc = Get-MCPProcess
if (-not $proc) {
    Write-Host "Server not running - starting it now on ${McpHost}:${McpPort}..." -ForegroundColor Yellow
    Start-Process -FilePath "pythonw.exe" `
        -ArgumentList "`"$ServerScript`"" `
        -WorkingDirectory $ProjectDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $LogFile `
        -RedirectStandardError "$LogFile.err"
    Start-Sleep -Seconds 2
    $proc = Get-MCPProcess
}

while ($true) {
    Clear-Host
    Write-Host "=== TCI Agents MCP Server Status ===" -ForegroundColor Cyan
    Write-Host "Checked: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    Write-Host ""

    $proc = Get-MCPProcess
    if ($proc) {
        Write-Host "Server process  : RUNNING (PID $($proc.ProcessId -join ', '))" -ForegroundColor Green
    } else {
        Write-Host "Server process  : STOPPED" -ForegroundColor Red
        if (Test-Path "$LogFile.err") {
            $errContent = Get-Content "$LogFile.err" -Tail 5 -ErrorAction SilentlyContinue
            if ($errContent) {
                Write-Host "Last error output:" -ForegroundColor DarkYellow
                $errContent | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkYellow }
            }
        }
    }

    if ($proc) {
        $portOk = Test-MCPPort
        if ($portOk) {
            Write-Host "HTTP endpoint   : listening on http://${McpHost}:${McpPort}/mcp" -ForegroundColor Green
        } else {
            Write-Host "HTTP endpoint   : process is up but port not responding yet" -ForegroundColor Yellow
        }
    }

    Write-Host ""
    Write-Host "Database connectivity:"
    Write-Host "  tfw (TFW_TEST2): $(Test-DbConnection 'tfw')"
    Write-Host "  tmw (TMW_Test) : $(Test-DbConnection 'tmw')"

    Write-Host ""
    Write-Host "This window only shows status - closing it will NOT stop the server."
    Write-Host "Use 'Stop TCI MCP Server' to stop it."
    Write-Host ""
    Write-Host "Press Ctrl+C to close this status window (refreshes every 10s)..."
    Start-Sleep -Seconds 10
}
