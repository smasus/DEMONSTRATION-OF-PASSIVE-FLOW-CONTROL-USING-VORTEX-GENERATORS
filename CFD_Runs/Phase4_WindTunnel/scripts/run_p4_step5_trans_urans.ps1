$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$d3d = "$proj\CFD_Prep\fluent_3d_driver.py"
$p4 = "$proj\CFD_Runs\Phase4_WindTunnel"
$mdir = "$p4\meshes"
$outRes = "$p4\results_polar"
$outUnst = "$p4\results_urans"
$logs = "$p4\logs"
New-Item -ItemType Directory -Force -Path $outUnst, "$outUnst\frames_a16", $logs | Out-Null

# 1. Option B 4-CPU Transition-SST at 12 & 14 deg (warm-started from GPU steady)
foreach ($a in @(12, 14)) {
    $msh = "$mdir\OptionB_CaseA_A${a}.msh.h5"
    $initDat = "$outRes\optionb_kw-sst-gpu_U25_A${a}.dat.h5"
    $sum = "$outUnst\optionb_transition-sst-t4_U25_A${a}_OptBTrans_summary.json"
    if (Test-Path $sum) {
        Write-Host "=== [SKIP] OptionB TransSST A=$a already exists ==="
        continue
    }
    $log = "$logs\solve_optb_trans_A${a}.log"
    Write-Host "=== [4-CPU TransSST] OptionB U=25 A=$a deg (warm-start) ==="
    $initArg = @()
    if (Test-Path $initDat) { $initArg = @("--init-dat", $initDat) }
    & $py -u $d3d --mesh $msh --config option-b --uinf 25 --alpha $a --cad-pitch $a --mode transition-sst-t4 --iters 180 @initArg --tag OptBTrans --out-dir $outUnst 2>&1 | Out-File $log -Encoding utf8
    $ec = $LASTEXITCODE
    $line = Get-Content $log | Select-String -Pattern "3D Done|Error" | Select-Object -Last 1
    Write-Host "  Exit=$ec | $line"
}

# 2. Option B GPU URANS at 16 deg (warm-started from steady U25 A16, 220 steps x 12 sub-iters + frames every 10 steps)
$msh16 = "$mdir\OptionB_CaseA_A16.msh.h5"
$init16 = "$outRes\optionb_kw-sst-gpu_U25_A16.dat.h5"
$sum16 = "$outUnst\optionb_kw-sst-gpu_urans_U25_A16_summary.json"
if (-not (Test-Path $sum16)) {
    $log16 = "$logs\solve_optb_urans_A16.log"
    Write-Host "=== [GPU URANS] OptionB U=25 A=16 deg (220 steps, frames every 10) ==="
    $initArg = @()
    if (Test-Path $init16) { $initArg = @("--init-dat", $init16) }
    & $py -u $d3d --mesh $msh16 --config option-b --uinf 25 --alpha 16 --cad-pitch 16 --mode kw-sst-gpu --unsteady --dt 1e-4 --tsteps 220 --subiters 12 @initArg --frame-dir "$outUnst\frames_a16" --frame-every 10 --out-dir $outUnst 2>&1 | Out-File $log16 -Encoding utf8
    $ec = $LASTEXITCODE
    $line = Get-Content $log16 | Select-String -Pattern "3D Done|Error" | Select-Object -Last 1
    Write-Host "  Exit=$ec | $line"
}
