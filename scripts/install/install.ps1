# ==============================================================================
# ⚡ T-ZERO CONTEXT ARCHITECT & MCP SERVER — ZERO-CONFIG POWERSHELL INSTALLER
# Supported: Windows 10, Windows 11, Windows Server (PowerShell 5.1+ / PS Core)
# Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
# ==============================================================================

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "  _____ _____ _____ ____   ___  " -ForegroundColor Cyan
Write-Host " |_   _|__  /| ____|  _ \ / _ \ " -ForegroundColor Cyan
Write-Host "   | |   / / |  _| | |_) | | | |" -ForegroundColor Cyan
Write-Host "   | |  / /_ | |___|  _ <| |_| |" -ForegroundColor Cyan
Write-Host "   |_| /____|_____|_| \_\\___/ " -ForegroundColor Cyan
Write-Host "      SOVEREIGN MASTER v12.4.4 EDITION" -ForegroundColor Yellow
Write-Host ""

Write-Host "[1/4] Checking Python environment..." -ForegroundColor Magenta
$pyCmd = $null
if (Get-Command "python" -ErrorAction SilentlyContinue) {
    $pyCmd = "python"
} elseif (Get-Command "py" -ErrorAction SilentlyContinue) {
    $pyCmd = "py"
} else {
    Write-Host "[!] Python 3.10+ required. Please install Python from https://python.org or winget install Python.Python.3.12" -ForegroundColor Red
    exit 1
}

$pyVer = & $pyCmd -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "✓ Found Python $pyVer" -ForegroundColor Green

Write-Host "[2/4] Installing / Upgrading T-Zero MCP Engine via pip..." -ForegroundColor Magenta
& $pyCmd -m pip install --upgrade tzero-mcp

Write-Host "[3/4] Linking MCP Server into detected IDEs (Cursor, Claude Desktop, Antigravity, VS Code)..." -ForegroundColor Magenta
try {
    & $pyCmd -m tzero_mcp --install
} catch {
    Write-Host "[!] Auto-linking encountered a non-fatal warning." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "================================================================================" -ForegroundColor Green
Write-Host "⚡ T-ZERO v12.4.4 INSTALLED SUCCESSFULLY ON WINDOWS!" -ForegroundColor Green
Write-Host "================================================================================" -ForegroundColor Green
Write-Host ""
Write-Host "Key Capabilities:" -ForegroundColor White
Write-Host "  - Verified Upgrade    : tzero upgrade --yes" -ForegroundColor Cyan
Write-Host "  - 1-Click Auto-Vault  : tzero --vault --migrate" -ForegroundColor Cyan
Write-Host "  - Pre-Flight Guard    : tzero --guard <file_or_code>" -ForegroundColor Cyan
Write-Host "  - Change Blast Radius : tzero --impact <symbol>" -ForegroundColor Cyan
Write-Host "  - Autonomous Doctor   : tzero pc-fixer" -ForegroundColor Cyan
Write-Host "  - Zero-GPU Web Studio : tzero space" -ForegroundColor Cyan
Write-Host "  - Start MCP Server    : uvx tzero-mcp (or tzero --mcp)" -ForegroundColor Cyan
Write-Host ""
Write-Host "┌──────────────────────────────────────────────────────────────────────────────┐" -ForegroundColor Cyan
Write-Host "│  ⚡ SIBER AKADEMI T-ZERO CONTEXT ARCHITECT & MCP ENGINE                      │" -ForegroundColor Cyan
Write-Host "│                                                                              │" -ForegroundColor Cyan
Write-Host "│  Engineered by Toprak Ahmet Aydogmus & Siber Akademi to eliminate token     │" -ForegroundColor Cyan
Write-Host "│  bloat, token costs, and AI hallucinations for programmers worldwide.        │" -ForegroundColor Cyan
Write-Host "│                                                                              │" -ForegroundColor Cyan
Write-Host "│  If this open-source tool saved you tokens or improved your coding flow:     │" -ForegroundColor Cyan
Write-Host "│  👉 Please consider giving it a ⭐ on GitHub:                                │" -ForegroundColor Cyan
Write-Host "│     https://github.com/toprakahmetaydogmus/TZeroAlgorithm                    │" -ForegroundColor Yellow
Write-Host "│                                                                              │" -ForegroundColor Cyan
Write-Host "│  100% Free & Open-Source under AGPL-3.0-only. Thank you! 🚀                   │" -ForegroundColor Cyan
Write-Host "└──────────────────────────────────────────────────────────────────────────────┘" -ForegroundColor Cyan
Write-Host ""
