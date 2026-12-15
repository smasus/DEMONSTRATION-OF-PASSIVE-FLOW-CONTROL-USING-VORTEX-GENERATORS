param(
    [string]$Mesh3D = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\CFD_Runs\Phase2_Baseline\meshes\CaseA_3D_Fine.msh.h5",
    [string]$Mesh3DTrans = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final\CFD_Runs\Phase2_Baseline\meshes\CaseA_3D_Medium.msh.h5"
)
$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$d3d = "$proj\CFD_Prep\fluent_3d_driver.py"
$p2 = "$proj\CFD_Runs\Phase2_Baseline"
$out3d = "$p2\results_3d_polar"
$outb = "$p2\results_optb"
New-Item -ItemType Directory -Force -Path "$out3d\logs","$outb\logs" | Out-Null

# 1. Option B Wind Tunnel Baseline (alpha = 0 deg, U = 25 m/s)
Write-Host "=== [1/13 OptB] Case A Tunnel Baseline 0 deg (kw-sst-gpu) ==="
$logB = "$outb\logs\optb_0deg.log"
& $py -u $d3d --mesh "$p2\meshes\OptionB_CaseA_0deg.msh.h5" --config option-b --uinf 25 --alpha 0 --cad-pitch 0 --mode kw-sst-gpu --iters 1000 --out-dir $outb 2>&1 | Out-File $logB -Encoding utf8
Write-Host "  OptB Exit=$LASTEXITCODE | $(Get-Content $logB | Select-String '3D Done|Error' | Select-Object -Last 1)"

# 2. Option A 3D Steady Polar & Re Sweep (RTX 4050 GPU on Fine 649k)
$steady = @(
    @{u=25; a=0;  iters=900},
    @{u=25; a=4;  iters=900},
    @{u=25; a=8;  iters=900},
    @{u=25; a=12; iters=1100},
    @{u=25; a=16; iters=1100},
    @{u=25; a=18; iters=1100},
    @{u=15; a=14; iters=1100},
    @{u=20; a=14; iters=1100}
)
$i = 1
foreach ($j in $steady) {
    $i++
    $log = "$out3d\logs\gpu_${i}_U$($j.u)_A$($j.a).log"
    Write-Host "=== [$i/13 GPU] U=$($j.u) A=$($j.a) ==="
    & $py -u $d3d --mesh $Mesh3D --config option-a --uinf $j.u --alpha $j.a --mode kw-sst-gpu --iters $j.iters --out-dir $out3d 2>&1 | Out-File $log -Encoding utf8
    Write-Host "  Exit=$LASTEXITCODE | $(Get-Content $log | Select-String '3D Done|Error' | Select-Object -Last 1)"
}

# 3. Post-stall URANS (16 & 18 deg, dt=1e-4s, 300 steps x 15 sub-iters = 0.030 s = 6.25 chord times)
foreach ($a in @(16, 18)) {
    $i++
    $log = "$out3d\logs\urans_${i}_U25_A${a}.log"
    Write-Host "=== [$i/13 URANS GPU] U=25 A=$a ==="
    & $py -u $d3d --mesh $Mesh3D --config option-a --uinf 25 --alpha $a --mode kw-sst-gpu --unsteady --dt 1e-4 --tsteps 300 --subiters 15 --out-dir $out3d 2>&1 | Out-File $log -Encoding utf8
    Write-Host "  Exit=$LASTEXITCODE | $(Get-Content $log | Select-String '3D Done|Error' | Select-Object -Last 1)"
}

# 4. 3D Transition-SST (4 CPU cores on 341k Medium mesh at 12 & 14 deg)
foreach ($a in @(12, 14)) {
    $i++
    $log = "$out3d\logs\trans3d_${i}_U25_A${a}.log"
    Write-Host "=== [$i/13 Trans3D CPU] U=25 A=$a (Medium 341k) ==="
    & $py -u $d3d --mesh $Mesh3DTrans --config option-a --uinf 25 --alpha $a --mode transition-sst-t4 --iters 600 --tag MedTrans --out-dir $out3d 2>&1 | Out-File $log -Encoding utf8
    Write-Host "  Exit=$LASTEXITCODE | $(Get-Content $log | Select-String '3D Done|Error' | Select-Object -Last 1)"
}
