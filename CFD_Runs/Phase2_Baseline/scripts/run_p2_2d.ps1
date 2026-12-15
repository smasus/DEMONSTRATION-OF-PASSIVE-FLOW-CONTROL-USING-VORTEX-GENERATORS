$py = "D:\ANSYS\ANSYS Inc\ANSYS Student\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe"
$proj = "D:\MANSOOR ALAM\Vortex_Generator_NACA4412 final"
$d2d = "$proj\CFD_Prep\fluent_2d_driver.py"
$p2 = "$proj\CFD_Runs\Phase2_Baseline"
$m2d_med = "$p2\meshes\CaseA_2D_Medium.msh.h5"
$m2d_fine = "$p2\meshes\CaseA_2D_Fine.msh.h5"
$out2d = "$p2\results_2d"
$logs = "$out2d\logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

$jobs = @(
    @{m=$m2d_fine; u=25; a=14; mode="transition-sst-t4"; iters=1000; tag="Fine"},
    @{m=$m2d_med;  u=25; a=0;  mode="transition-sst-t4"; iters=800;  tag=""},
    @{m=$m2d_med;  u=25; a=4;  mode="transition-sst-t4"; iters=800;  tag=""},
    @{m=$m2d_med;  u=25; a=8;  mode="transition-sst-t4"; iters=800;  tag=""},
    @{m=$m2d_med;  u=25; a=10; mode="transition-sst-t4"; iters=800;  tag=""},
    @{m=$m2d_med;  u=25; a=12; mode="transition-sst-t4"; iters=900;  tag=""},
    @{m=$m2d_med;  u=25; a=14; mode="transition-sst-t4"; iters=1000; tag=""},
    @{m=$m2d_med;  u=25; a=16; mode="transition-sst-t4"; iters=1000; tag=""},
    @{m=$m2d_med;  u=25; a=18; mode="transition-sst-t4"; iters=1000; tag=""},
    @{m=$m2d_med;  u=25; a=0;  mode="kw-sst-cpu";        iters=750;  tag=""},
    @{m=$m2d_med;  u=25; a=8;  mode="kw-sst-cpu";        iters=750;  tag=""},
    @{m=$m2d_med;  u=25; a=12; mode="kw-sst-cpu";        iters=750;  tag=""},
    @{m=$m2d_med;  u=25; a=14; mode="kw-sst-cpu";        iters=800;  tag=""},
    @{m=$m2d_med;  u=25; a=18; mode="kw-sst-cpu";        iters=800;  tag=""},
    @{m=$m2d_med;  u=15; a=14; mode="transition-sst-t4"; iters=900;  tag=""},
    @{m=$m2d_med;  u=20; a=14; mode="transition-sst-t4"; iters=900;  tag=""}
)

$idx = 0
$tot = $jobs.Count
foreach ($j in $jobs) {
    $idx++
    $tname = if ($j.tag) { "_$($j.tag)" } else { "" }
    $log = "$logs\run_${idx}_$($j.mode)_U$($j.u)_A$($j.a)$tname.log"
    Write-Host "=== [$idx/$tot] 2D $($j.mode) U=$($j.u) alpha=$($j.a)$tname ==="
    if ($j.tag) {
        & $py -u $d2d --mesh $j.m --uinf $j.u --alpha $j.a --mode $j.mode --iters $j.iters --tag $j.tag --out-dir $out2d 2>&1 | Out-File $log -Encoding utf8
    } else {
        & $py -u $d2d --mesh $j.m --uinf $j.u --alpha $j.a --mode $j.mode --iters $j.iters --out-dir $out2d 2>&1 | Out-File $log -Encoding utf8
    }
    $doneLine = Get-Content $log | Select-String -Pattern "2D Done|Error|Exception" | Select-Object -Last 2
    Write-Host "  Exit=$LASTEXITCODE | $($doneLine -join ' ; ')"
}
