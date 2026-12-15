$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$d3d = "$proj\CFD_Prep\fluent_3d_driver.py"
$p4 = "$proj\CFD_Runs\Phase4_WindTunnel"
$mdir = "$p4\meshes"
$outRes = "$p4\results_polar"
$outGci = "$p4\results_gci"
$logs = "$p4\logs"
New-Item -ItemType Directory -Force -Path $outRes, $outGci, $logs | Out-Null

# 1. Option B Steady GPU Polar (25 m/s, 4..18 deg; 0 deg already complete in Phase2_Baseline/results_optb)
$polarAngles = @(4, 8, 12, 14, 16, 18)
foreach ($a in $polarAngles) {
    $msh = "$mdir\OptionB_CaseA_A${a}.msh.h5"
    $sum = "$outRes\optionb_kw-sst-gpu_U25_A${a}_summary.json"
    if (Test-Path $sum) {
        Write-Host "=== [SKIP] OptionB U25 A=$a already exists ==="
        continue
    }
    $log = "$logs\solve_optb_U25_A${a}.log"
    Write-Host "=== [GPU Polar] OptionB U=25 A=$a deg ==="
    & $py -u $d3d --mesh $msh --config option-b --uinf 25 --alpha $a --cad-pitch $a --mode kw-sst-gpu --iters 1100 --out-dir $outRes 2>&1 | Out-File $log -Encoding utf8
    $ec = $LASTEXITCODE
    $line = Get-Content $log | Select-String -Pattern "3D Done|Error" | Select-Object -Last 1
    Write-Host "  Exit=$ec | $line"
}

# 2. Option B Reynolds Sweep at 14 deg (15 & 20 m/s, warm-started from 25 m/s 14 deg)
$dat14 = "$outRes\optionb_kw-sst-gpu_U25_A14.dat.h5"
$msh14 = "$mdir\OptionB_CaseA_A14.msh.h5"
foreach ($u in @(15, 20)) {
    $sum = "$outRes\optionb_kw-sst-gpu_U${u}_A14_summary.json"
    if (Test-Path $sum) {
        Write-Host "=== [SKIP] OptionB U=$u A14 already exists ==="
        continue
    }
    $log = "$logs\solve_optb_U${u}_A14.log"
    Write-Host "=== [GPU Re Sweep] OptionB U=$u A=14 deg ==="
    $initArg = @()
    if (Test-Path $dat14) { $initArg = @("--init-dat", $dat14) }
    & $py -u $d3d --mesh $msh14 --config option-b --uinf $u --alpha 14 --cad-pitch 14 --mode kw-sst-gpu --iters 700 @initArg --out-dir $outRes 2>&1 | Out-File $log -Encoding utf8
    $ec = $LASTEXITCODE
    $line = Get-Content $log | Select-String -Pattern "3D Done|Error" | Select-Object -Last 1
    Write-Host "  Exit=$ec | $line"
}

# 3. Option B GCI at 14 deg, 25 m/s (Coarse + Fine vs Medium)
foreach ($g in @(
    @{ tag="Coarse"; msh="$mdir\OptionB_CaseA_A14_Coarse.msh.h5"; iters=1100 },
    @{ tag="Fine";   msh="$mdir\OptionB_CaseA_A14_Fine.msh.h5";   iters=1100 }
)) {
    $sum = "$outGci\optionb_kw-sst-gpu_U25_A14_$($g.tag)_summary.json"
    if (Test-Path $sum) {
        Write-Host "=== [SKIP] OptionB GCI $($g.tag) already exists ==="
        continue
    }
    $log = "$logs\solve_optb_gci_$($g.tag).log"
    Write-Host "=== [GPU GCI] OptionB 14 deg $($g.tag) ==="
    & $py -u $d3d --mesh $g.msh --config option-b --uinf 25 --alpha 14 --cad-pitch 14 --mode kw-sst-gpu --iters $g.iters --tag $g.tag --out-dir $outGci 2>&1 | Out-File $log -Encoding utf8
    $ec = $LASTEXITCODE
    $line = Get-Content $log | Select-String -Pattern "3D Done|Error" | Select-Object -Last 1
    Write-Host "  Exit=$ec | $line"
}
