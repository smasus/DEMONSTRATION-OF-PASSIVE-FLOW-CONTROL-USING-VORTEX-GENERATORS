$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$d3d = "$proj\CFD_Prep\fluent_3d_driver.py"
$p2 = "$proj\CFD_Runs\Phase2_Baseline"
$out_gci = "$p2\results_3d_gci"
$logs = "$out_gci\logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

$jobs = @(
    @{m="$p2\meshes\CaseA_3D_Coarse.msh.h5"; iters=1000; tag="Coarse"},
    @{m="$p2\meshes\CaseA_3D_Medium.msh.h5"; iters=1200; tag="Medium"},
    @{m="$p2\meshes\CaseA_3D_Fine.msh.h5";   iters=1200; tag="Fine"}
)

$idx = 0
foreach ($j in $jobs) {
    $idx++
    $log = "$logs\gci_${idx}_$($j.tag).log"
    Write-Host "=== [$idx/3] 3D GCI $($j.tag) (kw-sst-gpu U=25 A=14) ==="
    & $py -u $d3d --mesh $j.m --config option-a --uinf 25 --alpha 14 --mode kw-sst-gpu --iters $j.iters --tag $j.tag --out-dir $out_gci 2>&1 | Out-File $log -Encoding utf8
    $doneLine = Get-Content $log | Select-String -Pattern "3D Done|Error|Exception" | Select-Object -Last 2
    Write-Host "  Exit=$LASTEXITCODE | $($doneLine -join ' ; ')"
}
