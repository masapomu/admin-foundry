# Prefer an installed Python. Codex on Windows can also bundle it alongside Node.
$ErrorActionPreference = 'Stop'
$review = Join-Path $PSScriptRoot 'review.py'

$python = Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue |
    Where-Object { $_.Source -notlike '*\Microsoft\WindowsApps\python.exe' } |
    Select-Object -First 1 -ExpandProperty Source

if (-not $python) {
    $node = Get-Command node.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($node) {
        $nodeBin = Split-Path -Parent $node.Source
        $bundled = Join-Path $nodeBin '../../python/python.exe'
        if (Test-Path -LiteralPath $bundled -PathType Leaf) {
            $python = (Resolve-Path -LiteralPath $bundled).Path
        }
    }
}

if ($python) {
    & $python -B -X utf8 $review @args
} elseif (Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue) {
    & py.exe -3 -B -X utf8 $review @args
} else {
    throw 'Python 3.10 or newer is required.'
}
exit $LASTEXITCODE
