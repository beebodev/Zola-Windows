# Speech owner environment. Run only with the Phase 2 install list approved.
# Interpreter: uv CPython 3.12.14
# Location: %LOCALAPPDATA%\ZolaSpeechOwner\venv
# Pins: websockets 17.4, numpy 2.5.5, comtypes 1.5.0, pytest 8.3.5
# SP1-T2: sherpa-onnx 2.0.1, sherpa-onnx-core 2.0.1, onnxruntime 1.32.0
# Does not install into the Hermes venv or system Python. Prints no secrets.
$ErrorActionPreference = 'Stop'
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) { throw 'uv is not on PATH' }
$dest = Join-Path $env:LOCALAPPDATA 'ZolaSpeechOwner\venv'
$python = Join-Path $dest 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    & $uv.Source venv --python 3.12.14 $dest
    if ($LASTEXITCODE -ne 0) { throw "uv venv failed ($LASTEXITCODE)" }
}
& $uv.Source pip install --python $python 'websockets==17.4' 'numpy==2.5.5' 'comtypes==1.5.0' 'pytest==8.3.5' 'sherpa-onnx==2.0.1' 'sherpa-onnx-core==2.0.1' 'onnxruntime==1.32.0'
if ($LASTEXITCODE -ne 0) { throw "uv pip install failed ($LASTEXITCODE)" }
$lock = Join-Path $PSScriptRoot 'requirements.lock'
& $uv.Source pip freeze --python $python | Set-Content -LiteralPath $lock -Encoding utf8
Write-Host "interpreter $python"
& $python --version
& $uv.Source pip freeze --python $python
