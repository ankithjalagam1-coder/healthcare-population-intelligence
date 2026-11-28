param([string]$PythonPath)
$ErrorActionPreference = 'Stop'
$candidates = @($PythonPath, $env:CODEX_PRIMARY_RUNTIME_PYTHON)
$launcher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($launcher) {
    $candidates += (& $launcher.Source -3 -c "import sys; print(sys.executable)" 2>$null)
}
$node = Get-Command node.exe -ErrorAction SilentlyContinue
if ($node) {
    $candidates += Join-Path (Split-Path (Split-Path (Split-Path $node.Source))) 'python/python.exe'
}
try {
    $packages = Get-AppxPackage -Name '*CodexPrimaryRuntime*' -ErrorAction Stop
    foreach ($package in $packages) {
        $candidates += Join-Path $package.InstallLocation 'dependencies/python/python.exe'
    }
} catch { Write-Verbose 'Runtime package discovery unavailable.' }
$command = Get-Command python.exe -ErrorAction SilentlyContinue
if ($command -and $command.Source -notlike '*\Microsoft\WindowsApps\*') { $candidates += $command.Source }
foreach ($candidate in $candidates) {
    if (!$candidate -or !(Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
    & $candidate -c "import sys; sys.exit(int(sys.version_info < (3,10)))"
    if ($LASTEXITCODE -ne 0) { continue }
    & $candidate (Join-Path $PSScriptRoot 'setup_warehouse.py')
    if ($LASTEXITCODE -ne 0) { throw 'Warehouse setup stopped. See the first error above.' }
    return
}
throw 'Python 3.10+ could not be located. Supply its full executable path using -PythonPath.'
