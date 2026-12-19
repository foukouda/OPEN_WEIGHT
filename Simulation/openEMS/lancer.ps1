# openEMS study of OPEN_WEIGHT on this PC. Usage, from this folder:
#   powershell -ExecutionPolicy Bypass -File .\lancer.ps1 check    mesh and net check only (about 1 min)
#   ...                                          view     open the 3D copper model in AppCSXCAD
#   ...                                          rapide   bare board, switch node + commutation loop
#   ...                                          complet  LTspice 03, bare board and shield, 4 drives each, then results.md
# rapide and complet redraw figures in Images/Simulation; complet also rewrites results.md (git keeps the old ones).
param([ValidateSet('check', 'view', 'rapide', 'complet')][string]$Etape = 'check')
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = "$env:USERPROFILE\openEMS\venv\Scripts\python.exe"
$kicad = "$env:LOCALAPPDATA\Programs\KiCad\10.0\bin\python.exe"
foreach ($exe in $py, $kicad) { if (-not (Test-Path $exe)) { throw "introuvable : $exe" } }

function Invoke-Step([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "echec : $arguments" }
}

# two solver runs at a time, 6 threads each: leaves 4 of the 16 cores free
function Invoke-Pair([string]$case, [string[]]$drives) {
    New-Item -ItemType Directory -Force run | Out-Null
    $jobs = foreach ($d in $drives) {
        Write-Host "$(Get-Date -Format HH:mm) $case / $d -> run\$case-$d.log"
        $p = Start-Process $py -ArgumentList "sw_coupling.py --drive $d --case $case --threads 6" -NoNewWindow -PassThru `
            -RedirectStandardOutput "run\$case-$d.log" -RedirectStandardError "run\$case-$d.err"
        $null = $p.Handle      # keeps ExitCode readable
        $p
    }
    $jobs | Wait-Process
    foreach ($p in $jobs) { if ($p.ExitCode -ne 0) { throw "echec $case, voir run\$case-*.err" } }
}

Invoke-Step $kicad @('export_kicad_geometry.py')
switch ($Etape) {
    'check'   { Invoke-Step $py @('sw_coupling.py', '--check') }
    'view'    { Invoke-Step $py @('sw_coupling.py', '--view', '--drive', 'sw', '--case', 'open') }
    'rapide'  { Invoke-Pair 'open' @('sw', 'loop') }
    'complet' {
        # LTspice called directly: run_simulations.py --only 03 would drop sections 01 and 02 of its results.md
        if (-not (Test-Path ..\LTspice\03_Power_Ripple.raw)) {
            $lt = "$env:LOCALAPPDATA\Programs\ADI\LTspice\LTspice.exe"
            $p = Start-Process $lt -ArgumentList '-b', '03_Power_Ripple.asc' -WorkingDirectory (Resolve-Path ..\LTspice) -PassThru -Wait
            if (-not (Test-Path ..\LTspice\03_Power_Ripple.raw)) { throw 'echec de LTspice 03' }
        }
        foreach ($c in 'open', 'shield') { Invoke-Pair $c @('sw', 'loop'); Invoke-Pair $c @('input', 'coil') }
        Invoke-Step $py @('measurement_quality.py')
    }
}
Write-Host "$(Get-Date -Format HH:mm) termine"
